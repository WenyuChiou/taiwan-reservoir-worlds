"""Reproduce a tie with a third, non-adjacent mind in a disposable demo.

Browser-only tests are driven by an existing Playwright page on a standard runner.
The ordinary Python test suite has no browser dependency.
"""
import json
import re


def tie_case(document):
    match = re.search(r'id="replay">(.+?)</script>', document)
    data = json.loads(match[1])
    assert data["info"]["sample"] is True
    for mind, amount in zip(data["minds"][:3], [100, 150, 100], strict=True):
        data["people"]["items"]["mind_" + mind["id"]]["amount"] = amount
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    return document[:match.start(1)] + payload + document[match.end(1):]


def compare_ties(page):
    for i in (0, 1, 2):
        page.locator(".mind").nth(i).click()
    effect = page.locator("#mindEffect")
    message = effect.inner_text()
    assert "怕失去" in message and "少放 50" in message, message
    page.locator(".mind").nth(0).click()
    message = effect.inner_text()
    assert "照習慣" in message and "這兩種想法，這次放得一樣多" in message, message


def navigation_layout(page):
    """Each label fits its own hit area, even in a scrolling navigation bar."""
    names = page.locator("#nav nav a").evaluate_all("""links=>links.map(a=>({
      label:a.textContent, width:a.clientWidth, text:a.scrollWidth, height:a.clientHeight
    }))""")
    assert names and all(
        n["text"] <= n["width"] + 1 and min(n["width"], n["height"]) >= 44
        for n in names
    ), names


def short_week(document):
    """A valid partial week ends before the seventh day's close."""
    match = re.search(r'id="replay">(.+?)</script>', document)
    data = json.loads(match[1])
    assert data["info"]["sample"] is True
    gate = data["week"]["arms"]["gate"]
    gate["stopped"] = gate["days"].pop()["date"]
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    return document[:match.start(1)] + payload + document[match.end(1):]


def mock_and_missing(page):
    text = page.locator("#below").inner_text()
    visible = "每一題只問了一次" not in text and "沒有呼叫模型" in text
    page.locator('#nav a[href="#island"]').click()
    page.locator('#stage[data-page="island"]').wait_for()
    missing = "第七天沒有資料" in page.locator(".map-explain").inner_text()
    assert visible and missing, (visible, missing)
