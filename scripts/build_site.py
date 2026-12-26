"""Compile one self-contained replay. No CDN, API or browser storage."""
import argparse
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.llm.site import PATHS, review, scan_text
from pipeline.llm.rounds import people

WEB = ROOT / "web"
JS = ("world/scene", "world/flat", "world/stage", "state", "pages/choose",
      "pages/minds", "picture", "main")
CSS = ("common", "game")


def read(path):
    return path.read_text(encoding="utf-8")


def encode(data):
    """The HTML parser sees no end tag, even in a quoted model answer."""
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            .replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e"))


def replay(folder, production=False):
    folder = Path(folder)
    docs = {key: json.loads(read(folder / key)) for key in PATHS}
    review(docs, production=production)
    mode = docs["index.json"]["sample"]
    if type(mode) is not bool or any(row.get("sample") is not mode for row in docs.values()):
        raise ValueError("The five replay documents must use the same provider mode")
    if not mode and not production:
        raise ValueError("Real decisions require the full production checks")
    batch = docs["people/2021-05-25.json"]
    minds = people.minds()
    if batch.get("questions") != people.GAME["questions"] or batch.get("minds") != minds:
        raise ValueError("Saved quiz or mind definitions differ from this checkout")
    expected = {"people", *(f"you{i:03b}" for i in range(8)), *("mind_" + m["id"] for m in minds)}
    if set(batch["items"]) != expected:
        raise ValueError("Missing question, mind or guess")
    for m in minds:
        if any(not s["url"].startswith("https://") for s in m["sources"]):
            raise ValueError("Only HTTPS literature links are supported")
    return {"info": docs["index.json"], "week": docs["choose/2021-05-25.json"],
            "people": batch, "minds": minds, "game": people.GAME,
            "policy": docs["policy/drought_2020_21.json"], "reservoirs": docs["reservoirs.json"]}


def build(folder, output, production=False):
    data = replay(folder, production)
    terrain = {name: json.loads(read(WEB / "terrain" / f"{name}.json"))
               for name in ("taiwan", "shihmen", "coast")}
    styles = "\n".join(read(WEB / "src" / f"{name}.css") for name in CSS)
    code = "\n".join(read(WEB / "src" / f"{name}.js") for name in JS)
    html = (read(WEB / "template.html").replace("/* STYLES */", styles)
            .replace("/* PROGRAM */", code).replace("<!-- TERRAIN -->", encode(terrain))
            .replace("<!-- REPLAY -->", encode(data)))
    scan_text(html, "index.html")
    target = Path(output) / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_suffix(".tmp")
    temp.write_text(html, encoding="utf-8", newline="\n")
    temp.replace(target)
    print(f"{target} ({len(gzip.compress(html.encode())):,} gzip bytes, sample={data['info']['sample']})")
    return target


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    opts.add_argument("--records", type=Path, default=ROOT / "data/ai/demo/site")
    opts.add_argument("--out", type=Path, default=WEB / "dist")
    opts.add_argument("--production", action="store_true")
    cfg = opts.parse_args()
    build(cfg.records, cfg.out, cfg.production)


if __name__ == "__main__":
    main()
