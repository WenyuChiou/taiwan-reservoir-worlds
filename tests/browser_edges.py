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
    assert page.locator('.human-weeks [data-act=visit-week]').count() == 2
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
    """Follow a failed sample receipt and see the same exclusion in the timeline."""
    page.locator('[data-act=choose-record]').first.click()
    page.locator('[data-filter=failed]').click()
    page.locator('[data-act=inspect-record]').first.click()
    page.locator('[data-act=cue]').nth(2).click()
    assert '模型拒答' in page.locator('#logFrame').inner_text()
    page.locator('nav [href="#rules"]').click()
    page.locator('#calendar').press('Home')
    gate = page.locator('[data-arm=gate]')
    assert '模型失敗' in gate.inner_text(), gate.inner_text()
    detail = page.locator('details', has_text='哪些決定缺了').last
    detail.locator('summary').click()
    assert '模型拒答' in detail.inner_text()


def cut_arm(page):
    page.locator('#calendar').press('End')
    gate = page.locator('[data-arm=gate]')
    assert 'AI 跑到這裡' in gate.inner_text()
    assert 'paused' in gate.get_attribute('class')
    page.locator('#calendar').press('ArrowLeft')
    assert 'AI 跑到這裡' not in gate.inner_text()


def budget_rules(page):
    page.locator('#stage[data-page=four]').wait_for()
    detail = page.locator('details', has_text='哪些決定缺了').last
    detail.locator('summary').click()
    note = detail.inner_text()
    assert '程式採用計畫量' in note and '程式採用規線上限' in note, note


def inspect_answer(page):
    """Measure the result as seen by a visitor and read the labels sent to the PNG."""
    page.locator('#stage[data-page=result]').wait_for()
    lines = page.locator('.bars li>span').evaluate_all("""labels=>labels.filter(el=>{
      return el.getBoundingClientRect().height>parseFloat(getComputedStyle(el).lineHeight)+1
    }).map(el=>el.textContent)""")
    gap = page.evaluate("""()=>{
      const bottom=selector=>document.querySelector(selector).getBoundingClientRect().bottom
      return document.querySelector('.bars').getBoundingClientRect().top-bottom('.result-view .rulers')
    }""")
    inset = page.evaluate("""()=>{
      const rect=s=>document.querySelector(s).getBoundingClientRect()
      return [rect('.twin-names').top-rect('.recap').bottom,
              rect('.rulers').top-rect('.twin-names').bottom]
    }""")
    assert min(inset) >= 4, inset
    bar = page.locator('nav[aria-label=主要頁面]')
    partial = bar.evaluate("""nav=>{
      const box=nav.getBoundingClientRect()
      return [...nav.children].filter(el=>{
        const {left,right}=el.getBoundingClientRect()
        return left<box.right-1&&right>box.left+1&&(left<box.left-1||right>box.right+1)
      }).map(el=>el.textContent)
    }""")
    page.evaluate("""()=>{
      const brush=CanvasRenderingContext2D.prototype, normal=brush.fillText
      window.cardLabels=[]
      window.restoreCardBrush=()=>{brush.fillText=normal}
      brush.fillText=function(text,...args){
        if(this.canvas.width===1200 && this.canvas.height===630)window.cardLabels.push(text)
        return normal.call(this,text,...args)
      }
    }""")
    try:
        page.locator('button[data-act=card]').first.click()
        labels = page.evaluate('()=>window.cardLabels')
    finally:
        page.evaluate('()=>window.restoreCardBrush()')
    page.locator('dialog[open] [data-act=close]').click()
    print('Answer geometry', lines, gap, partial, labels)
    assert not lines and gap >= 6 and not partial, (lines, gap, partial)
    assert '真的紀錄 · 推估' in labels and '樣本' in labels
    assert any('當週進水' in t and '模擬' in t for t in labels)
    return labels


def one_change(page, capture=None):
    """A counterfactual changes just one answer. It never changes the result or its PNG."""
    page.locator('#stage[data-page=result]').wait_for()
    doc = json.loads(page.locator('#replay').text_content())
    answers = "101"
    before = page.locator(".bars").inner_text()
    original_card = inspect_answer(page)
    assert page.locator('[data-act=rethink]').count() == 3
    for i, pick in enumerate(answers):
        btn = page.locator('[data-act=rethink]').nth(i)
        assert doc['game']['questions'][i]['answers_zh'][int(pick)] in btn.get_attribute('aria-label')
        btn.press('Enter')
        assert page.locator('[data-act=flip]').nth(i).get_attribute('aria-pressed') == 'true'
        page.locator('[data-act=keep]').press('Enter')
        focused = page.evaluate("""()=>{
          const btn=document.activeElement, {top,bottom}=btn.getBoundingClientRect()
          return [btn.dataset.act, Math.round(top), Math.round(innerHeight-bottom)]
        }""")
        assert focused[0] == 'film' and min(focused[1:]) >= 0, focused
    page.locator('[data-act=counter]').click()
    page.locator('#stage[data-page=counter]').wait_for()
    items = doc['people']['items']
    parallel_answers(page, doc, answers)
    for step, index in enumerate([0, 2, 1, 0]):
        pick = page.locator('[data-act=flip]').nth(index)
        pick.press("Enter")
        assert pick.get_attribute("aria-pressed") == "true"
        altered = list(answers)
        altered[index] = str(1 - int(altered[index]))
        other = "".join(altered)
        row = items["you" + other]
        if row["amount"] is None:
            assert '沒有' in page.locator('#changeTitle').inner_text()
            assert page.locator('#secondGuess').count() == 0
            continue
        for old, name in [(False, '#secondGuess'), (True, '#firstGuess')]:
            n = items["you" + (answers if old else other)]["amount"]
            result = page.locator(name).inner_text()
            assert f"{n:.1f}".removesuffix(".0") in result, result
            assert '樣本' in result
        assert row['answer']['because_zh'] in page.locator('#whyOther').inner_text()
        assert page.locator('.trial-labels em').count() == 2
        assert page.url.endswith('#choose')
        spaces = page.evaluate("""()=>{
          const rect=q=>document.querySelector(q).getBoundingClientRect()
          return [rect('#firstGuess').top-rect('#whyOther').bottom,
                  rect('#trade').top-rect('.trial-water').bottom,
                  rect('.trial-water').top-rect('#firstGuess').bottom]
        }""")
        assert min(spaces) > 3, spaces
        if capture:
            page.wait_for_timeout(580)
            capture(f'if-{step}-{index}')
        page.locator('[data-act=reasons]').press("Enter")
        quotes = page.locator('dialog[open] .guess-pair blockquote')
        assert quotes.all_text_contents() == ['「'+items['you'+key]['answer']['because_zh']+'」'
                                               for key in (answers, other)]
        if capture and step == 0:
            capture("if-reasons")
        page.keyboard.press('Escape')
        page.locator("dialog").wait_for(state="hidden")
    page.locator('[data-act=keep]').press('Enter')
    assert page.locator('.bars').inner_text() == before
    final_card = inspect_answer(page)
    assert original_card == final_card
    return final_card


def counter_fixture(document):
    """Check a tie, a zero and a failed answer in a disposable offline demo only."""
    match = re.search(r'id="replay">(.+?)</script>', document)
    data = json.loads(match[1])
    assert data["info"]["sample"] is True
    items = data["people"]["items"]
    items["you000"]["amount"] = 0
    items["you000"]["answer"]["guess_per_day"] = 0
    items["you001"]["amount"] = items["you101"]["amount"]
    items["you100"].update(amount=None, answer=None)
    payload = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
    return document[:match.start(1)] + payload + document[match.end(1):]


def check_locked_paths(page, prefix):
    lights = page.locator('.vault i').evaluate_all("xs=>xs.map(x=>x.classList.contains('lit'))")
    assert len(lights) == 8
    if not prefix:
        assert '8 種組合' in page.locator('.vault').inner_text()
    assert lights == [f"{i:03b}".startswith(prefix) for i in range(8)]
    assert not page.locator("#variant, .bars, [data-act=parallel], [data-act=explore]").count()


def parallel_answers(page, doc, answers):
    """All sealed answers, including missing and zero, are selectable after the reveal."""
    before = page.locator('#duel').inner_text()
    opener = page.locator('[data-act=parallel]')
    opener.press('Enter')
    panel = page.locator('dialog[open]')
    drops = panel.locator('[data-path]')
    assert drops.count() == 8
    assert panel.evaluate("x=>x.scrollWidth<=x.clientWidth+1")
    assert panel.locator('.original').get_attribute('data-path') == answers
    assert panel.locator('.original').get_attribute('aria-pressed') == 'true'
    week = doc['week']
    for i in range(8):
        bits = f"{i:03b}"
        row = doc['people']['items']['you'+bits]
        n = row['amount']
        drop = drops.nth(i)
        drop.press('Enter')
        assert drop.get_attribute('data-path') == bits
        assert drop.get_attribute('aria-pressed') == 'true'
        assert panel.locator('[data-path][aria-pressed=true]').count() == 1
        labels = drop.get_attribute('aria-label')
        for digit, q in zip(bits, doc['game']['questions'], strict=True):
            assert q['answers_zh'][int(digit)] in labels
        text = panel.locator('#variant').inner_text()
        height = float(drop.locator('rect').get_attribute('height'))
        assert abs(height/76-(n or 0)/400) < 1e-6
        if n is None:
            assert '沒有有效的猜測' in text and '缺答' in drop.inner_text()
            assert not panel.locator('#variant b, #variant strong').count()
        else:
            assert '缺答' not in drop.inner_text()
            guess, stock = [float(v) for v in re.findall(r'[\d.]+', text)]
            assert abs(guess-n) <= .050001
            assert abs(stock-100*max(0, week['start']-7*n)/week['capacity']) <= .050001
            assert ('樣本' in text) == doc['info']['sample']
    for index, expected in enumerate(['011', '001', '000']):
        panel.locator('[data-act=branch]').nth(index).press('Enter')
        assert panel.locator('[data-path][aria-pressed=true]').get_attribute('data-path') == expected
    assert page.url.endswith('#choose')
    page.keyboard.press('Escape')
    panel.wait_for(state='hidden')
    assert opener.evaluate('el=>el===document.activeElement')
    assert page.locator('#duel').inner_text() == before


def mind_storage_gap(page, week, a, b):
    """Cap demand by available water before converting the difference into days."""
    days = abs(max(0, week['start']-7*a)-max(0, week['start']-7*b))/week['demand']
    text = page.locator('#mindEffect').inner_text()
    if not days:
        assert '剩水一樣多' in text, text
    else:
        assert '推估' in text and '天' in text, text
        if days < .1:
            assert '不到 0.1' in text, text
        else:
            number = float(re.search(r'[\d.]+', text)[0])
            assert abs(number-days) <= .050001, (number, days)


def week_ending(page, week, amount, rain_pick):
    page.locator('#filmDone').wait_for(timeout=32000)
    actual = week['start']
    for incoming, correction in zip(week['inflows'], week['adjustments'], strict=True):
        actual = min(week['capacity'], max(0, actual+incoming+correction-amount))
    dry = max(0, week['start']-7*amount)
    title = page.locator('#filmTitle').inner_text()
    assert '沒進水' in title and '當週進水' in title, title
    shown = re.findall(r'([\d.]+)%', title)
    for value, volume in zip(shown, [dry, actual], strict=True):
        assert abs(float(value)-100*volume/week['capacity']) <= .050001
    if page.locator("#loupe").is_visible():
        assert "第七天" in page.locator("#loupe small").inner_text()
    heading = page.locator('#filmDate').inner_text()
    if rain_pick is None:
        assert '你猜' not in heading
    else:
        assert ['你猜雨快來了', '你猜雨還要等'][rain_pick] in heading, heading


def demand_mark(page, week):
    """The cap is distinct from the amount that would cover a full day."""
    mark = page.locator('.release-control .demand-line')
    assert mark.count() == 1 and mark.is_visible(), "Missing full-demand scale mark"
    assert "10 成" in mark.inner_text() and "上限 400" in page.locator('.release-control .ends').inner_text()
    shown = float(re.findall(r'[\d.]+', mark.inner_text())[-1])
    assert abs(shown-week["demand"]) <= .050001, shown
    pos = mark.evaluate("""el=>{
      const [zero, ,cap]=el.parentElement.children
      const bar=el.parentElement.parentElement.querySelector('input').getBoundingClientRect()
      const label=el.getBoundingClientRect()
      return [(label.left+label.width/2-bar.left)/bar.width,
              label.left-zero.getBoundingClientRect().right,cap.getBoundingClientRect().left-label.right]
    }""")
    assert abs(pos[0]-week['demand']/400) < .02 and min(pos[1:]) >= 0, pos


def supply_edges(page, week):
    """A near-empty valley still holds water. Full supply has its own threshold."""
    slider = page.locator("#release")
    original = slider.input_value()
    effects = page.locator("#consequences")
    try:
        for n, expected in [(1, "不到 0.1"), (232, "近 10"), (233, "10")]:
            slider.fill(str(n))
            assert effects.locator("strong").first.inner_text() == expected+" 成"
        for n in [257, 258]:
            slider.fill(str(n))
            left = max(0, week["start"]-7*n)
            label = effects.locator("small").inner_text()
            seen = float(re.search(r'([\d.]+)%', label)[1])
            assert (seen == 0) == (left == 0), (n, label, left)
            assert abs(seen-100*left/week["capacity"]) <= .005001
    finally:
        slider.fill(original)


def try_release(page, week, original, capture=None):
    """Recompute from the daily observations, keeping the saved guess out of the comparison."""
    action = page.locator('[data-act=try-release]')
    assert action.count() == 1, "Missing post-replay slider"
    action.press("Enter")
    page.locator('#stage[data-page=weektry]').wait_for()
    slider = page.locator('#tryRelease')
    demand_mark(page, week)
    assert slider.input_value() == "400" and slider.evaluate("s=>s===document.activeElement")
    assert not page.locator("#stage .bars, #levelA, #levelB, [data-act=card]").count()

    def compare(amount):
        assert int(slider.input_value()) == amount
        assert str(amount) == page.locator("#tryAmount").inner_text()
        assert str(amount) in slider.get_attribute("aria-valuetext")
        for box, dry in (("#withoutWater", True), ("#withWater", False)):
            available = week["start"]
            series = []
            for inflow, change in zip(week["inflows"], week["adjustments"], strict=True):
                if not dry:
                    available += inflow + change
                available = max(0, min(week["capacity"], available-amount))
                series.append(available)
            result = page.locator(box).inner_text()
            end = float(re.search(r'([\d.]+)%', result)[1])
            assert (end == 0) == (series[-1] == 0), (amount, result)
            assert abs(end-100*series[-1]/week["capacity"]) <= .050001, (amount, result, series)
            if 0 in series:
                assert f"第 {series.index(0)+1} 天見底" in result, result
            else:
                assert "見底" not in result, result
                low = float(re.search(r'最低 ([\d.]+)%', result)[1])
                assert abs(low-100*min(series)/week["capacity"]) <= .050001, result

    compare(400)
    if capture:
        capture("try-400")
    slider.press("Home")
    compare(0)
    for rate in (257, 258):
        slider.fill(str(rate))
        compare(rate)
    page.locator('[data-act=try-original]').click()
    compare(original)
    if capture:
        capture("try-original")
    slider.press("End")
    compare(400)
    page.locator('[data-act=back-result]').press("Enter")
    page.locator('#stage[data-page=result]').wait_for()
    print("Post-replay trial checked at 400, 0, 257, 258 and original", original)


def clear_pour_labels(page):
    """The animated water must paint below both valley captions on narrow screens."""
    layers = page.evaluate("""()=>['#cascade','#reservoirPair'].map(s=>{
      const css=getComputedStyle(document.querySelector(s))
      return css.position==='static'?0:Number(css.zIndex)||0
    })""")
    assert layers[1] > layers[0], ("Pour can cover the storage figures", layers)


def stable_action(page):
    """A button cannot move away when the pointer touches its lower edge."""
    button = page.locator('[data-act=counter]')
    page.mouse.move(1, 1)
    button.scroll_into_view_if_needed()
    box = button.bounding_box()
    x, y = box["x"] + box["width"]/2, box["y"] + box["height"] - 1
    page.mouse.move(x, y)
    stable = button.evaluate("""(el,[x,y])=>new Promise(done=>{
      let frames=0
      function underPointer(){
        if(!el.contains(document.elementFromPoint(x,y)))return done(false)
        if(++frames===8)return done(true)
        requestAnimationFrame(underPointer)
      }
      requestAnimationFrame(underPointer)
    })""", [x, y])
    assert stable, "Hover moved the control away from the pointer"


def counter_edges(page):
    for i, k in enumerate((1, 0, 1)):
        check_locked_paths(page, '101'[:i])
        page.locator('[data-act=answer]').nth(k).click()
    page.locator('[data-act=decide]').click()
    stable_action(page)
    page.locator('[data-act=counter]').click()
    assert '一樣多' in page.locator('#changeTitle').inner_text()
    doc = json.loads(page.locator('#replay').text_content())
    parallel_answers(page, doc, '101')
    controls = page.locator('[data-act=flip]')
    controls.nth(2).hover()
    colors = controls.evaluate_all("els=>els.map(e=>getComputedStyle(e).backgroundColor)")
    assert colors[0] != colors[2], ("Hover looks selected", colors)
    page.locator('[data-act=reasons]').click()
    pair = page.locator('.guess-pair section b').all_text_contents()
    assert len(pair) == 2 and pair[0] == pair[1]
    page.locator('dialog[open] [data-act=close]').click()
    page.locator('[data-act=flip]').nth(2).click()
    assert '沒有有效的猜測' in page.locator('#changeTitle').inner_text()
    assert page.locator('#secondGuess').count() == 0
    assert not page.locator('[data-act=reasons]').is_visible()
    assert page.locator('#noPair').is_visible()
    page.locator('[data-act=flip]').nth(1).click()
    assert page.locator('[data-act=reasons]').is_visible()
    page.locator('#secondGuess').wait_for()
    page.locator('[data-act=keep]').click()
    page.locator('[data-act=again]').click()
    page.locator('[data-act=skip]').click()
    page.locator('[data-act=decide]').click()
    page.locator('#stage[data-page=result]').wait_for()
    assert not page.locator('[data-act=counter], [data-act=parallel]').count()
    amount = int(page.locator(".bars li b").first.inner_text())
    page.locator('[data-act=film]').click()
    week_ending(page, doc['week'], amount, None)


def head_sequence(page, capture=None):
    """Check the moving connector, response time, interruption and natural end."""
    page.locator("#stage[data-page=minds]").wait_for()
    entries = json.loads(page.locator('#replay').text_content())
    buttons = page.locator('[data-act=mind]')
    assert buttons.count() == 4
    assert all('AI 演的' in label for label in buttons.all_inner_texts())
    results = []
    for index, item in enumerate(entries["minds"]):
        button = buttons.nth(index)
        page.evaluate("""()=>window.tapped=0""")
        button.evaluate("""el=>el.addEventListener('click',()=>window.tapped=performance.now(),
                          {once:true,capture:true})""")
        button.click()
        assert page.locator('#mindTitle').inner_text() == item['name_zh']
        row = entries["people"]["items"]["mind_" + item['id']]
        if row["answer"]:
            assert row["answer"]["thought_zh"] in page.locator('#mindVoice').inner_text()
        assert page.locator('[aria-pressed=true].mind').count() == 1
        if index == 1:
            page.wait_for_timeout(85)  # interrupt this one by picking the next
            continue
        if (row['amount'] and not page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches")):
            path = page.locator('#currentTrace')
            path.wait_for(state='attached', timeout=1600)
            connected = path.evaluate("""el=>new Promise(resolve=>{
              function poll(){
                if(!el.isConnected || performance.now()-window.tapped>1500)return resolve(false)
                if(el.getAttribute('d')&&el.getTotalLength()>18)return resolve(true)
                requestAnimationFrame(poll)
              }
              poll()
            })""")
            assert connected
            assert not page.locator('.all-seen:visible').count()
            delay = page.evaluate('()=>performance.now()-window.tapped')
            assert delay < 1000, delay
            results.append(round(delay))
            if capture:
                page.wait_for_timeout(315)
                capture('pour-'+str(index))
        page.locator('#currentTrace').wait_for(state='detached', timeout=2500)
        assert not page.locator('.profile').evaluate_all("els=>els.some(el=>el.style.transform)")
    page.locator('#together').wait_for()
    assert page.locator('.mind.visited .mind-result:visible').count() == 4
    page.wait_for_timeout(740)
    for selector in ('.mind .profile', '.mind .mind-n', '.mind .mind-result'):
        heights = page.locator(selector).evaluate_all("els=>els.map(e=>e.getBoundingClientRect().top)")
        assert max(heights)-min(heights)<2, (selector, heights)
    if capture:
        capture('all-four')
    return results


def reveal_sequence(page, capture=None):
    """Time visible beats, including the CSS landing. The visitor has answered three questions."""
    page.evaluate("""()=>{
      const marks=window.observedBeats=[]
      window.sealText={}
      const note=(name)=>marks.push([name,Math.round(performance.now())])
      const stage=document.querySelector('#stage')
      const watch=new MutationObserver(()=>{
        const next=stage.dataset.beat||stage.dataset.page
        if(next!==marks.at(-1)?.[0])note(next)
        if(next==='sealed')window.sealText.source=stage.querySelector('.branch-caption small').textContent
        if(next==='guess'||next==='operators'){
          window.sealText[next]=document.querySelector('#revealTitle').innerText
        }
        if(next==='operatorsGuess'){
          const rect = q=>document.querySelector(q).getBoundingClientRect()
          const colour = q=>getComputedStyle(document.querySelector(q)).color
          window.legend={
            operator:colour('#peopleLine .human'), guess:colour('#moreLine .ai'),
            range:document.querySelector('#stage .question .eyebrow').innerText,
            statistic:document.querySelector('#peopleLine .human').innerText,
            before:rect('#peopleLine').top-rect('#previewLines .rulers').bottom,
            next:rect('[data-act=finish]').top-rect('#peopleLine').bottom
          }
        }
        if(next==='result')watch.disconnect()
      })
      watch.observe(stage,{attributes:true,attributeFilter:['data-beat','data-page']})
      stage.addEventListener('animationstart',function falling(e){
        if(e.target.id==='aiLanding'&&e.animationName==='fall'){
          window.sealText.falling=document.querySelector('#revealTitle').innerText
          stage.removeEventListener('animationstart',falling)
        }
      })
      stage.addEventListener('animationend',function landed(e){
        if(e.target.id==='aiLanding'&&e.animationName==='fall'){
          window.sealText.landed=document.querySelector('#revealTitle').innerText
          note('landed')
          stage.removeEventListener('animationend',landed)
        }
      })
    }""")
    page.locator('[data-act=decide]').click()
    if capture:
        for name, interval in [('visitor', 70), ('sealed', 440), ('guess', 45),
                               ('operators', 115), ('operatorsGuess', 110)]:
            page.locator(f'#stage[data-beat="{name}"]').wait_for(timeout=5800)
            page.wait_for_timeout(interval)
            capture(name)
            if name == 'guess':
                page.wait_for_timeout(790)
                capture('landed')
    page.locator('#stage[data-page=result]').wait_for(timeout=16000)
    sequence = page.evaluate('window.observedBeats')
    print('Observed reveal events', sequence)
    assert [key for key, ms in sequence] == [
        'visitor', 'sealed', 'guess', 'landed', 'operators', 'operatorsGuess', 'result'
    ], sequence
    events = dict(sequence)
    labels = page.evaluate('window.sealText')
    print('Sealed until landing', labels)
    assert 'AI 猜你' in labels['source'] and not re.search(r'\d{4}-', labels['source']), labels
    for beat in ('guess', 'falling'):
        assert labels[beat] == 'AI 猜你會放多少？', labels
    assert labels['landed'] == labels['operators'] == page.locator('#stage h1').inner_text(), labels
    assert 'AI 猜水庫人員' in page.locator('.bars').inner_text()
    layout = page.evaluate("window.legend")
    print('Operator comparison', layout)
    assert '5/25–31' in layout['range'], layout
    assert all(t in layout['statistic'] for t in ("170.5", "水庫人員七日平均", "推估")), layout
    assert layout['operator'] == 'rgb(128, 216, 255)', layout
    assert layout['guess'] == 'rgb(226, 196, 255)', layout
    assert min(layout['before'],layout['next']) >= 0, layout
    assert events['operators'] - events['landed'] >= 1500, events
    assert page.locator('.bars b').count() == 4
    return events


def quiz_contrast(page):
    """Check the first hovered frame too. A slow background with instant ink hid option B."""
    choices = page.locator('[data-act=answer]')
    choices.last.hover()
    page.evaluate("""()=>document.querySelector('.answers button:last-child')
      .getAnimations().forEach(a=>{a.pause();a.currentTime=0})""")
    readings = choices.evaluate_all("""buttons=>buttons.map(btn=>{
      const css=getComputedStyle(btn)
      const channels=s=>s.match(/[.\\d]+/g).map(Number)
      const [r,g,b,a=1]=channels(css.backgroundColor)
      const fill=channels(css.color).slice(0,3)
      const lum=rgb=>rgb.reduce((sum,v,i)=>{
        const x=v/255
        return sum+[.2126,.7152,.0722][i]*(x<=.04045?x/12.92:((x+.055)/1.055)**2.4)
      },0)
      const dark=lum(fill)<.4
      const paper=lum([r,g,b].map(v=>v*a+(dark?0:255)*(1-a)))
      return (Math.max(paper,lum(fill))+.05)/(Math.min(paper,lum(fill))+.05)
    })""")
    backgrounds = choices.evaluate_all("xs=>xs.map(x=>getComputedStyle(x).backgroundColor)")
    assert len(set(backgrounds)) == 1, "Hover looks like a preselected answer"
    print('Minimum label contrast on black/white terrain', readings)
    assert len(readings) == 2 and min(readings) >= 4.5, readings
    return readings

def continue_by_keyboard(page):
    """The return action must make the next keyboard step visible even on short screens."""
    page.locator('[data-act=counter]').press('Enter')
    page.locator('[data-act=keep]').press('Enter')
    focus = page.evaluate("""()=>{
      const b=document.activeElement
      const box=b.getBoundingClientRect()
      return [b.dataset.act,box.top,box.bottom,innerHeight]
    }""")
    assert focus[0] == 'film' and 0 <= focus[1] < focus[2] <= focus[3], focus
    page.keyboard.press('Enter')
    page.locator('#stage[data-page=weekfilm]').wait_for()
    page.locator('[data-act=back-result]').click()
    page.locator('#stage[data-page=result]').wait_for()
    return focus


def compare_voices(page):
    """After the fourth head, show the last two distinct choices, not curated opposites."""
    doc = json.loads(page.locator('#replay').text_content())
    source = [doc['people']['items']['mind_'+m['id']] for m in doc['minds']]
    heads = page.locator('.mind')
    toggle = page.locator('#hearBoth')
    toggle.press('Enter')
    for i, j in ((2, 3), (3, 0), (0, 2), (2, 1)):
        if j != 3:
            heads.nth(j).press('Enter')
        assert toggle.get_attribute('aria-pressed') == 'true'
        spoken = page.locator('#twoVoices blockquote')
        assert spoken.count() == 2 and spoken.first.is_visible()
        names = page.locator('.mind-shore').all_inner_texts()
        for side, k in enumerate((i, j)):
            assert source[k]['answer']['thought_zh'] in spoken.nth(side).inner_text()
            assert doc['minds'][k]['name_zh'] in names[side]
        mind_storage_gap(page, doc['week'], source[i]['amount'], source[j]['amount'])
        delta = abs(source[i]['amount'] - source[j]['amount'])
        heading = page.locator('#mindTitle').inner_text()
        if delta == 0:
            assert '放得一樣多' in heading
        else:
            assert abs(float(re.search(r'[0-9.]+', heading)[0])-delta) <= .050001, heading
        assert '七天沒進水' in page.locator('.question .eyebrow').inner_text()
        assert 'AI 演的' in page.locator('.question').inner_text()
        assert '試算' in page.locator('#reservoirPair small').inner_text()
        gap = page.evaluate("""()=>{
          const box=s=>document.querySelector(s).getBoundingClientRect()
          return [box('.mind-shores').top-box('#twoVoices').bottom,
                  box('.mind-controls').top-box('#hearBoth').bottom,
                  innerWidth-document.documentElement.scrollWidth]
        }""")
        assert min(gap) >= -1, gap
    toggle.press('Enter')
    assert not page.locator('#twoVoices').is_visible()
    assert toggle.get_attribute('aria-pressed') == 'false'
    assert '你' in page.locator('.mind-shore').first.inner_text()


def check_shores(page, player=None):
    """Independently compute each bank after seven days with no new water."""
    doc = json.loads(page.locator('#replay').text_content())
    start, capacity = doc['week']['start'], doc['week']['capacity']
    presented = []
    prior = last = None
    for index in (2, 3, 0, 1, 1):
        page.locator('[data-act=mind]').nth(index).click()
        entry = doc['minds'][index]
        n = doc['people']['items']['mind_' + entry['id']]['amount']
        names = page.locator('.mind-shore').all_inner_texts()
        if n is None:
            assert not names
            prior = last = None
            continue
        choice = [entry['name_zh'], n]
        if choice != last:
            prior, last = last, choice
        presented.append(choice)
        if prior:
            assert page.locator('#hearBoth').is_visible()
        anchor = ['你', player] if player is not None else prior
        sides = ([anchor] if anchor else []) + [choice]
        assert len(names) == len(sides), (names, sides)
        for label, (name, amount) in zip(names, sides, strict=True):
            level = 100 * max(0, start-7*amount) / capacity
            number = re.search(r'庫裡剩\s*([\d.]+)%', label)
            displayed = re.search(r'放\s*([\d,.]+)', label)
            assert name in label and displayed and abs(float(displayed[1].replace(',', ''))-amount) <= .050001, label
            assert number and abs(float(number[1])-level) <= .050001, label
            if doc["info"]["sample"] and name != "你":
                assert '樣本' in label
        note = page.locator('#reservoirPair small').inner_text()
        assert all(t in note for t in ('試算', '七天沒進水', 'AI 演的')), note
        page.locator('#currentTrace').wait_for(state='detached', timeout=2400)
        gap = page.evaluate("""()=>{
          const box=s=>document.querySelector(s).getBoundingClientRect()
          const above=box('#mindEffect').bottom
          const below=box('.mind-controls').top
          return [box('.mind-shores').top-above,below-box('#reservoirPair small').bottom]
        }""")
        assert min(gap) >= 0, gap
    print('Seven-day shores', player, presented)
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
    clear_pour_labels(page)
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
    mind_storage_gap(page, json.loads(page.locator('#replay').text_content())['week'], 100, 100)
