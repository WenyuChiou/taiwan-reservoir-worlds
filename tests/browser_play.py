"""Play a saved, single-file site in an isolated browser and verify the actual download.

Run via python -m tests.browser_play chromium after building the demo.
Only the optional browser checks import Playwright. No running server is needed.
"""
import argparse
from base64 import b64decode, b64encode
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import time

from tests import browser_edges as edge

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1/index.html"
SCREENS = {1280: 800, 768: 1024, 390: 844}
ROUTES = {"world": "home", "choose": "quiz", "minds": "minds", "log": "record",
          "drought": "drought", "rules": "four", "history": "river", "island": "island",
          "method": "method", "about": "about", "system": "system"}
NO_GL = """{
    const get = HTMLCanvasElement.prototype.getContext
    HTMLCanvasElement.prototype.getContext = function(kind, ...args) {
        return kind.includes('webgl') ? null : get.call(this, kind, ...args)
    }
}"""


def act(page, key, n=0, by_key=False):
    item = page.locator(f'[data-act="{key}"]').nth(n)
    if by_key:
        item.press("Enter")
    else:
        item.click()


def here(page, screen):
    page.locator(f'#stage[data-page="{screen}"]').wait_for()
    bounds = page.evaluate("""()=>[innerWidth,document.documentElement.scrollWidth,
                              document.body.scrollWidth]""")
    assert max(bounds) == bounds[0], (screen, bounds)
    assert page.title().endswith('台灣水庫平行世界'), page.title()


def visit(page, route):
    page.locator(f'nav a[href="#{route}"]').press("Enter")
    here(page, ROUTES[route])
    assert page.url.endswith("#" + route)
    edge.navigation_layout(page)


def quiet(page):
    storage = page.evaluate("""()=>[localStorage.length,sessionStorage.length,document.cookie]""")
    assert storage == [0, 0, ""] and not page.context.cookies(), storage
    assert page.evaluate("()=>!navigator.onLine"), "The offline switch was not applied"


@contextmanager
def isolated(browser, document, width, *, phone=False, video=None, reduced=False,
             flat=False, route="", file=None, height=None, fault=False):
    """Fulfil exactly one navigation from memory. Subsequent network attempts fail the test."""
    size = {"width": width, "height": height or SCREENS[width]}
    recording = dict(record_video_dir=video.parent, record_video_size=size) if video else {}
    context = browser.new_context(viewport=size, device_scale_factor=1, accept_downloads=True,
                                  is_mobile=phone, has_touch=phone, locale="zh-TW",
                                  reduced_motion="reduce" if reduced else "no-preference",
                                  service_workers="block", **recording)
    errors, network = [], []
    if flat:
        context.add_init_script(NO_GL)
    if file and browser.browser_type.name != "webkit":
        context.set_offline(True)
    page = context.new_page()
    navigations = []
    page.on("framenavigated", lambda f: navigations.append(f.url.split("#")[0])
            if f == page.main_frame else errors.append("unexpected frame"))
    page.set_default_timeout(9500)
    page.on("pageerror", lambda e: errors.append(str(e)[:280]))
    page.on("console", lambda m: errors.append(m.text[:280]) if m.type == "error" else None)
    page.on("websocket", lambda _: errors.append("unexpected socket"))
    page.on("popup", lambda _: errors.append("unexpected popup"))
    page.on("request", lambda r: network.append((r.method, r.url.split("#")[0]))
            if not r.url.startswith(("data:", "blob:")) else None)

    def serve(item):
        req = item.request
        if not file and req.url.split("#")[0] == URL and req.method == "GET" and len(network) == 1:
            item.fulfill(body=document, content_type="text/html; charset=utf-8")
        else:
            item.abort()

    context.route(re.compile("^https?://"), serve)
    entry = file.as_uri() if file else URL
    try:
        # WebKit applies its offline flag even to file navigation. HTTP(S)
        # interception and request auditing start before loading the local file.
        page.goto(entry + ("#" + route if route else ""), wait_until="load", timeout=30000)
        context.set_offline(True)
        if file:
            assert page.url.split("#")[0] == entry
            assert page.evaluate("document.readyState") == "complete"
        if not fault:
            page.locator("#stage[data-page]").wait_for()
            if flat:
                page.locator("#stage.flat").wait_for()
                if page.locator('#stage.no-level[data-page=river]').count():
                    assert not page.locator("#view").is_visible()
                    assert page.locator("#highland").is_visible()
                    if page.locator("#stage.has-bounds").count():
                        edge.may_range(page)
                    else:
                        assert "蓄水留白" in page.locator("#stock").inner_text()
                else:
                    assert page.locator(".flatText").is_visible()
        if not file:
            quiet(page)
        yield page
        if not file:
            quiet(page)
        assert not errors, errors
        if file:
            # Firefox reports no request event for a file:// load. Check
            # committed navigations separately and reject any unexpected GET.
            assert navigations and set(navigations) == {entry}, navigations
            assert all(event == ("GET", entry) for event in network), network
            assert page.evaluate("()=>!navigator.onLine")
        else:
            assert network == [("GET", URL)], network
        print("Offline check passed", route or "world", "GETs", len(network), "errors", len(errors))
    finally:
        context.close()
        if video:
            page.video.save_as(video)
            page.video.delete()
            assert video.read_bytes()[:4] == b"\x1a\x45\xdf\xa3" and video.stat().st_size > 10000


def answer(page, bits, capture=None, *, entries=None):
    here(page, "quiz")
    for i, digit in enumerate(bits):
        assert f"{i+1} / 3" in page.locator(".eyebrow").inner_text()
        if capture:
            capture(f"quiz-{i+1}")
        act(page, "answer", int(digit), by_key=True)
    here(page, "slide")
    assert page.locator("#release").evaluate("s=>s===document.activeElement")
    if entries is None:
        entries = json.loads(page.locator("#replay").text_content())
    valid = entries["people"]["items"]["you"+bits]["amount"] is not None
    assert page.locator(".sealed").is_visible() == valid
    assert ("沒有有效的猜測" in page.locator("#stage").inner_text()) != valid
    assert not page.locator(".bars").count()
    assert page.url.endswith("#choose")


def adjust(page):
    box = page.locator("#release")
    box.press("Home")
    assert box.input_value() == "0" and "60 天以上" in page.locator("#consequences").inner_text()
    for _ in range(4):
        box.press("PageUp")
    box.press("ArrowLeft")
    value = int(box.input_value())
    assert 0 < value < 400 and page.locator("#amount").inner_text() == str(value)
    assert str(value) in box.get_attribute("aria-valuetext")
    return value


def card_rows(entries, amount, bits):
    """The operator estimate stays on the card even when either prediction failed."""
    items, week = entries["people"]["items"], entries["week"]
    label = "樣本" if entries["info"]["sample"] else "真的紀錄 · AI"
    guest = items["you"+bits]["amount"]
    operator = items["people"]["amount"]
    observed = ("當年的水庫人員", week["comparison"]["release"], "真的紀錄 · 推估")
    visitor = ("你的選擇", amount, "我選的")
    if guest is not None:
        return [visitor, ("AI 猜你", guest, label), observed]
    other = (("AI 猜水庫人員", operator, label) if operator is not None
             else ("照規線放水", week["reference"], "規線試算"))
    return [visitor, observed, other]


def save_result(page, dest, amount, bits, capture=None):
    """Match the downloaded image to the canvas whose draw calls we inspected."""
    page.evaluate("""()=>{
        const paint = CanvasRenderingContext2D.prototype
        const fill = paint.fillText
        window.prints = []
        paint.fillText = function(text,x,y,...rest){
          if(this.canvas.width===1200 && this.canvas.height===630)
            window.prints.push([String(text),x,y])
          return fill.call(this,text,x,y,...rest)
        }
        window.restoreText=()=>{paint.fillText=fill}
    }""")
    try:
        act(page, "card")
        link = page.locator("#download a[download]")
        link.wait_for()
        if capture:
            capture("save")
        labels = page.evaluate("window.prints")
        # Snapshot the original canvas without making any additional requests.
        pixels = page.locator("#cardHolder canvas").evaluate("""cv=>cv.toDataURL('image/png')""")
        with page.expect_download(timeout=15000) as downloaded:
            link.click()
        download = downloaded.value
        assert not download.failure()
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "download"
            download.save_as(path)
            png = path.read_bytes()
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        assert struct.unpack(">II", png[16:24]) == (1200, 630)
        # Implementations may encode a canvas two ways. Compare decoded pixels, not PNG metadata.
        if png != b64decode(pixels.split(",")[1]):
            from base64 import b64encode
            same = page.evaluate("""async data=>{
                const im=new Image()
                im.src='data:image/png;base64,'+data
                await im.decode()
                const c=document.createElement('canvas')
                c.width=1200; c.height=630
                const ctx=c.getContext('2d')
                ctx.drawImage(im,0,0)
                const a=ctx.getImageData(0,0,c.width,c.height).data
                const b=document.querySelector('#cardHolder canvas').getContext('2d')
                    .getImageData(0,0,c.width,c.height).data
                return a.every((v,i)=>v===b[i])
            }""", b64encode(png).decode("ascii"))
            assert same, "Saved image differs from the preview"
        entries = json.loads(page.locator("#replay").text_content())
        trio = card_rows(entries, amount, bits)
        if entries["people"]["items"]["you"+bits]["amount"] is not None:
            title = page.locator("#content h1").text_content()
            assert [t for t, x, y in labels if y == 158] == [title]
            shown = page.locator(".bars .ai b").first.text_content().split()[0]
            assert [t for t, x, y in labels if x == 309 and y == 355] == [shown]
        for i, (name, n, source) in enumerate(trio):
            row = [t for t, x, y in labels if abs(y - (285 + 70*i)) <= 2]
            assert len(row) == 3 and (row[0], row[-1]) == (name, source), (name, row)
            displayed = float(row[1].lstrip("＜＞").replace(",", ""))
            if row[1].startswith(("＜", "＞")):
                assert (n < displayed if row[1][0] == "＜" else n > displayed)
            assert abs(displayed - n) <= .050001, (n, row)
        assert any("模擬" in t and "當週進水" in t for t, x, y in labels)
        assert any("github.com/" in t for t, x, y in labels)
        dest.write_bytes(png)
        print("PNG", dest.name, len(png), sha256(png).hexdigest(), trio)
    finally:
        page.evaluate("()=>window.restoreText()")
        page.keyboard.press("Escape")
    page.locator("dialog").wait_for(state="hidden")


def play(browser, document, output, name, width, phone):
    """Click through once at normal speed. Record only our in-page content."""
    with isolated(browser, document, width, video=output/f"{name}.webm", phone=phone) as page:
        here(page, "home")
        print("Player", name, browser.version, width, "touch",
              page.evaluate("navigator.maxTouchPoints"), "flat", page.locator("#stage.flat").count())
        page.wait_for_timeout(3900)
        if phone:
            assert page.evaluate("navigator.maxTouchPoints") >= 1
            page.locator(".launch [data-act=start-game]").tap()
        else:
            act(page, "start-game")
        here(page, "quiz")
        edge.quiz_contrast(page)
        answer(page, "101")
        value = adjust(page)
        page.wait_for_timeout(650)
        edge.reveal_sequence(page)
        here(page, "result")
        page.wait_for_timeout(700)
        save_result(page, output / f"{name}.png", value, "101")
        quiet(page)
        act(page, "counter")
        here(page, "counter")
        act(page, "flip", 2)
        page.wait_for_timeout(830)
        act(page, "reasons")
        page.locator("dialog[open] .guess-pair").wait_for()
        page.wait_for_timeout(1200)
        act(page, "close")
        act(page, "keep")
        here(page, "result")
        act(page, "film")
        here(page, "weekfilm")
        page.locator("#filmDone").wait_for(timeout=32000)
        assert "第 6 天降雨" in page.locator("#filmRain").inner_text()
        assert page.locator("#loupe").is_visible()
        assert page.locator("#etching i b").all_inner_texts() == ["◆ 你", "■ AI 猜你"]
        act(page, "go-minds")
        here(page, "minds")
        print("First flow (ms)", edge.head_sequence(page))
        edge.compare_voices(page)
        if not page.locator("#stage.flat").count():
            act(page, "mind", 0)
            edge.trace_geometry(page)
        visit(page, "drought")
        page.locator("#calendar").press("End")
        assert "2021.07.05" in page.locator("#focusDay").inner_text()
        visit(page, "rules")
        page.locator("#calendar").press("ArrowLeft")
        assert page.locator("[data-arm]").count() == 4
        visit(page, "log")
        act(page, "cue", 7)
        assert "鎖定" in page.locator("#logTitle").inner_text()
        visit(page, "history")
        page.locator("#historyDate").fill("2015-04-08")
        for route in ("island", "method", "about", "world"):
            visit(page, route)
            page.wait_for_timeout(290)
        quiet(page)


def reduced(browser, document, width, phone, dest, capture=False):
    """Take the accessible route through every view with WebGL disabled."""
    with isolated(browser, document, width, reduced=True, flat=True, phone=phone) as page:
        snap = gallery(page, dest, "flat-") if capture else None
        here(page, "home")
        if snap:
            snap("home")
        edge.navigation_layout(page)
        started = time.monotonic()
        act(page, "quick", by_key=True)
        here(page, "slide")
        act(page, "decide", by_key=True)
        here(page, "result")
        elapsed = time.monotonic() - started
        print("Quick result by keyboard, seconds", round(elapsed, 3))
        assert elapsed < 30 and not page.locator("[data-act=counter]").count()
        visit(page, "world")
        act(page, "start-game", by_key=True)
        answer(page, "101")
        value = adjust(page)
        edge.audited_ruler(page)
        here(page, "result")
        edge.weekly_note(page)
        if snap:
            snap("result")
        edge.one_change(page)
        edge.continue_by_keyboard(page)
        act(page, "go-minds", by_key=True)
        here(page, "minds")
        edge.check_shores(page, value)
        if snap:
            snap("minds")
        for route in ("island", "drought", "rules", "log", "history", "method", "about", "world"):
            visit(page, route)
            if snap and route != "world":
                snap(route)
            if route == "history":
                edge.read_history(page)
                edge.river_edges(page)
            if route == "rules":
                edge.four_demo(page)
                compare_dry_dates(page)
            if route == "log":
                edge.transcript(page)
                visit(page, "island")
                visit(page, "log")
                edge.tape_scope(page)
            if route == "method":
                edge.reading_sections(page)
        edge.tour_steps(page)
        visit(page, "world")
        edge.actual_origins(page)
        visit(page, "system")
        edge.inspect_modes(page)
        quiet(page)


def legibility(page, view):
    """Check actual line boxes, including the calendar's keyboard focus ring."""
    if view not in {"home", "quiz-1", "quiz-2", "quiz-3", "island", "slide", "quick",
                    "record-4", "rules-end", "drought-home"}:
        return
    problems = page.evaluate("""view=>{
        const q = s=>document.querySelector(s)
        const issues = []
        function lines(el){
          const groups = []
          const tree = document.createTreeWalker(el, NodeFilter.SHOW_TEXT)
          const range = document.createRange()
          while(tree.nextNode()){
            const node = tree.currentNode
            for(let i=0;i<node.length;i++){
              if(!node.data[i].trim()) continue
              range.setStart(node,i); range.setEnd(node,i+1)
              const r=range.getBoundingClientRect(), y=(r.top+r.bottom)/2
              if(!r.height) continue
              if(!groups.length || Math.abs(groups.at(-1).y-y)>r.height*.55)
                groups.push({y,text:''})
              groups.at(-1).text+=node.data[i]
            }
          }
          return groups.map(g=>g.text)
        }
        if(view==='home'){
          const label=lines(q('.terrain-note'))
          if(!label.length || label.some(t=>t.length<5 || t.startsWith("×"))) issues.push(label)
        } else if(view.startsWith('quiz') || view==='island'){
          const title = lines(q('#content h1'))
          if(title.length>2 || title.some(t=>/[星時]$/.test(t))) issues.push(title)
          if(view.startsWith('quiz')){
            const note=lines(q('.thin>span'))
            if(note.some(t=>t.endsWith('不')))issues.push(note)
          }
        } else if(view==='slide' || view==='quick'){
          const rows=document.querySelectorAll('#consequences p')
          if(rows.length!==2) issues.push('Missing slider consequence')
          for(const p of rows){
            const words = lines(p)
            if(innerWidth>=390 && words.length!==1) issues.push(words)
          }
        } else if(view==='record-4'){
          const text=q('#content .facts-read')?.innerText||''
          if(!/[0-9]/.test(text) || /[0-9]+[.][0-9]{2,}/.test(text)) issues.push(text)
        } else {
          const el=q('#calendar'), css=getComputedStyle(el)
          const gap=q('.months').getBoundingClientRect().top-el.getBoundingClientRect().bottom
          if(!el.matches(':focus-visible') || css.outlineStyle==='none' ||
             !(parseFloat(css.outlineWidth)>0)) issues.push('Missing focus outline')
          if(parseFloat(css.outlineOffset)+parseFloat(css.outlineWidth)>gap+.5)
            issues.push('Outline touches labels')
        }
        return issues
    }""", view)
    assert not problems, (view, page.viewport_size, problems)


def gallery(page, dest, prefix=""):
    def snap(name, top=True):
        if top:
            page.evaluate("()=>scrollTo({top:0,behavior:'instant'})")
        page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
        state = page.evaluate("""()=>{
           const box=document.querySelector('#stage')
           return [document.documentElement.scrollWidth, document.body.scrollWidth,
                   innerWidth, box?.dataset?.page, box?.dataset?.beat]
        }""")
        legibility(page, name)
        print("View", prefix+name, state, flush=True)
        assert max(state[:2]) <= state[2], (name, state)
        page.screenshot(path=dest / f"{prefix}{name}.png")
    return snap


def landscape_still(page, dest):
    """Copy a clean view of the site's terrain for link artwork. Leave layout intact."""
    assert not page.locator("#stage.flat").count()
    assert page.locator("#view").is_visible(), f"Missing or unverified terrain for {dest.name}"
    style = page.add_style_tag(content="""
      #nav, #content, #marks, #weather, #fps, .shade {visibility:hidden !important}
    """)
    try:
        page.locator("#view").screenshot(path=dest)
    finally:
        style.evaluate("node=>node.remove()")


def gallery_run(browser, document, dest, width):
    """One responsive atlas, including dialogs and state exercises, per requested size."""
    dest.mkdir(parents=True, exist_ok=False)
    with isolated(browser, document, width, reduced=True) as page:
        capture = gallery(page, dest)

        def snap(name, top=True):
            capture(name, top)
            if width == 1280 and name in {"home", "quiz-1", "quiz-2", "quiz-3", "slide", "island",
                                           "history-2015-04-08", "history-2024-11-01"}:
                landscape_still(page, dest.parent / "terrain" / f"{name}.png")

        here(page, "home")
        if page.locator("#stage.flat").count():
            raise RuntimeError("Gallery needs a WebGL context")
        snap("home")
        act(page, "chapters")
        snap("chapters")
        page.keyboard.press("Escape")
        act(page, "start-game")
        answer(page, "101", snap)
        value = adjust(page)
        snap("slide")
        edge.audited_ruler(page)
        here(page, "result")
        edge.weekly_note(page)
        snap("result")
        save_result(page, dest / "card.png", value, "101", snap)
        edge.one_change(page, snap)
        act(page, "film")
        here(page, "weekfilm")
        snap("week-end")
        act(page, "go-minds")
        here(page, "minds")
        snap("minds")
        for index in range(4):
            act(page, "mind", index)
            snap(f"mind-{index+1}")
        act(page, "listen")
        snap("mind-pair")
        act(page, "listen")
        act(page, "theory")
        snap("theory")
        page.keyboard.press("Escape")
        visit(page, "log")
        for index in range(9):
            act(page, "cue", index)
            snap(f"record-{index+1}")
        act(page, "choose-record")
        snap("record-list")
        page.locator('dialog [data-filter="failed"]').click()
        snap("no-results")
        page.keyboard.press("Escape")
        for route in ("drought", "rules"):
            visit(page, route)
            bar = page.locator("#calendar")
            for key in ("Home", "End"):
                bar.press(key)
                snap(route + "-" + key.lower())
            bar.fill("266")
            assert "2021.05.25" in page.locator("#focusDay").inner_text()
            snap(route + "-critical")
            if route == "rules":
                act(page, "reveal-arms")
                snap("first-dry", False)
        visit(page, "history")
        for date in ("2001-01-01", "2002-05-13", "2004-02-02", "2015-04-08",
                     "2021-04-15", "2021-05-25", "2024-11-01"):
            page.locator("#historyDate").fill(date)
            snap("history-" + date)
        for unit in ("week", "month"):
            page.locator(f'[data-act=interval][data-k="{unit}"]').click()
            snap("history-" + unit)
        act(page, "open-events")
        snap("events")
        page.keyboard.press("Escape")
        for route in ("island", "about", "method", "system"):
            visit(page, route)
            snap(route)
            if route == "method":
                act(page, "lens", 1)
                snap("method-later")
        edge.inspect_modes(page, gallery(page, dest, "state-"))
        visit(page, "world")
        edge.tour_steps(page, snap)
        visit(page, "world")
        act(page, "quick")
        here(page, "slide")
        snap("quick")
        act(page, "decide")
        here(page, "result")
        snap("quick-result")
    with isolated(browser, document, width, reduced=True, route="minds") as page:
        here(page, "minds")
        edge.check_shores(page)
        gallery(page, dest)("compare-minds")


def contingency_views(browser, document, folder, width):
    """Exercise real status components in addition to the demo's labelled state examples."""
    before = document.replace('<script type="module">', '<script type="text/plain">', 1)
    assert before != document
    with isolated(browser, before, width, fault=True, reduced=True) as page:
        assert page.locator("#startup").is_visible()
        gallery(page, folder)("startup")
    with isolated(browser, edge.damage_page(document, "missing-day"), width, fault=True) as page:
        edge.incomplete_strip(page)
        gallery(page, folder)("unreadable")
    with isolated(browser, document, width, flat=True, reduced=True) as page:
        snap = gallery(page, folder, "flat-")
        snap("home")
        visit(page, "island")
        snap("island")
        visit(page, "choose")
        answer(page, "101")
        adjust(page)
        snap("slide")
        act(page, "decide")
        here(page, "result")
        snap("result")
        visit(page, "minds")
        act(page, "mind", 3)
        snap("minds")

    cases = [
        (edge.missing_mind, "minds", edge.no_phantom_shore),
        ("failed", "log", edge.record_failure), ("cut", "rules", edge.cut_arm),
        ("budget-rule", "rules", edge.budget_rules),
    ]
    for builder, route, test in cases:
        body = builder(document) if callable(builder) else edge.damage_page(document, builder)
        with isolated(browser, body, width, reduced=True, flat=True, route=route) as page:
            test(page)
            if test == edge.no_phantom_shore:
                act(page, "mind", 3)
                assert "沒有有效的回答" in page.locator("#mindVoice").inner_text()
            elif test == edge.cut_arm:
                page.locator("#calendar").press("End")
                assert "AI 跑到這裡" in page.locator("[data-arm=gate]").inner_text()
            elif test == edge.budget_rules:
                page.locator("details", has_text="哪些決定缺了").last.evaluate(
                    "el=>el.scrollIntoView({block:'start',behavior:'instant'})")
            gallery(page, folder)("example-" + test.__name__, test != edge.budget_rules)


def compare_dry_dates(page):
    """Check the same arithmetic on synthetic records, outside the page's stored replay."""
    code = page.locator('script[type=module]').text_content()
    group = code[code.index("function incompleteArms("):code.index("function quartetLabels(")]
    outcomes = page.evaluate("""() => {
      const sample=false, dated=date=>date, arms=['A','B','C','D'].map(k=>[k,k])
      const policy={arms:{}}
      for(const [key] of arms)policy.arms[key]={days:[{date:'day1',capacity:100,end:.3}]}
      """ + group + """
      const question=comparisonQuestion(), wet=summaryArms()
      policy.arms.B.days[0].end=0
      policy.arms.D.days[0].end=0
      const tie=summaryArms()
      policy.arms.A.stopped='day2'
      const stopped=summaryArms(), partial=comparisonQuestion()
      policy.arms.A.days=[]
      return [wet, tie, stopped, summaryArms(), question, partial]
    }""")
    wet, tie, stopped, absent, question, partial = outcomes
    assert '沒有' in wet and '見底' in wet and '幾乎沒差' in wet, wet
    assert 'B、D' in tie and 'day1' in tie and '幾乎沒差' in tie, tie
    assert '停在半路' in stopped and 'day1' in stopped and '先用完' not in stopped, stopped
    assert '沒有共同' in absent and 'day1' not in absent, absent
    assert '見底' in question and '比到哪裡' in partial


def fixtures(browser, document):
    cases = [
        (edge.tie_case, "minds", edge.compare_ties),
        (edge.tie_case, "choose", edge.played_ties),
        (edge.short_week, "log", edge.mock_and_missing),
        (edge.missing_week_page, "history", edge.incomplete_week),
        (edge.counter_fixture, "choose", edge.counter_edges),
    ]
    for builder, route, test in cases:
        print("Exercise", test.__name__, flush=True)
        body = builder(document) if callable(builder) else edge.damage_page(document, builder)
        with isolated(browser, body, 390, reduced=True, flat=True, route=route) as page:
            test(page)
    with TemporaryDirectory() as tmp:
        file = (Path(tmp) / "incomplete.html").resolve()
        for name in ("terrain", "missing-day", "missing-coverage", "mixed", "no-rejections",
                     "past-stop", "extra-day", "bad-view", "bad-bounds", "extended-bounds"):
            print("Damaged copy", name, flush=True)
            file.write_text(edge.damage_page(document, name), encoding="utf-8")
            with isolated(browser, "", 390, file=file, route="history", fault=True) as page:
                edge.incomplete_strip(page)
                edge.offline_failure(page)


def delayed_landing(browser, document):
    """A delayed CSS landing cannot take away the visitor's comparison time."""
    with isolated(browser, document, 390, flat=True, route="choose") as page:
        page.add_style_tag(content="#aiLanding { animation-duration: 1.22s !important }")
        answer(page, "101")
        edge.reveal_sequence(page)
        act(page, "reopen")
        page.locator('#stage[data-beat="guess"]').wait_for()
        act(page, "finish")
        page.locator('#stage[data-page="result"]').wait_for(timeout=1100)
        act(page, "reopen")
        here(page, "reveal")
        page.emulate_media(reduced_motion="reduce")
        page.locator('#stage[data-page="result"]').wait_for(timeout=1100)


def slow_renderer(browser, document):
    """An unusably slow 3D context must hand the controls to the 2D canvas."""
    # Advance only the app's frame clock. Do not keep the device busy to simulate lag.
    original = "this.tick=this.tick.bind(this)"
    assert document.count(original) == 1
    modified = document.replace(original, """
    let at=performance.now()
    this.tick=()=>Landscape.prototype.tick.call(this,at+=280)""")
    modified = modified.replace("if (!this.scene) this.useFlat()", """
    window.startedIn3D=Boolean(this.scene)
    if (!this.scene) this.useFlat()""")
    with isolated(browser, modified, 390, route="minds") as page:
        assert page.evaluate("window.startedIn3D")
        here(page, "minds")
        # This is a synthetic frame-clock check. Rendering twelve frames on a
        # software-only runner can take longer than on accelerated devices.
        page.locator("#stage.flat").wait_for(timeout=24000)
        assert page.locator(".flatText").is_visible()
        view = page.locator("#view")
        frame = """c => new Promise(done=>requestAnimationFrame(()=>
            requestAnimationFrame(()=>done(c.toDataURL()))))"""
        view.press("Home")
        before = view.evaluate(frame)
        view.press("ArrowRight")
        assert before != view.evaluate(frame), "The flat view did not turn"
        act(page, "mind", 1)
        assert page.locator(".mind-shore").count() == 1
        visit(page, "history")
        page.locator("#historyDate").fill("2021-04-15")
        assert not page.locator("#view").is_visible()


def flat_handoff(browser, document):
    """Landing or skipping the opening should not snap the outlet across the map."""
    with isolated(browser, document, 1280, flat=True) as page:
        page.evaluate("""()=>{
          const proto=CanvasRenderingContext2D.prototype, draw=proto.drawImage
          const d=JSON.parse(document.querySelector('#terrain').textContent).shihmen
          const outlet=new DOMPoint(d.lip[0]+.5,(d.lip[1]+d.toe[1])/2+.5)
          window.outletX=[]
          proto.drawImage=function(image,...args){
            if(this.canvas.id==='view' && args[2]===d.w && args[3]===d.h)
              window.outletX.push(outlet.matrixTransform(this.getTransform()).x)
            return draw.call(this,image,...args)
          }
        }""")
        page.locator('#stage[data-beat=valley]').wait_for(timeout=20000)
        act(page, "finish")
        page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
        xs = page.evaluate("window.outletX")
        assert len(xs) >= 2 and max(xs) - min(xs) < 1, xs[-12:]
        print("Map outlet across landing", len(xs), min(xs), max(xs))


def flat_marker(page):
    """The historical Shimen marker must clear the phone heading."""
    page.evaluate("""()=>{
      const proto=CanvasRenderingContext2D.prototype, write=proto.fillText
      window.resetMapObserver=()=>{proto.fillText=write}
      proto.fillText=function(text,x,y,...args){
        if(this.canvas.id==='weather' && text==='石門'){
          const p=new DOMPoint(x,y).matrixTransform(this.getTransform())
          const rect=this.canvas.getBoundingClientRect()
          window.labelTop=rect.top+p.y*rect.height/this.canvas.height-18
        }
        return write.call(this,text,x,y,...args)
      }
    }""")
    try:
        visit(page, "island")
        page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")
        top, below = page.evaluate("""()=>[window.labelTop,
            document.querySelector('#content h1').getBoundingClientRect().bottom]""")
        assert top is not None and top >= below + 8, (top, below)
    finally:
        page.evaluate("window.resetMapObserver()")


def map_inputs(browser, document):
    """The fallback must depend on the same elevations and storage levels as 3D."""
    first = document.index('id="terrain">') + len('id="terrain">')
    end = document.index("</script>", first)
    grid = json.loads(document[first:end])

    def picture(route, body):
        with isolated(browser, body, 390, flat=True, reduced=True, route=route) as page:
            result = page.locator("#view").evaluate("""c=>new Promise(done=>
                requestAnimationFrame(()=>requestAnimationFrame(()=>{
                  const a=c.getContext('2d').getImageData(0,0,c.width,c.height).data
                  let hash=2166136261,water=0
                  for(let i=0;i<a.length;i+=4){
                    hash=Math.imul(hash^a[i],16777619)
                    if(a[i+2]>a[i]+68 && a[i+1]>a[i]+72) water++
                  }
                  done([hash,water,a.length/4])
                })))""")
            assert result[2] > 1000
            return result

    def changed():
        payload = json.dumps(grid, ensure_ascii=False).replace("<", r"\u003c")
        return document[:first] + payload + document[end:]

    with isolated(browser, document, 390, flat=True, reduced=True) as page:
        flat_marker(page)
    original = picture("world", document)
    # Only in this disposable renderer probe, set every knot below the basin.
    lake = grid["shihmen"]["lakes"][0]
    lake["lv"] = [z - 1000 for z in lake["lv"]]
    dry = picture("world", changed())
    assert original[0] != dry[0] and original[1] > dry[1], (original, dry)
    island = picture("island", document)
    grid["taiwan"]["z"] = [0] * len(grid["taiwan"]["z"])
    assert island[0] != picture("island", changed())[0]
    print("Map input checks", original, dry, island)

    for name, invalid in (("lv", [206]), ("lv", [206]*21), ("rle", [0, -1]), ("rle", [])):
        grid = json.loads(document[first:end])
        grid["shihmen"]["lakes"][0][name] = invalid
        with isolated(browser, changed(), 390, flat=True, fault=True, route="world") as page:
            assert "地形檔案無法讀取" in page.locator("body").inner_text(), (name, invalid)
            edge.incomplete_strip(page)
    print("Invalid level and shoreline data rejected before display")


def preview_links(browser, source, width, *, example=True):
    """Open the actual standalone documents and decode each declared poster offline."""
    paths = dict(ROUTES)
    if not example:
        paths.pop("system")
        assert not (source.parent/"system.html").exists()
        assert not (source.parent/"cards/system.jpg").exists()
    document = source.read_text(encoding="utf-8")
    data = json.loads(re.search(r'id="replay">(.+?)</script>', document)[1])
    story = edge.story_views(data["policy"]["arms"]["gate"]["records"])
    paths.update({f"tour-{n}": title for n, title in enumerate(story, 1)})
    for name, view in paths.items():
        file = source if name == "world" else source.with_name(name + ".html")
        with isolated(browser, "", width, file=file, flat=True, reduced=True) as page:
            here(page, view)
            assert page.locator("body").get_attribute("data-entry") == name
            if name.startswith("tour-"):
                assert page.locator("#stage").get_attribute("data-tour") == name[5:]
            if name == "tour-6":
                edge.may_range(page)
            assert page.title() == page.locator('[property="og:title"]').get_attribute("content")
            image = page.locator('[property="og:image"]').get_attribute("content")
            assert image == f"cards/{name}.jpg"
            body = (source.parent / image).read_bytes()
            dimensions = page.evaluate("""data=>new Promise((resolve,reject)=>{
                const image=new Image()
                image.onload=()=>resolve([image.naturalWidth,image.naturalHeight])
                image.onerror=()=>reject(new Error('Preview decode failed'))
                image.src='data:image/jpeg;base64,'+data
            })""", b64encode(body).decode("ascii"))
            assert dimensions == [1200, 630]
            if name == "choose":
                act(page, "chapters")
                check_copy(page, "https://github.com/WenyuChiou/taiwan-reservoir-worlds")
                original = page.url
                page.evaluate("()=>{location.hash='tour-1'}")
                here(page, "island")
                assert page.url == original + "#tour-1"
                page.evaluate("()=>history.back()")
                here(page, "quiz")
                assert page.url == original
                assert page.locator('[property="og:image"]').get_attribute('content') == image
            print("Preview", file.name, dimensions, page.title(), flush=True)


def check_copy(page, expected):
    """Exercise both outcomes without requesting the operating system clipboard."""
    page.evaluate("""()=>{
        Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
          writeText:async text=>{window.linkCopy=text}
        }})
    }""")
    act(page, "copy-page", by_key=True)
    assert page.evaluate("window.linkCopy") == expected
    assert "已複製連結" in page.locator(".copy-box").inner_text()
    page.evaluate("()=>{navigator.clipboard.writeText=async()=>{throw Error('denied')}}")
    act(page, "copy-page")
    assert page.locator(".copy-box input[readonly]").input_value() == expected
    page.keyboard.press("Escape")


def private_choice(browser, document, width):
    with isolated(browser, document, width, flat=True, reduced=True, route="choose") as page:
        page.evaluate("()=>history.replaceState(null,'','/example/index.html?fps=1#choose')")
        answer(page, "101")
        adjust(page)
        act(page, "decide")
        here(page, "result")
        act(page, "card")
        page.locator("#download a").wait_for()
        check_copy(page, "http://127.0.0.1/example/choose.html")
        visit(page, "world")
        act(page, "go-tour-1")
        here(page, "island")
        act(page, "step-menu")
        check_copy(page, "http://127.0.0.1/example/tour-1.html")
        print("Only clean chapter links, denied clipboard fallback works")


def file_check(browser, source):
    with isolated(browser, "", 390, file=source, reduced=True, route="tour-9") as page:
        edge.tour_return(page)
    with isolated(browser, "", 390, file=source, route="log", height=470) as page:
        edge.tape_reading(page)


def main():
    from playwright.sync_api import sync_playwright

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("browser", choices=["chromium", "webkit", "firefox", "phone", "atlas"])
    parser.add_argument("--site", type=Path, default=ROOT / "web/dist/index.html")
    parser.add_argument("--out", type=Path, default=ROOT / "browser-output")
    args = parser.parse_args()
    if not __debug__:
        parser.error("These checks require assertions")
    source = args.site.resolve(strict=True)
    document = source.read_text(encoding="utf-8")
    print("Input", sha256(source.read_bytes()).hexdigest(), flush=True)
    phone = args.browser == "phone"
    atlas = args.browser == "atlas"
    width = 390 if phone else 1280
    engine = "chromium" if phone or atlas else args.browser
    folder = args.out / args.browser
    folder.mkdir(exist_ok=False, parents=True)
    errors = []

    def exercise(name, function, *values):
        print("Starting", name, flush=True)
        try:
            function(*values)
        except Exception as error:
            error.add_note(name)
            errors.append(error)
            print("Failed", name, type(error).__name__, str(error)[:360], flush=True)

    with sync_playwright() as pw:
        options = {"args": ["--enable-unsafe-swiftshader"]} if engine == "chromium" else {}
        browser = getattr(pw, engine).launch(**options)
        try:
            if atlas:
                for w in SCREENS:
                    exercise(f"Atlas {w}", gallery_run, browser, document, folder / str(w), w)
                    exercise(f"Status {w}", contingency_views, browser, document, folder / str(w), w)
                exercise("Damaged copies", fixtures, browser, document)
                exercise("Very slow renderer", slow_renderer, browser, document)
                exercise("Terrain with WebGL disabled", map_inputs, browser, document)
                exercise("Map landing", flat_handoff, browser, document)
            else:
                exercise("Saved decision", play, browser, document, folder, args.browser, width, phone)
                exercise("Keyboard", reduced, browser, document, width, phone, folder, phone)
                exercise("Static previews", preview_links, browser, source, width)
                exercise("Copy only the chapter", private_choice, browser, document, width)
                if engine == "chromium" and not phone:
                    exercise("Single file", file_check, browser, source)
                    exercise("Delayed drop", delayed_landing, browser, document)
        finally:
            browser.close()
    if errors:
        raise ExceptionGroup("Browser checks failed", errors)
    print("All browser checks passed", args.browser)


if __name__ == "__main__":
    main()
