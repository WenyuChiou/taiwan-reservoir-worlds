"""Reproduce a tie with a third, non-adjacent mind in a disposable demo.

Browser-only tests are driven by an existing Playwright page on a standard runner.
The ordinary Python test suite has no browser dependency.
"""
from datetime import date as iso_date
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
    for selector in ("#nav .brand", "#nav .mode"):
        fits = page.locator(selector).evaluate("el=>el.scrollWidth<=el.clientWidth+1")
        assert fits, f"Header overlaps the next item at {selector}"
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


def rationing_day(page):
    """The tour opens on a sourced restriction inside the current calendar."""
    assert page.locator("#historyDate").input_value() == "2015-04-08"
    assert "供五天，停兩天" in page.locator("#riverEvent").inner_text()
    assert "24.3%" in page.locator("#stock").inner_text()
    assert "日末蓄水率" in page.locator("#stock").inner_text()
    assert not page.locator("#stage.no-level").count()


def river_edges(page):
    """Check narrow axis labels, unsupported stocks, source precision and flow units."""
    bar = page.locator("#historySlider")
    bar.wait_for()
    layout = page.locator(".yearmarks").evaluate("""node=>[...node.children]
       .filter(a=>a.offsetWidth).every(a=>a.clientHeight<=node.clientHeight)""")
    assert layout, "A year label wrapped across the date controls"
    date = page.locator("#historyDate")
    stocks = page.locator("#stock")
    assert date.get_attribute("min") == "2015-01-01"
    assert date.get_attribute("max") == "2026-12-26"
    assert bar.get_attribute("max") == "4377"
    assert page.locator(".yearmarks span").all_text_contents() == ["2015", "2018", "2021", "2024", "2026"]
    page.locator('[data-act="river-go"][data-date="2015-04-08"]').click()
    rationing_day(page)
    page.locator('[data-act="check-levels"]').click()
    assert page.locator("dialog .source-rows>div").count() == 53
    assert all(d >= "2015.01.01" for d in page.locator("dialog [data-act=read-stock]").all_text_contents())
    page.locator('dialog [data-act=read-stock][data-date="2015-03-23"]').click()
    assert date.input_value() == "2015-03-23"
    date.fill("2015-03-23")
    assert "15:00" in stocks.inner_text() and "4,038.43" in stocks.inner_text()
    assert "日末蓄水率" in stocks.inner_text()
    date.fill("2015-01-10")
    assert "蓄水留白" in stocks.inner_text() and "事後同日差額換算" in stocks.inner_text()
    date.fill("2021-05-24")
    assert all(t in stocks.inner_text() for t in ("14:00", "17:00", "1,722", "1,803", "2,005.1"))
    # No fake lake or dry reservoir for a missing year.
    date.fill("2018-02-02")
    assert "蓄水留白" in stocks.inner_text() and "6.153%" in stocks.inner_text()
    assert not page.locator("#view").is_visible()
    assert page.locator("#highland").is_visible()
    assert page.locator('.human-weeks button').count() == 2
    for when in ("2015-03-23", "2021-05-25"):
        page.locator(f'.human-weeks [data-date="{when}"]').click()
        assert date.input_value() == when
    date.fill("2021-04-15")
    assert "這段對不上" in stocks.inner_text() and "蓄水留白" in stocks.inner_text()
    date.fill("2021-04-14")
    assert "僅核一點" in stocks.inner_text()
    page.locator('[data-act="river-go"][data-date="2015-04-08"]').click()
    assert "蓄水率" in stocks.inner_text() and page.locator("#view").is_visible()
    assert "5 月 5 日暫停" in page.locator("#riverEvent").inner_text()
    page.locator('[data-act="open-events"]').click()
    assert page.locator("dialog .event-row").count() == 10
    assert page.locator("dialog .event-row a[href^='https://']").count() == 15
    page.locator('dialog button[data-n="0"]').click()
    assert date.input_value() == "2015-02-26"
    assert "第二階段限水" in page.locator("#riverEvent").inner_text()
    page.locator('button[data-k="month"]').click()
    assert "28 天合計" in page.locator("#historicalNumbers").inner_text()
    page.locator('button[data-k="day"]').click()
    date.fill("2020-10-14")
    assert "另外還有 1 件" in page.locator("#riverEvent").inner_text()
    page.locator('button[data-act="period-events"]').click()
    assert "16 日起" in page.locator("#modal").inner_text()
    page.locator('dialog [data-act="close"]').click()
    for _ in range(2):
        bar.press("ArrowRight")
    assert date.input_value() == "2020-10-16"
    assert "二期作" in page.locator("#riverEvent").inner_text()
    date.fill("2024-11-01")
    event = page.locator("#riverEvent").inner_text()
    assert "康芮" in event and "2,579 m³/s" in event
    date.fill("2021-09-13")
    assert "100.3%" in stocks.inner_text()
    page.locator('[data-act="river-go"][data-date="2026-12-26"]').click()
    assert date.input_value() == "2026-12-26"
    assert "蓄水留白" in stocks.inner_text()
    assert page.locator("#historicalNumbers b").all_text_contents() == ["10", "153.1", "93.1"]
    bar.press("ArrowLeft")
    assert date.input_value() == "2026-12-25"
    bar.press("End")
    assert date.input_value() == "2026-12-26"
    assert page.locator('[data-act="river-step"][data-dir="1"]').is_disabled()
    page.locator('button[data-k="week"]').click()
    assert "這期尚未完整" in page.locator("#historicalNumbers").inner_text()
    bar.press("Home")
    assert date.input_value() == "2015-01-01"
    assert "2015.01.01" in page.locator("#spanDate").inner_text()
    assert "蓄水留白" in stocks.inner_text()
    assert page.locator('[data-act="river-step"][data-dir="-1"]').is_disabled()
    date.fill("2014-12-31")
    assert date.input_value() == "2015-01-01"
    page.locator('button[data-k="day"]').click()



def missing_week_page(document):
    """Use an instrumented sample copy only. Keep the shipped module closed."""
    match = re.search(r'id="replay">(.+?)</script>', document)
    data = json.loads(match[1])
    assert data["info"]["sample"] is True
    strip = data["history"]["strip"]
    pos = (iso_date(2015, 3, 23) - iso_date.fromisoformat(strip["first"])).days
    strip["rows"][pos][2] = None
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    text = document[:match.start(1)] + payload + document[match.end(1):]
    assert text.count('type="module"') == 1
    return text.replace('type="module">', 'type="module">\nwindow.deltaForTest=(a,b)=>operatorDelta(a,b)\n')


def incomplete_week(page):
    """A missing flow cannot give a weekly zero, and rounding follows both numbers."""
    word = page.locator(".human-weeks").inner_text()
    assert "七天放水紀錄不完整" in word and "真人（推估）0。" not in word, word[:410]
    assert page.evaluate("()=>window.deltaForTest(10.04,10.06)") == "少猜了不到 0.05"
    assert page.evaluate("()=>window.deltaForTest(10.04,10.03)") == "四捨五入到小數一位相同"


def transcript(page):
    """Every cue is selectable. Opening the index must halt replay."""
    page.locator('#stage[data-page="record"]').wait_for()
    page.locator('[data-act="repeat-record"]').click()
    page.locator('#content [data-act="choose-record"]').click()
    assert page.locator("#logControl").text_content() == "繼續"
    assert page.locator("dialog .record-list button").count() == 44
    page.locator('dialog [data-filter="rejected"]').click()
    page.locator("dialog .record-list button").first.click()
    page.locator('dialog').wait_for(state="hidden")
    dots = page.locator("#trackDots button")
    assert dots.count() == 9
    for k in range(9):
        dots.nth(k).click()
        assert dots.nth(k).get_attribute("aria-pressed") == "true"
        assert page.locator("#stage").get_attribute("data-beat") == f"record-{k+1}"
        assert page.locator("#stage").get_attribute("data-record-state") == ("locked" if k >= 7 else "held")
        assert ("閘門關閉" in page.locator("#gateStamp").inner_text()) == (k < 7)
        if k == 1:
            assert page.locator("#logFrame .candidate").count() == 3
            assert "改答" in page.locator("#logFrame .chosen").inner_text()
        if k == 4:
            assert "原答" in page.locator("#logFrame").inner_text()
            assert "AI 改答" in page.locator("#logFrame").inner_text()
            assert "上限" in page.locator("#logFrame").inner_text()
    page.locator('[data-act="back-record"]').click()
    assert page.locator('#logTitle').inner_text() == '鎖定'
    page.locator('[data-act="next-record"]').click()
    assert page.locator('#logTitle').inner_text() == '揭曉'
    page.locator('#content [data-act="choose-record"]').click()
    page.locator('dialog [data-filter="failed"]').click()
    assert "找不到" in page.locator(".record-list").inner_text()
    page.locator('dialog [data-filter="code"]').click()
    page.locator("dialog .record-list button").first.click()
    dots.nth(4).click()
    assert "程式" in page.locator("#logFrame .adopted").inner_text()
    page.locator('[data-act="all-record"]').click()
    assert page.locator('#entireLog details').first.get_attribute('open') is not None
    assert "鎖定指紋" in page.locator("#entireLog").inner_text()
    assert "不代表它真正的思考過程" in page.locator("#below").inner_text()
    raw = page.locator('#below > details').filter(has_text='原始判斷紀錄')
    raw.locator("summary").first.click()
    assert json.loads(raw.locator("pre").inner_text())["rule_check"]["decided_by"].startswith("code")


def tape_reading(page):
    """Scrolling the dam off a phone must not stop the visible transcript."""
    page.locator('#stage[data-page="record"]').wait_for()
    page.locator('[data-act="repeat-record"]').click()
    page.evaluate("() => window.scrollBy(0, document.querySelector('#land').getBoundingClientRect().bottom+40)")
    page.wait_for_timeout(450)
    assert page.locator('#land').bounding_box()['y'] + page.locator('#land').bounding_box()['height'] < 0
    assert 0 <= page.locator('#logTitle').bounding_box()['y'] < 470
    page.locator('#stage[data-beat="record-2"]').wait_for(timeout=6200)
    page.locator('#logControl').click()


def tape_scope(page):
    """Counts stay with their scenario even when the rule wording is identical."""
    page.locator('#stage[data-page="record"]').wait_for()
    data = json.loads(page.locator("#replay").text_content())
    for field, term in (("week", "那一週"), ("policy", "大旱")):
        gate = data[field]["arms"]["gate"]
        page.locator('#content [data-act="choose-record"]').click()
        page.locator('dialog [data-filter="gate"]').click()
        page.locator('dialog [data-key="' + gate["records"][0]["decision_id"] + '"]').click()
        page.locator('dialog').wait_for(state="hidden")
        section = page.locator('#below > details').filter(has_text="把關怎麼做")
        section.locator('summary').first.click()
        summary = section.inner_text()
        assert f"{term}的「有把關」" in summary, summary
        count = sum(len(r["rejected"]) for r in gate["records"])
        assert (f"共退回 {count} 次" if count else "沒有任何答案被退回") in summary, summary


def daily_note(page):
    limits = page.locator('#below .limits').last.inner_text()
    assert '當天的放水量' in limits and '七日平均' not in limits, limits


def weekly_note(page):
    weekly = page.locator('#below .limits').last.inner_text()
    assert '七日平均' in weekly and '5 月 25 日至 31 日' in weekly, weekly
    human = page.locator(".bars .human").inner_text()
    assert all(t in human for t in ("170.5", "水庫人員七日平均", "推估")), human
    label = page.locator("#stage .question .eyebrow").inner_text()
    assert "5/25–31" in label, label


def read_history(page):
    note = page.locator("#below > p").first.inner_text()
    assert all(t in note for t in ("2015.01.01", "2026.12.26", "分段重建", "2018 年", "留白")), note


def four_demo(page):
    reveal = page.locator('[data-act="reveal-arms"]')
    title = reveal.inner_text()
    assert '四格' in title and '見底' not in title, title
    reveal.press('Enter')
    text = page.locator('#peek').inner_text()
    assert '樣本' in text and '水尺' in text and '起點' in text, text
    assert reveal.get_attribute('aria-expanded') == 'true'
    reveal.press('Enter')
    assert reveal.inner_text() == title and page.locator('#peek').is_hidden()
    assert reveal.get_attribute('aria-expanded') == 'false'


def actual_origins(page):
    """Exercise a historical replay with the sample model clearly marked."""
    page.locator('#stage[data-page="home"]').wait_for()
    data = json.loads(page.locator('#replay').text_content())
    assert data["info"]["sample"] is True and data['week']["comparison"]
    assert '8.9%' in page.locator('.front .subtitle').inner_text()
    page.locator('[data-act="start-game"]').first.click()
    assert "8.9%" in page.locator('.question .subtitle').inner_text()
    page.locator('[data-act=skip]').click()
    assert '8.9%' in page.locator('h1').inner_text()
    page.locator('nav a[href="#drought"]').click()
    page.locator("#levelNow").wait_for()
    page.locator('[data-act="seek"][data-date="2021-05-25"]').first.click()
    assert "10.2%" in page.locator("#levelNow").inner_text()
    page.locator('#below details summary').first.click()
    body = page.locator("#todayReport").inner_text()
    assert '20,266' in body and '20,300' in body, body
    assert '真人這天放 100 萬' in body, body
    daily_note(page)
    assert '用示範設定' not in page.locator('#below').inner_text()
    index = (iso_date(2021, 4, 15) - iso_date(2020, 9, 1)).days
    page.locator('#calendar').fill(str(index))
    assert "真人蓄水留白" in page.locator('#levelNow').inner_text()
    assert "真人這天放 164 萬" in page.locator("#todayReport").inner_text()
    path = page.locator('[data-trace="storage"] path[stroke-width]').first.get_attribute("d")
    assert path.count("M") == 2, "Do not bridge the gap"
    page.locator('nav a[href="#method"]').click()
    page.locator('#known').wait_for()
    morning = page.locator('#known').inner_text()
    assert '8.9%' in morning and '前日 17 時' in morning and '樣本起點' not in morning, morning
    page.locator('[data-lens=later]').click()
    later = page.locator('#known').inner_text()
    assert '9.9%' in later and '10.2%' in later and '日末' in later, later
    assert '樣本' in page.locator('.mode').inner_text()


def audited_ruler(page):
    """A sample opponent must not change the label for the actual starting stock."""
    page.locator('[data-act="decide"]').click()
    ruler = page.locator('.rulers small').first
    ruler.wait_for()
    assert "8.9%" in ruler.inner_text() and '前日 17 時' in ruler.inner_text(), ruler.inner_text()


def reading_sections(page):
    """Toggle the actual data source, inspect recall and navigate with the keyboard."""
    page.locator('#stage[data-page="method"]').wait_for()
    navigation_layout(page)
    assert '缺年度' not in page.locator('#below').inner_text()
    page.locator('[data-lens="later"]').press("Enter")
    assert "9.9%" in page.locator("#known").inner_text()
    assert "重建" in page.locator("#known").inner_text()
    page.locator('[data-lens="now"]').press("Space")
    assert page.locator('[data-lens="now"]').get_attribute("aria-pressed") == "true"
    page.locator('[data-act="inspect-method"]').click()
    assert page.locator('#howAI table tbody tr').count() == 8
    page.locator('#below summary', has_text='早就').first.click()
    assert page.locator('#below details', has_text='早就').locator('tbody tr').count() == 10
    page.locator('[data-act=chapters]').click()
    page.locator('dialog [data-act="go-about"]').press("Enter")
    page.locator('#stage[data-page="about"]').wait_for()
    assert page.locator('#projects a').count() == 3
    assert 'Wenyu (Eric) Chiou' in page.locator('.bio').inner_text()
    assert '沒有任何水利單位參與或背書' in page.locator('#below').inner_text()
    page.locator('.abilities button').first.press("Enter")
    page.locator('nav a[aria-current=page][href="#rules"]').wait_for()


def story_views(records):
    start = any(row["period"]["from"] == "2020-09-01" for row in records)
    pair = ["before", "record"] if start else ["absent", "absent"]
    return ["island", "guide", *pair, "guideWeek", "river", "guideWeek", "four", "trial"]


def tour_steps(page, capture=None):
    """Each step must change something before going on. Only hashes may change."""
    page.locator('button.story-link').click()
    records = json.loads(page.locator("#replay").text_content())["policy"]["arms"]["gate"]["records"]
    names = story_views(records)
    for index, name in enumerate(names, 1):
        page.locator(f'#stage[data-tour="{index}"][data-page="{name}"]').wait_for()
        assert page.url.endswith(f'#tour-{index}')
        outside = page.locator('#nav button').evaluate_all("""btns=>btns.filter(b=>{
          const rect=b.getBoundingClientRect()
          return rect.left<2 || rect.right>innerWidth-2 || rect.width<44 || rect.height<44
        }).map(b=>b.outerHTML)""")
        assert outside == [], outside
        assert page.locator('#stepTask').inner_text().endswith('。')
        assert page.locator('#below summary', has_text="看數字").count() >= 1
        page.locator('#nav [data-act=deeper]').press('Enter')
        assert page.locator('dialog[open] .next button').count() == 2
        page.keyboard.press('Escape')
        if index == 1:
            page.locator('#view').press('ArrowLeft')
            page.locator('#nav [data-act=step-menu]').click()
            assert page.locator('dialog [data-act^="go-tour-"]').count() == 9
            page.keyboard.press('Escape')
        elif index == 2:
            page.locator('#monthPick').press('End')
            assert "12 月底" in page.locator('#monthRead').inner_text()
        elif name == "absent":
            assert "缺少九月初的判斷紀錄" in page.locator("#stage").inner_text()
            assert not page.locator("#stage [data-act=cue], #stage [data-rain]").count()
        elif index == 3:
            page.locator('[data-rain="4"]').click()
            assert "還不能看" in page.locator('#beforeText').inner_text()
            page.locator('[data-rain="2"]').click()
            assert "mm" in page.locator('#beforeText').inner_text()
        elif index == 4:
            page.locator('[data-act=cue]').nth(7).click()
            assert page.locator('#stage').get_attribute('data-record-state') == 'locked'
            assert '2020.09.01' in page.locator('.gate-side').inner_text()
        elif index in (5, 7):
            daily_note(page)
            page.locator('[data-act=open-guide-day]').last.click()
            assert page.locator('#guideDate').inner_text() == ('2020.09.07' if index == 5 else '2021.05.31')
            if index == 5 and names[2] == "absent":
                assert "缺少這天的決定" in page.locator("#dailyGuide").inner_text()
            elif 'AI 樣本' in page.locator('.tour-mode').inner_text() and index == 5:
                assert '？ 示意' in page.locator('#dailyGuide').inner_text()
        elif index == 6:
            rationing_day(page)
            page.locator('[data-act=river-go][data-date="2021-05-21"]').click()
            assert "2021" in page.locator('#spanDate').inner_text()
            page.locator('[data-act=river-go][data-date="2015-04-08"]').click()
        elif index == 8:
            page.locator('#calendar').press('End')
            assert '2021.07.05' in page.locator('#focusDay').inner_text()
        elif index == 9:
            page.locator('#trial').press('ArrowRight')
            assert page.locator('#trialValue').inner_text() == '121'
        if capture:
            page.evaluate('()=>window.scrollTo(0,0)')
            page.wait_for_timeout(180)
            capture('story-' + str(index))
        page.locator('#nav [data-act=turn-next]').press('Enter')
    page.locator('#stage[data-page=quiz]').wait_for()
    for _ in range(3):
        page.locator('[data-act=answer]').first.press('Enter')
    assert page.locator('#release').input_value() == '121'
    assert page.url.endswith('#choose')
    assert not page.locator('#stage').get_attribute('data-tour')


def tour_return(page, modal_first=False):
    """A previous result cannot override this trial, even after a skipped quiz."""
    page.locator('#stage[data-page=trial]').wait_for()
    for via_modal in (modal_first, not modal_first):
        page.locator('#trial').press('End' if via_modal else 'Home')
        expected = '400' if via_modal else '0'
        if via_modal:
            page.locator('#nav [data-act=deeper]').click()
            page.locator('dialog .next button').last.click()
        else:
            page.locator('#nav [data-act=turn-next]').press('Enter')
        page.locator('#stage[data-page=quiz]').wait_for()
        page.locator('[data-act=skip]').click()
        release = page.locator('#release')
        assert release.input_value() == expected, (via_modal, release.input_value(), expected)
        page.locator('[data-act=decide]').click()
        page.locator('#stage[data-page=result]').wait_for(timeout=9000)
        page.locator('#nav .brand').click()
        page.locator('.story-link').click()
        page.locator('[data-act=step-menu]').click()
        page.locator('dialog [data-act=go-tour-9]').click()
        page.locator('#stage[data-page=trial]').wait_for()


def inspect_modes(page, capture=None):
    """The local demo exercise uses the same status wording as the record reader."""
    page.locator('#stage[data-page=system]').wait_for()
    select = page.locator('#case')
    body = page.locator('#caseBody')
    assert '樣本' in page.locator('.eyebrow').inner_text()
    assert select.locator('option').count() == 14
    cases = {'new': '第一週還沒有資料', 'no-input': '缺少石門的每日進水量',
             'locked': '已鎖定，下星期二揭曉', 'late': '資料停在 2021.05.25',
             'corrected': '首次結算，七日平均 70', 'few': '週數還太少',
             'refused': '模型拒答', 'format': '格式錯誤', 'timeout': '連線逾時',
             'budget': '發問額度已用完', 'override': '程式代為決定',
             'broken': '水面停在 2021.05.24', 'storm': '這個決定沒有更新',
             'filter': '請換個條件'}
    for key, text in cases.items():
        select.select_option(key)
        actual = body.inner_text()
        assert text in actual, (key, actual)
        if key in ('format', 'timeout', 'refused'):
            assert '不列入比較' in actual and '先沿用前一期' in actual
        if key == 'late':
            assert '原決定已鎖定' in actual
        if key == 'corrected':
            flip = page.locator('[data-act=toggle-version]')
            flip.press('Enter')
            assert '最新重算，七日平均 75' in body.inner_text()
            flip.press('Space')
            assert text in body.inner_text()
        if capture:
            capture(key)
    page.locator('[data-act=another]').press('Enter')
    assert select.input_value() == 'new'


def damage_page(document, which):
    """Cut a saved field in a temporary sample document, never alter a receipt on disk."""
    match = re.search(r'id="replay">(.+?)</script>', document)
    data = json.loads(match[1])
    assert data['info']['sample'] is True
    if which == "terrain":
        return document.replace('id="terrain">', 'id="terrain">!', 1)
    if which == "missing-day":
        data['week']['inflows'].pop()
    elif which == "early-event":
        data['history']['strip']['events'][0]['date'] = "2014-12-31"
    elif which == "invented-stock":
        strip = data['history']['strip']
        day = (iso_date(2018, 5, 20) - iso_date.fromisoformat(strip["first"])).days
        strip["rows"][day][3:] = [5500, 19999]
    elif which == "wrong-week":
        data['history']['strip']['picks'][0]['date'] = "2015-03-24"
    elif which == "missing-coverage":
        del data['history']['strip']['coverage']
    elif which == "mixed":
        data['people']['sample'] = False
    elif which == "failed":
        arm = data['policy']['arms']['gate']
        row = arm['records'][0]
        row.update(status='model_failed', failure='refused', answer=None)
        row['rule_check']['decided_by'] = 'failed'
        arm['days'][0]['failed'] = True
    elif which == "no-rejections":
        del data["policy"]["arms"]["gate"]["records"][0]["rejected"]
    elif which == "past-stop":
        arm = data["policy"]["arms"]["gate"]
        arm["stopped"] = arm["days"][-1]["date"]
    elif which == "extra-day":
        arm = data["week"]["arms"]["gate"]
        arm["days"].append(dict(arm["days"][-1], date="2021-06-01"))
        arm["stopped"] = "2021-06-02"
    elif which == "bad-view":
        del data["reservoirs"]["items"]
    elif which == "budget-rule":
        for index, limit in enumerate((None, 0)):
            row = data["policy"]["arms"]["gate"]["records"][index]
            row["rule_check"].update(decided_by="code_no_calls_left", limit_per_day=limit)
    elif which == "cut":
        arm = data['policy']['arms']['gate']
        arm['stopped'] = arm['days'][-1]['date']
        arm['days'].pop()
    else:
        raise ValueError(which)
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    return document[:match.start(1)] + payload + document[match.end(1):]


def incomplete_strip(page):
    """An unreadable history must fail closed and stop all animation callbacks."""
    page.locator('[role=alert].fault').wait_for()
    assert not page.locator("#stage").count()
    page.emulate_media(reduced_motion="no-preference")
    page.emulate_media(reduced_motion="reduce")
    page.evaluate("()=>new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)))")


def offline_failure(page):
    page.locator('[role=alert].fault').wait_for()
    assert '再試一次' in page.locator('.fault').inner_text()
    assert not page.locator('#stage').count()
    with page.expect_navigation(wait_until='load'):
        page.locator('[data-act=retry]').click()
    page.locator('.fault').wait_for()


def record_failure(page):
    return presented


def trace_geometry(page):
    """Observe the actual SVG geometry before, during and after the arc reaches the jet."""
    sample = page.evaluate("""()=>new Promise(resolve=>{
      const zero=performance.now(), q=s=>document.querySelector(s)
      const path=q('#currentTrace'), svg=q('#cascade'), head=q('.mind[aria-pressed=true] .profile')
      const bounds=svg.getBoundingClientRect(), ring=svg.querySelector('ellipse')
      let from=Infinity, to=Infinity, x=0, count=0
      function tick(){
        if(!path?.isConnected||performance.now()-zero>1800)
          return resolve({from,to,x,count,paired:!!q('.mind-shore + .mind-shore')})
        const length=path.getTotalLength()
        if(length>18){
          const o=path.getPointAtLength(0), d=path.getPointAtLength(length)
          const neck=new DOMPoint(49,10).matrixTransform(head.getScreenCTM())
          from=Math.min(from,Math.hypot(o.x+bounds.x-neck.x,o.y+bounds.y-neck.y))
          to=Math.min(to,Math.hypot(d.x-ring.cx.baseVal.value,d.y-ring.cy.baseVal.value))
          x=ring.cx.baseVal.value / bounds.width
          count++
        }
        requestAnimationFrame(tick)
      }
      tick()
    })""")
    print("Water path endpoints in CSS pixels", sample)
    assert sample['count'] and sample['from'] < 2 and sample['to'] < 2, sample
    assert .5 < sample['x'] < 1 if sample['paired'] else 0 < sample['x'] < 1, sample
    return sample


def missing_mind(document):
    """A refused answer has no amount and must never paint an empty or full shore label."""
    match = re.search(r'id="replay">(.+?)</script>', document)
    data = json.loads(match[1])
    assert data['info']['sample'] is True
    row = data['people']['items']['mind_' + data['minds'][3]['id']]
    row.update(amount=None, answer=None)
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    return document[:match.start(1)] + payload + document[match.end(1):]


def no_phantom_shore(page):
    for index in (1, 0, 3):
        page.locator(".mind").nth(index).click()
    assert "沒有有效的回答" in page.locator("#mindVoice").inner_text()
    assert not page.locator("#currentTrace, .mind-shore, #marks .divider").count()
    assert not page.locator("#mindEffect").inner_text()
    page.locator(".mind").nth(2).click()
    assert page.locator(".mind-shore").count() == 1
    assert not page.locator("#marks .divider").count()
    assert not page.locator('#hearBoth').is_visible()
    page.locator('.mind').nth(0).click()
    page.locator('#hearBoth').click()
    assert page.locator('#twoVoices blockquote').count() == 2
    page.locator('.mind').nth(3).click()
    assert not page.locator('#hearBoth').is_visible()
    assert not page.locator('#twoVoices blockquote, .mind-shore').count()
    assert '沒有有效的回答' in page.locator('#mindVoice').inner_text()


def played_ties(page):
    """A tie between minds must not replace the visitor comparison on screen or aloud."""
    page.locator('[data-act=skip]').click()
    slider = page.locator('#release')
    slider.press('Home')
    for _ in range(3):
        slider.press('PageUp')
    assert slider.input_value() == '120'
    page.locator('[data-act=decide]').click()
    page.locator('[data-act=go-minds]').first.click()
    for index in (0, 2, 2):
        page.locator(".mind").nth(index).click()
        visible = page.locator("#mindEffect").inner_text()
        print('Compared to visitor', visible)
        for text in [visible, page.locator("#notice").text_content()]:
            assert "每天比你少放 20" in text, text
            if index == 2:
                assert "這兩種想法，這次放得一樣多" in text, text
                assert text.index("每天比你") < text.index("這兩種想法")
        left, right = page.locator(".mind-shore").all_inner_texts()
        assert "你" in left and "120" in left and "100" in right, (left, right)
    for index in (1, 3, 0, 2):
        page.locator(".mind").nth(index).click()
    page.locator('#hearBoth').click()
    assert '放得一樣多' in page.locator('#mindTitle').inner_text()
    assert page.locator('#twoVoices blockquote').count() == 2
