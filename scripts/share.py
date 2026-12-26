"""Page-specific static HTML and local social previews. No cookies or server."""
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import os
import re
from tempfile import NamedTemporaryFile

from pipeline.llm.site import scan_text

WEB = Path(__file__).resolve().parents[1] / "web"
ENTRIES = ("world", "choose", "minds", "log", "drought", "rules", "history", "island", "method",
           "about", "system", *(f"tour-{i}" for i in range(1, 10)))
BRAND = "台灣水庫平行世界"


def filename(key):
    return "index.html" if key == "world" else key + ".html"


def metadata(sample, cards, base=""):
    """Preflight all page names, labels and image hashes before emitting any page."""
    if base and not re.fullmatch(r"https://[A-Za-z0-9][A-Za-z0-9.-]*(?:/[A-Za-z0-9_-]+)*/", base):
        raise ValueError("Expected an HTTPS site directory ending in /")
    links = (WEB / "links.json").read_text("utf8")
    catalog = json.loads(links)
    manifest = json.loads((cards / "index.json").read_text("utf8"))
    if set(catalog) != set(ENTRIES) or sha256(links.encode()).hexdigest() != manifest["links"]:
        raise ValueError("Regenerate the preview pictures for these pages")
    pages = {}
    for key in ENTRIES:
        if key == "system" and not sample:
            continue
        title, text, _, label = catalog[key]
        picture = (cards / (key + ".jpg")).read_bytes()
        if sha256(picture).hexdigest() != manifest["art"][key]["image"]:
            raise ValueError(f"Preview image changed for {key}")
        caption = title.replace("|", "")
        pages[key] = {
            "title": caption + "｜" + BRAND,
            "description": ("AI 回答為離線樣本。" if sample else "") + text,
            "image": base + "cards/" + key + ".jpg",
            "alt": f"{label}。{caption}　{BRAND}地形示意。",
            "path": filename(key),
            "url": base + filename(key) if base else "",
        }
    return pages


def header(page):
    tags = {"og:type": "website", "og:locale": "zh_TW", "og:site_name": BRAND,
            "og:title": page["title"], "og:description": page["description"],
            "og:image": page["image"], "og:image:width": "1200", "og:image:height": "630",
            "og:image:type": "image/jpeg", "og:image:alt": page["alt"]}
    if page["url"]:
        tags["og:url"] = page["url"]
    lines = [f'<title>{escape(page["title"])}</title>',
             f'<meta name="description" content="{escape(page["description"])}">',
             '<meta name="twitter:card" content="summary_large_image">']
    lines.extend(f'<meta property="{key}" content="{escape(value)}">' for key, value in tags.items())
    return "\n".join(lines)


def write(path, blob):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        tmp = Path(handle.name)
        handle.write(blob)
    try:
        if os.name == "posix":
            tmp.chmod(0o644)  # Static files may be served by a separate read-only account.
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def publish_files(output, html, pages, cards):
    """Each entry is an offline copy. Relative paths also work under a subdirectory."""
    if "system" not in pages and ((output / "system.html").exists() or (output / "cards/system.jpg").exists()):
        raise ValueError("Demo output in this directory. Use a separate --out for recorded decisions")
    # Validate shared content once, including the metadata for every supported route.
    scan_text(html, "index.html")
    for key, page in pages.items():
        scan_text(header(page), page["path"])
    for key, page in reversed(pages.items()):
        name = key + ".jpg"
        write(output / "cards" / name, (cards / name).read_bytes())
        content = html.replace("<!-- SOCIAL -->", header(page), 1)
        content = content.replace('data-entry=""', f'data-entry="{key}"', 1)
        write(output / page["path"], content.encode("utf8"))
    return output / "index.html"
