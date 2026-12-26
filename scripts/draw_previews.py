"""Render the optional artwork cache with the gallery's own WebGL frames.

The downloadable demo uses the checked-in artwork. No browser package or fonts
are needed by setup, demo or the offline Python test suite.
"""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"

LAYOUT = r"""async ([key, [title, text, photo, label], source, seal])=>{
    const q = s=>document.querySelector(s)
    document.body.dataset.photo=photo
    q('#back').src=source
    await q('#back').decode()
    q('#kicker').textContent=label
    const titleBox=q('h1')
    const art=q('#art')
    titleBox.replaceChildren()
    for(const part of title.replace('|','\n').split(/(AI|你)/g)){
      if(part==='AI' || part==='你'){
        const tag=document.createElement(part==='AI'?'span':'em')
        tag.textContent=part
        titleBox.append(tag)
      } else titleBox.append(part)
    }
    q('#description').textContent=key.startsWith('tour-')?text:''
    q('#credits').textContent=(photo==='island'?'台灣':'石門水庫')+' · 地形示意 · Copernicus DEM'
    art.className=''
    art.replaceChildren()
    if(['choose','world','tour-9'].includes(key)){
      art.className='seal'
      art.innerHTML=seal
    }
    if(key==='minds'){
      art.className='heads'
      // Silhouettes, without quantities or any particular stored answers.
      for(const color of ['#383c7d','#615399','#9189d3','#d8c8ff']){
        art.insertAdjacentHTML('beforeend',`<svg class="head" viewBox="0 0 114 120">
          <path d="M26 112Q30 96 22 85C-2 53 12 12 46 7Q89 0 92 46L103 63Q104 67 92 68L94 74 91 78 93 82 90 90Q89 97 79 96L68 95 67 112Z"
             fill="${color}" stroke="#f3ebff" stroke-width="1.7"/>
          <path d="M26 28Q13 51 24 66" fill="none" stroke="#fff8" stroke-width="3.4" stroke-linecap="round"/>
          <path d="M70 50Q75 47 81 50M89 77H82" stroke="#41376c" stroke-width="2" fill="none"/>
          <circle cx="76" cy="55" r="2.5" fill="#41376c"/>
        </svg>`)
      }
    }
    if(key==='rules'||key==='tour-8'){
      art.className='quads'
      art.innerHTML='<b>沒規則</b><b>當參考</b><b>要遵守</b><b>有把關</b>'
    }
    await document.fonts.ready
    titleBox.style.fontSize='80px'
    while(titleBox.scrollWidth>641 && parseInt(titleBox.style.fontSize)>62)
      titleBox.style.fontSize=(parseInt(titleBox.style.fontSize)-1)+'px'
    const box=q('main').getBoundingClientRect()
    if(box.right>721 || box.top<110 || box.bottom>510)
      throw Error('Check the line breaks for '+key)
}"""


def paint(page, frames, output):
    links = (WEB / "links.json").read_bytes()
    template = (WEB / "preview.html").read_text("utf8")
    code = (WEB / "src/pages/choose.js").read_text("utf8")
    crystal = re.search(r"function crystal\(\) \{.+?\n\}", code, re.S)[0]
    page.set_content(template)
    seal = page.evaluate("(" + crystal + ")()")
    manifest = {"links": sha256(links.replace(b"\r\n", b"\n")).hexdigest(), "art": {}}
    output.mkdir(exist_ok=True, parents=True)
    for key, row in json.loads(links).items():
        if not re.fullmatch("[a-z0-9-]+", key) or not re.fullmatch("[a-z0-9-]+", row[2]):
            raise ValueError("Invalid route or image name")
        photo = (frames / (row[2] + ".png")).read_bytes()
        image = "data:image/png;base64," + base64.b64encode(photo).decode("ascii")
        page.evaluate(LAYOUT, [key, row, image, seal])
        target = output / (key + ".jpg")
        result = page.screenshot(path=target, type="jpeg", quality=90)
        manifest["art"][key] = {"image": sha256(result).hexdigest(), "terrain": sha256(photo).hexdigest()}
        print(target.name, len(result), flush=True)
    (output / "index.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frames", type=Path, help="the atlas terrain directory")
    parser.add_argument("output", type=Path, help="directory for the rendered cards")
    parser.add_argument("--channel", choices=["chrome", "chromium"])
    args = parser.parse_args()
    from playwright.sync_api import sync_playwright
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel=args.channel)
        try:
            context = browser.new_context(viewport={"width": 1200, "height": 630}, offline=True,
                                          locale="zh-TW", device_scale_factor=1)
            paint(context.new_page(), args.frames, args.output)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
