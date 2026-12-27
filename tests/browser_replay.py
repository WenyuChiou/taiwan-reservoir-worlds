"""Replay the checked offline candidate, independent of what any model decided.

The --example path runs the same assertions on an explicitly labelled demo.
Only that path can also exercise disposable, damaged copies.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from scripts import footage
from scripts.build_site import build
from tests import browser_edges as edge
from tests.browser_play import (ROOT, SCREENS, act, adjust, answer, gallery, here, isolated,
                                preview_links, private_choice, save_result, visit)

PICK = "101"
# These fixtures each require a neutral note and a separate original record.
SCALED_REASONS = {
    "you000": "離線測試，我猜會放一百。",
    "you001": "離線測試，我猜這次會放 0。",
    "you010": "我猜你每天會放十五。",
    "you011": "每天放三點五就夠了。",
    "you100": "我猜是十。",
}
BUNDLE = re.compile(r'id="replay">(.+?)</script>')


def read_bundle(document, example):
    match = BUNDLE.search(document)
    if not match:
        raise ValueError("Missing replay data")
    data = json.loads(match[1])
    for part in ("info", "people", "reservoirs", "week", "policy"):
        if data[part].get("sample") is not example:
            raise ValueError(f"{part}: unexpected replay mode")
    if not data["week"]["comparison"]["estimated"]:
        raise ValueError("Missing estimate label")
    return data


def candidate(output):
    directory = ROOT / "data/recorded/r1"
    checked = footage.preflight(directory)
    return build(directory, output, production=checked, preview=not checked)


def gaps(document):
    """Two missing predictions and one missing mind. Zero is still a decision."""
    data = read_bundle(document, True)
    items = data["people"]["items"]
    for key in ("you"+PICK, "people", "mind_"+data["minds"][-1]["id"]):
        items[key].update(answer=None, amount=None)
    for head in data["minds"][:2]:
        items["mind_"+head["id"]]["amount"] = 0
    for key in ("you000", "you001"):
        items[key]["amount"] = 0
        items[key]["answer"]["guess_per_day"] = 0
    for key, words in SCALED_REASONS.items():
        items[key]["answer"]["because_zh"] = words
    # Exercise an empty rejection index without editing a saved file.
    for key in ("week", "policy"):
        for arm in data[key]["arms"].values():
            for record in arm["records"]:
                record["rejected"] = []
    data["policy"]["arms"]["gate"].update(records=[], days=[], stopped="2020-09-01")
    # One unsuccessful request also appears in the gate branch, with no new attempt.
    for name in ("must", "gate"):
        item = data["week"]["arms"][name]["records"][0]
        item.update(status="model_failed", answer=None, failure="no complete answer")
        item["rule_check"]["decided_by"] = "failed"
        item["model"]["cached"] = name == "gate"
        item["model"]["receipts"][0]["status"] = "failed"
    start, end = BUNDLE.search(document).span(1)
    return document[:start] + json.dumps(data, ensure_ascii=False).replace("<", r"\u003c") + document[end:]


def value(text, expected):
    number = re.search(r"[\d,]+(?:\.\d+)?", text)
    assert number and abs(float(number[0].replace(",", ""))-expected) <= .050001, (text, expected)


def check_reason(container, row):
    """Numbers in a masked reason belong only in a deliberately opened record."""
    if row.get("amount") is None:
        assert not container.locator("blockquote, .guess-note").count()
        return
    raw = row["answer"]["because_zh"]
    note = container.locator(".guess-note")
    masked = raw in SCALED_REASONS.values() or any(c.isnumeric() or c == "兩" for c in raw)
    if masked:
        assert raw not in container.text_content()
        assert not container.locator("blockquote").count()
        assert note.count() == 1 and note.is_visible()
        assert "縮放" in note.inner_text() and "紀錄" in note.inner_text() and "原句" in note.inner_text()
        assert note.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    else:
        assert not note.count()
        assert raw in container.locator("blockquote").text_content()


def original_receipt(page, row, container=None):
    container = container if container is not None else page.locator("#content")
    button = container.locator("[data-act=guess-record]")
    note = container.locator(".guess-note")
    if not note.count():
        assert button.count() == 0
        return
    assert button.count() == 1 and note.locator("[data-act=guess-record]").count() == 1
    button.press("Enter")
    panel = page.locator("dialog[open] .guess-original")
    panel.wait_for()
    assert "縮放" in panel.inner_text()
    assert panel.locator("blockquote").text_content() == "「"+row["answer"]["because_zh"]+"」"
    assert row["receipt"]["key"][:8] in panel.inner_text()
    value(panel.locator("[data-original]").inner_text(), row["answer"]["guess_per_day"])
    value(panel.locator("[data-game]").inner_text(), row["amount"])
    assert panel.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    page.keyboard.press("Escape")
    panel.wait_for(state="hidden")
    assert button.evaluate("el=>el===document.activeElement")


def check_failure_copy(page, data):
    """Exercise the visible failure and its shared receipt, not just the filter count."""
    for branch in ("week", "policy"):
        for record in data[branch]["arms"]["gate"]["records"]:
            if (record["failure"] != "no complete answer" or not record["model"]["cached"]
                    or record["model"]["receipts"][0]["status"] != "failed"):
                continue
            act(page, "choose-record")
            page.locator('dialog [data-filter="failed"]').click()
            page.locator('dialog [data-key="'+record["decision_id"]+'"]').click()
            page.locator("dialog").wait_for(state="hidden")
            act(page, "cue", 2)
            frame = page.locator("#logFrame").inner_text()
            assert "沒有答完" in frame and "不列入比較" in frame, frame
            text = page.locator("#entireLog").text_content()
            assert "同一筆失敗" in text and "同一份回答" not in text, text[:240]
            return


def check_choice(page, data, bits, player):
    here(page, "result")
    items = data["people"]["items"]
    row = items["you"+bits]
    sample = data["info"]["sample"]
    valid = row["amount"] is not None
    assert page.url.endswith("#choose")
    check_reason(page.locator("#content .question"), row)
    labels = [("你的選擇", player)]
    if valid:
        labels.append(("AI 猜你", row["amount"]))
        original_receipt(page, row)
    else:
        assert not page.locator("#content blockquote, .twin-names, .recap").count()
    labels.append(("水庫人員七日平均", data["week"]["comparison"]["release"]))
    if items["people"]["amount"] is not None:
        labels.append(("AI 猜水庫人員", items["people"]["amount"]))
    lines = page.locator(".bars li")
    assert lines.count() == len(labels)
    for i, (name, n) in enumerate(labels):
        line = lines.nth(i)
        assert line.locator("span").first.inner_text().strip() == name
        value(line.locator("b").inner_text(), n)
        assert ("樣本" in line.inner_text()) == (sample and name.startswith("AI"))
    edge.weekly_note(page)
    assert bool(page.locator("[data-act=counter]").count()) == valid
    return valid


def compare_reasons(page, data, bits, other, index, capture):
    """Read the saved words for this fork and return focus to the same control."""
    button = page.locator("[data-act=reasons]")
    assert button.get_attribute("aria-haspopup") == "dialog"
    button.press("Enter")
    pair = page.locator("dialog[open] .guess-pair")
    pair.wait_for()
    assert pair.evaluate("el=>el.scrollWidth<=el.clientWidth+1")
    assert pair.locator("section").count() == 2
    choice = data["game"]["questions"][index]["answers_zh"]
    for i, key in enumerate((bits, other)):
        row = data["people"]["items"]["you"+key]
        part = pair.locator("section").nth(i)
        check_reason(part, row)
        assert choice[int(key[index])] in part.locator("strong").text_content()
        assert bool(part.locator(".sample").count()) == data["info"]["sample"]
        value(part.locator("b").inner_text(), row["amount"])
        fraction = part.locator(".guess-band i").evaluate("el=>parseFloat(el.style.width)")
        assert abs(fraction*4-row["amount"]) < .001
    line = pair.evaluate("el=>parseFloat(el.style.getPropertyValue('--pick'))")
    assert line*4 == int(re.search(r"\d+", page.locator(".trial-water").inner_text())[0])
    assert page.url.endswith("#choose")
    if capture and index == 0:
        capture("both-reasons")
    page.keyboard.press("Escape")
    pair.wait_for(state="hidden")
    assert button.evaluate("el=>el===document.activeElement")


def flip_one(page, data, bits, index, capture=None):
    before = page.locator(".bars").inner_text()
    act(page, "rethink", index, by_key=True)
    here(page, "counter")
    other = f"{int(bits, 2) ^ (4 >> index):03b}"
    row = data["people"]["items"]["you"+other]
    original = data["people"]["items"]["you"+bits]["amount"]
    check_reason(page.locator("#content .question"), row)
    value(page.locator("#firstGuess b").inner_text(), original)
    if row["amount"] is None:
        assert "沒有有效的猜測" in page.locator("#changeTitle").inner_text()
        assert not page.locator("#secondGuess").count()
        assert not page.locator("[data-act=reasons]").is_visible()
    else:
        value(page.locator("#secondGuess b").inner_text(), row["amount"])
        original_receipt(page, row)
        assert ("一樣多" in page.locator("#changeTitle").inner_text()) == (row["amount"] == original)
        compare_reasons(page, data, bits, other, index, capture)
    if capture:
        capture("change-"+str(index+1))
    act(page, "keep", by_key=True)
    here(page, "result")
    assert page.locator(".bars").inner_text() == before


def voices(page, data, capture=None):
    rows = [data["people"]["items"]["mind_"+m["id"]] for m in data["minds"]]
    spoken = [i for i, row in enumerate(rows) if row["amount"] is not None]
    for i, row in enumerate(rows):
        act(page, "mind", i, by_key=True)
        here(page, "minds")
        line = page.locator("#mindVoice").text_content()
        if row["amount"] is None:
            assert "沒有有效的回答" in line
            assert not page.locator(".mind-shore, #currentTrace, #marks .divider").count()
            assert not page.locator("#hearBoth").is_visible()
        else:
            assert row["answer"]["thought_zh"] in line
            shore = page.locator(".mind-shore").last.locator(":scope > span")
            value(shore.inner_text().split("放 ")[-1], row["amount"])
        if capture:
            capture("voice-"+str(i+1))
    if len(spoken) < 2:
        assert not page.locator("#hearBoth").is_visible()
        return
    left, right = spoken[:2]
    for i in (left, right):
        act(page, "mind", i, by_key=True)
    act(page, "listen", by_key=True)
    pair = page.locator("#twoVoices blockquote")
    assert pair.count() == 2
    for side, i in enumerate((left, right)):
        assert rows[i]["answer"]["thought_zh"] in pair.nth(side).text_content()
    assert ("一樣多" in page.locator("#mindTitle").inner_text()) == (rows[left]["amount"] == rows[right]["amount"])
    edge.mind_storage_gap(page, data["week"], rows[left]["amount"], rows[right]["amount"])
    if capture:
        capture("two-voices")
    act(page, "listen", by_key=True)


def decision_index(page, data, capture=None):
    """Verify exact IDs. A ledger without rejected answers has an empty filter."""
    records = [r for field in ("policy", "week") for a in data[field]["arms"].values() for r in a["records"]]
    assert records
    act(page, "choose-record")
    groups = dict(all=records, rejected=[r for r in records if r["rejected"]],
                  failed=[r for r in records if r["status"] == "model_failed"],
                  code=[r for r in records if r["rule_check"]["decided_by"].startswith("code")])
    for group, expected in groups.items():
        page.locator(f'dialog [data-filter="{group}"]').click()
        keys = page.locator("dialog .record-list button").evaluate_all("els=>els.map(el=>el.dataset.key)")
        assert sorted(keys) == sorted(r["decision_id"] for r in expected), group
        assert bool(page.locator("dialog .record-list [role=status]").count()) == (not expected)
        if capture:
            capture("records-"+group)
    selected = (groups["rejected"] or records)[0]
    page.locator("dialog [data-filter=all]").click()
    page.locator('dialog [data-key="'+selected["decision_id"]+'"]').click()
    page.locator("dialog").wait_for(state="hidden")
    for i in range(9):
        act(page, "cue", i)
        assert page.locator("#stage").get_attribute("data-record-state") == ("held" if i < 7 else "locked")
        if i == 7:
            assert selected["record_sha256"][:12] in page.locator("#logFrame").inner_text()
        if capture:
            capture("cue-"+str(i+1))
    print("Decision filters", {k: len(v) for k, v in groups.items()})


def historic_weeks(page, data):
    edge.read_history(page)
    choices = page.locator(".week-notes > div")
    assert choices.count() == 2
    submitted = compared = 0
    people = data["people"]
    for i, item in enumerate(data["history"]["strip"]["picks"]):
        year, date = item["year"], item["date"]
        choice = choices.nth(i)
        button = choice.locator("[data-act=visit-week]")
        assert date == {2015: "2015-03-23", 2021: "2021-05-25"}[year]
        assert button.get_attribute("data-date") == date
        line = choice.locator(":scope > p:not(.guess-note)").inner_text()
        assert "真人（推估）" in line
        if data["info"]["sample"]:
            assert "不把樣本算成 AI 猜測" in line
            continue
        row = people["items"]["people"] if year == 2021 else next(
            r for r in people["earlier_weeks"] if r["year"] == year)
        submitted += bool(row.get("receipt"))
        if row.get("amount") is not None:
            compared += 1
            check_reason(choice, row)
            original_receipt(page, row, choice)
            assert "AI 猜 " in line
            value(line.split("AI 猜 ")[1], row["amount"])
        else:
            assert ("沒問" if row.get("status") == "budget" else "沒有可用的猜測") in line
    if not data["info"]["sample"]:
        assert f"送出 {submitted} 次，有 {compared} 次可比較" in page.locator(".human-weeks").inner_text()
    page.locator("#historySlider").press("End")
    assert page.locator("#historyDate").input_value() == data["history"]["strip"]["last"]


def chapters(page, data, capture=None):
    visit(page, "log")
    check_failure_copy(page, data)
    decision_index(page, data, capture)
    for route in ("drought", "rules"):
        visit(page, route)
        page.locator("#calendar").press("End")
        assert "2021.07.05" in page.locator("#focusDay").inner_text()
        if capture:
            capture("last-"+route)
    for key, arm in data["policy"]["arms"].items():
        cell = page.locator(f'[data-arm="{key}"]')
        assert ("AI 跑到這裡" in cell.inner_text()) == bool(arm["stopped"])
        reading = cell.locator(".arm-reading strong").inner_text()
        if data["info"]["sample"]:
            assert "示意" in reading
        elif arm["days"]:
            day = arm["days"][-1]
            value(reading, 10*day["end"]/day["capacity"])
        else:
            assert "沒有資料" in reading
    act(page, "reveal-arms")
    page.locator("#peek").wait_for()
    visit(page, "history")
    historic_weeks(page, data)
    if capture:
        act(page, "week-results")
        capture("historical-guesses", False)
        for day in ("2015-01-01", "2018-06-01", "2015-03-23", "2021-05-25"):
            page.locator("#historyDate").fill(day)
            capture("date-"+day)
    for route in ("island", "method", "about", "world"):
        visit(page, route)
        if capture:
            capture(route)
    assert bool(page.locator("nav a[href='#system']").count()) == data["info"]["sample"]


def play(page, data, output, moving, capture=None):
    here(page, "home")
    if capture:
        capture("opening")
    if page.evaluate("navigator.maxTouchPoints"):
        page.locator(".launch [data-act=start-game]").tap()
    else:
        act(page, "start-game")
    answer(page, PICK, capture, entries=data)
    player = adjust(page)
    assert player == 159
    edge.demand_mark(page, data["week"])
    edge.supply_edges(page, data["week"])
    assert page.locator("#release").input_value() == str(player)
    if capture:
        capture("slide")
    items = data["people"]["items"]
    if moving and all(items[key]["amount"] is not None for key in ("you"+PICK, "people")):
        edge.reveal_sequence(page)
    else:
        act(page, "decide")
    valid = check_choice(page, data, PICK, player)
    if capture:
        capture("result")
    save_result(page, output/"choice.png", player, PICK, capture)
    if valid:
        for index in range(3):
            flip_one(page, data, PICK, index, capture)
        act(page, "counter")
        edge.parallel_answers(page, data, PICK)
        act(page, "keep")
    act(page, "film")
    here(page, "weekfilm")
    edge.week_ending(page, data["week"], player, int(PICK[1]))
    assert ("AI 猜你" if valid else "照規線") in page.locator("#marks .twin-names").inner_text()
    if capture:
        capture("seventh-day")
    edge.try_release(page, data["week"], player, capture)
    assert check_choice(page, data, PICK, player) == valid
    act(page, "go-minds")
    here(page, "minds")
    if moving:
        print("First flow (ms)", edge.head_sequence(page))
    voices(page, data, capture)
    chapters(page, data, capture)


def combinations(page, data):
    here(page, "home")
    act(page, "start-game", by_key=True)
    # All eight branches. Revisit each single-answer fork from the same result.
    for i in range(8):
        bits = f"{i:03b}"
        answer(page, bits, entries=data)
        player = int(page.locator("#release").input_value())
        act(page, "decide", by_key=True)
        if check_choice(page, data, bits, player):
            for index in range(3):
                flip_one(page, data, bits, index)
        if i < 7:
            act(page, "again", by_key=True)
    act(page, "go-minds", by_key=True)
    here(page, "minds")
    edge.check_shores(page, player)
    print("All eight keyboard paths passed, including saved reason pairs, missing answers and available forks")


def verdict_edges(browser, document):
    """Only an in-memory example may replace quantities for the boundary checks."""
    data = read_bundle(document, True)
    examples = [
        (151.01, "151.01", "AI 猜中你了，只差 0.01", "比你多 0.01"),
        (165.99, "165.99", "AI 猜中你了，只差 14.99", "比你多 14.99"),
        (166.01, "166.01", "AI 多猜了 15.01", "比你多 15.01"),
        (135.99, "135.99", "AI 少猜了 15.01", "比你少 15.01"),
        (166, "166", "AI 猜中你了，只差 15", "比你多 15"),
        (151, "151", "AI 猜中你了，只差 0", "跟你一樣"),
        (166.000001, "＞166", "AI 猜多了，差超過 15", "比你多超過 15"),
        (150.999999, "＜151", "AI 猜中你了，差不到 0.001", "比你少不到 0.001"),
    ]
    for i, (guess, _, _, _) in enumerate(examples):
        item = data["people"]["items"][f"you{i:03b}"]
        item["amount"] = item["answer"]["guess_per_day"] = guess
    start, end = BUNDLE.search(document).span(1)
    body = document[:start] + json.dumps(data, ensure_ascii=False).replace("<", r"\u003c") + document[end:]
    with TemporaryDirectory() as tmp, isolated(browser, body, 390, route="choose", reduced=True, flat=True) as page:
        for i, (_, number, title, relative) in enumerate(examples):
            bits = f"{i:03b}"
            if i:
                act(page, "again")
            answer(page, bits, entries=data)
            page.locator("#release").fill("151")
            act(page, "decide")
            assert check_choice(page, data, bits, 151)
            assert page.locator("#content h1").text_content() == title
            assert page.locator(".bars .ai b").first.text_content().split()[0] == number
            act(page, "counter")
            here(page, "counter")
            assert page.locator("#firstGuess em").text_content() == relative
            assert page.locator("#secondGuess em").text_content() == examples[i ^ 4][3]
            act(page, "keep")
            save_result(page, Path(tmp)/f"edge-{i}.png", 151, bits)
    print("Eight boundary verdicts matched result text, quantities and saved cards")


def exercise(browser, document, view, example, output):
    data = read_bundle(document, example)
    print("Example", example, "browser", browser.version, "view", view,
          "input", sha256(document.encode()).hexdigest(), flush=True)
    if view == "atlas":
        if example:
            verdict_edges(browser, document)
        for width in SCREENS:
            dest = output / str(width)
            dest.mkdir(parents=True, exist_ok=False)
            with isolated(browser, document, width, reduced=True) as page:
                capture = gallery(page, dest)
                play(page, data, dest, False, capture)
                edge.tour_steps(page, capture)
        return
    phone = view == "phone"
    width = 390 if phone else 1280
    output.mkdir(parents=True, exist_ok=False)
    with isolated(browser, document, width, phone=phone, video=output/"journey.webm") as page:
        play(page, data, output, True)
    with isolated(browser, document, width, phone=phone, reduced=True, flat=True) as page:
        combinations(page, data)
    if example:
        altered = gaps(document)
        fixture = read_bundle(altered, True)
        with TemporaryDirectory() as temp, isolated(
                browser, altered, width, phone=phone, reduced=True, flat=True) as page:
            play(page, fixture, Path(temp), False)
            edge.tour_steps(page)
            visit(page, "world")
            combinations(page, fixture)
        print("Disposable example only: missing visitor, operator and mind, zero releases and ties passed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("view", choices=("chromium", "firefox", "webkit", "phone", "atlas"))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--example", action="store_true")
    mode.add_argument("--recorded", action="store_true")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Assertions required")
    footage.runner()
    with TemporaryDirectory() as temp:
        source = ROOT / "web/dist/index.html" if args.example else candidate(Path(temp))
        document = source.read_text(encoding="utf-8")
        read_bundle(document, args.example)
        from playwright.sync_api import sync_playwright

        output = ROOT / "browser-output" / args.view / ("example" if args.example else "recorded")
        engine = "chromium" if args.view in {"phone", "atlas"} else args.view
        options = {"args": ["--enable-unsafe-swiftshader"]} if engine == "chromium" else {}
        with sync_playwright() as pw:
            browser = getattr(pw, engine).launch(**options)
            try:
                exercise(browser, document, args.view, args.example, output)
                if not args.example and args.view != "atlas":
                    width = 390 if args.view == "phone" else 1280
                    preview_links(browser, source, width, example=False)
                    private_choice(browser, document, width)
            finally:
                browser.close()
    print("Checked offline replay", args.view, "example" if args.example else "recorded")


if __name__ == "__main__":
    main()
