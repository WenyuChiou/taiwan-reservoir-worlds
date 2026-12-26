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
