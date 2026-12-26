"""Media checks are offline. No browser, scene or encoder is started here."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import os
import unittest

from scripts import footage
from pipeline.llm.site import PATHS
from pipeline.simulate.rules import CURVES


class ClipGuard(unittest.TestCase):
    def test_invalid_inputs_cannot_start_the_renderer(self):
        with TemporaryDirectory() as temp, patch.object(footage, "render") as render:
            root = Path(temp)
            records = root / "records"
            output = root / "film"
            with self.assertRaisesRegex(ValueError, "missing"):
                footage.make(records, output, "wide")
            # In the five-file format, a single sample is a hard stop.
            for key, track in PATHS.items():
                f = records / key
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(dict(track=track, label_zh="fixture", sources=[],
                                             rebuilt=[], sample=(key == 'reservoirs.json'),
                                             rule_verified=CURVES['verified'],
                                             rule_note='' if CURVES['verified'] else '規線還沒有人工核對')), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, r"reservoirs\.json: sample"):
                footage.make(records, output, "wide")
            self.assertFalse(output.exists())
            render.assert_not_called()

    def test_checks_precede_the_runner_gate(self):
        for checked in (True, False):
            with patch.dict(CURVES, verified=checked), patch("scripts.footage.replay") as fn:
                fn.side_effect = ValueError("bad receipt")
                with self.assertRaisesRegex(ValueError, "bad receipt"):
                    footage.preflight(Path("unused"))
                fn.assert_called_once_with(Path("unused"), production=checked, preview=not checked)

    def test_reject_wrong_provider_even_if_upstream_changes(self):
        with patch("scripts.footage.replay", return_value={"info": {"model":"unknown", "sample":False}}):
            with self.assertRaisesRegex(ValueError, "model"):
                footage.preflight(Path("unused"))

    def test_no_local_recording(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS":"false"}):
            with self.assertRaisesRegex(RuntimeError, "runner"):
                footage.runner()

    def test_exact_duration_no_audio_and_correct_orientation(self):
        stream = dict(codec_type="video", codec_name="h264", pix_fmt="yuv420p",
                      width=720, height=1280, nb_read_frames="720", avg_frame_rate="24/1")
        data = dict(streams=[stream], format={"duration":"30.000000"})
        footage.verify(data, (720, 1280), 720)
        for fields in ({"width":1280}, {"nb_read_frames":"719"}, {"avg_frame_rate":"25/1"},
                       {"height":720}, {"codec_name":"vp8"}, {"pix_fmt":"rgba"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                footage.verify({**data, "streams":[{**stream, **fields}]}, (720,1280), 720)
        for update in ({"streams":[stream, {"codec_type":"audio"}]}, {"format":{"duration":"29.5"}}):
            with self.assertRaises(ValueError):
                footage.verify({**data, **update}, (720,1280), 720)

    def test_no_stale_segment_reuse(self):
        with TemporaryDirectory() as temp:
            segment = Path(temp) / "clip.mp4"
            segment.write_bytes(b"fixture for the resume check")
            receipt = dict(input="a", first=0, frames=72, sha256=footage.digest(segment))
            self.assertFalse(footage.ready(segment, {**receipt, "first":192}, "a", 0, 72))
            self.assertTrue(footage.ready(segment, receipt, "a", 0, 72))
            self.assertFalse(footage.ready(segment, receipt, "b", 0, 72))
            self.assertFalse(footage.ready(segment, receipt, "a", 0, 73))
            segment.write_bytes(b"truncated")
            self.assertFalse(footage.ready(segment, receipt, "a", 0, 72))
