"""Edit two silent 30-second cuts from the same checked, recorded offline site.

The default command only audits inputs. Rendering is a manual runner operation.
"""
import argparse
import base64
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from pipeline.llm.site import PATHS
from pipeline.simulate.rules import CURVES, ROOT
from scripts.build_site import build, replay

SIZE = {"wide": (1280, 720), "tall": (720, 1280)}
CUTS = (0, 3, 8, 14, 20, 26, 30)
FPS = 24
EDIT = Path(__file__).with_suffix(".js")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def runner():
    if (os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or os.environ.get("RUNNER_OS") != "Linux"):
        raise RuntimeError("Only a manual hosted Linux runner may render footage")


def preflight(folder):
    checked = CURVES.get("verified") is True
    # replay() checks the real provider, rule notice, all nested flags, prompts,
    # water balance, receipts and cost, even for an unverified-table preview.
    data = replay(folder, production=checked, preview=not checked)
    if data["info"].get("model") != "@cf/openai/gpt-oss-120b":
        raise ValueError("Unexpected model")
    for name in ("info", "reservoirs", "people", "week", "policy"):
        doc = data[name]
        if doc.get("sample") is not False or doc.get("rule_verified") is not checked:
            raise ValueError(f"{name}: sample or wrong rule status")
    comparison = data["week"]["comparison"]
    if not comparison or comparison.get("estimated") is not True or len(comparison["days"]) != 7:
        raise ValueError("Missing operator comparison")
    return checked


def verify(info, size, count):
    if len(info["streams"]) != 1:
        raise ValueError("Expected a single silent video stream")
    video = info["streams"][0]
    wanted = dict(codec_type="video", codec_name="h264", width=size[0], height=size[1],
                  pix_fmt="yuv420p", nb_read_frames=str(count), avg_frame_rate=f"{FPS}/1")
    if any(video.get(k) != v for k, v in wanted.items()):
        raise ValueError("Wrong dimensions, codec, rate or frame count")
    if not math.isclose(float(info["format"]["duration"]), count/FPS, abs_tol=.002):
        raise ValueError("Wrong running time")


def probe(path, size, count):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format",
        "-of", "json", path], timeout=120))
    verify(info, size, count)


def ready(path, receipt, key, first, frames):
    return (path.is_file() and receipt.get("input") == key
            and receipt.get("first") == first and receipt.get("frames") == frames
            and receipt.get("sha256") == digest(path))


def encode(page, first, stop, path, size, errors):
    """Finish a shot atomically. On interruption only the current shot is lost."""
    pending = path.with_suffix(".pending.mp4")
    args = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-xerror", "-f", "image2pipe",
            "-framerate", str(FPS), "-vcodec", "mjpeg", "-i", "-", "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "15", "-preset", "fast",
            "-threads", "2", "-movflags", "+faststart", pending]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
        try:
            with process.stdin:
                for frame in range(first, stop):
                    uri = page.evaluate("i=>window.filmFrame(i)", frame)
                    if not uri.startswith("data:image/jpeg;base64,") or errors:
                        raise ValueError(f"Unexpected frame or page error at {frame}")
                    image = base64.b64decode(uri.split(",", 1)[1], validate=True)
                    if not image.startswith(b"\xff\xd8") or not image.endswith(b"\xff\xd9"):
                        raise ValueError(f"Incomplete frame {frame}")
                    process.stdin.write(image)
            if process.wait(timeout=90) != 0:
                raise RuntimeError("Shot encoding failed")
        except BaseException:
            process.kill()
            raise
    probe(pending, size, stop-first)
    pending.replace(path)


def shots(page, work, key, size, errors):
    parts = []
    for number, (a, b) in enumerate(zip(CUTS, CUTS[1:])):
        path = work / f"part-{number}.mp4"
        stamp = path.with_suffix(".json")
        saved = json.loads(stamp.read_text("utf-8")) if stamp.exists() else {}
        frames = (b-a)*FPS
        if not ready(path, saved, key, a*FPS, frames):
            encode(page, a*FPS, b*FPS, path, size, errors)
            saved = dict(input=key, first=a*FPS, frames=frames, sha256=digest(path))
            pending = stamp.with_suffix(".pending")
            pending.write_text(json.dumps(saved), encoding="utf-8")
            pending.replace(stamp)
        else:
            probe(path, size, frames)
        print(f"Checked shot {number+1} of 6, {frames} frames", flush=True)
        parts.append(saved)
    return parts


def render(source, output, shape, checked):
    runner()
    from playwright.sync_api import sync_playwright
    size = SIZE[shape]
    script = EDIT.read_text(encoding="utf-8")
    left, marker, right = source.read_text(encoding="utf-8").rpartition("</script>")
    if not marker or not left.rstrip().endswith("start()") or "</script" in script.lower():
        raise ValueError("Unexpected game entry point")
    page_file = source.with_name("shot.html")
    page_file.write_text(left+"\n"+script+"\n"+marker+right, encoding="utf-8")
    inputs = dict(html=digest(page_file), encoder=digest(Path(__file__)), shape=shape,
                  size=size, fps=FPS, checked=checked)
    key = sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    work = output.parent / ("shots-"+shape)
    work.mkdir(exist_ok=True, parents=True)
    errors = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
        try:
            ctx = browser.new_context(viewport=dict(width=size[0], height=size[1]), offline=True)
            page = ctx.new_page()
            page.on("pageerror", lambda _: errors.append("page error"))
            page.on("request", lambda r: errors.append("unexpected request") if r.url != page_file.as_uri() else None)
            page.goto(page_file.as_uri())
            page.wait_for_function("typeof window.filmFrame==='function'", timeout=15000)
            page.evaluate("document.fonts.ready.then(()=>true)")
            parts = shots(page, work, key, size, errors)
            if errors:
                raise RuntimeError("Unexpected request or script error")
        finally:
            browser.close()
    queue = work / "shots.txt"
    queue.write_text("".join(f"file 'part-{i}.mp4'\n" for i in range(len(parts))), encoding="ascii")
    final = work / "cut.mp4"
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-y", "-f", "concat",
                    "-i", queue, "-an", "-c", "copy", "-movflags", "+faststart", final],
                   check=True, timeout=120)
    probe(final, size, FPS*30)
    output.mkdir(exist_ok=True, parents=True)
    name = shape if checked else shape+"-rule-review"
    target = output / (name+".mp4")
    shutil.copyfile(final, target)
    if digest(final) != digest(target):
        raise ValueError("Video copy changed")
    proof = dict(**inputs, sha256=digest(target), frames=FPS*30, segments=parts)
    target.with_suffix(".json").write_text(json.dumps(proof, indent=2)+"\n", encoding="utf-8")


def make(folder, output, shape=None):
    for rel in PATHS:
        if not (folder / rel).is_file():
            raise ValueError(f"Recorded input missing: {rel}")
    checked = preflight(folder)
    if shape is None:
        print("Recorded inputs checked. Human rule review completed:", checked)
        return
    runner()
    with TemporaryDirectory() as temp:
        source = build(folder, Path(temp), production=checked, preview=not checked)
        render(source, output, shape, checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--render", choices=SIZE)
    make(ROOT / "data/recorded/r1", ROOT / "browser-output/film", parser.parse_args().render)
