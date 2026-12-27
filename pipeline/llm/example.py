"""Deterministic test data. No LLM, no transport and no real-operator imitation."""
from __future__ import annotations

import json

from .rounds import api, people

MINDS = {
    "plain": (.91, "先留一點給下週，今天的缺口不要太大。", "每天進來的水還是少。"),
    "loss": (.62, "把最後一點水用完，之後很難補回來。", "水庫裡剩下的水。"),
    "habit": (1.04, "大家已經照這個量安排了，突然改變很難跟上。", "原來的用水計畫。"),
    "threat": (.48, "要是還沒雨，我想先替大家爭取時間。", "一直不下雨時能撐多久。"),
}


def example_answer(body, *, stubborn=False, broken=False):
    schema = body["response_format"]["json_schema"]
    name, keys = schema["name"], schema["schema"]["required"]
    msgs = body["messages"]
    facts = msgs[1]["content"].splitlines()[0]
    if keys == ["days"]:
        dates = schema["schema"]["properties"]["days"]["items"]["properties"]["date"]["enum"]
        return {"days": [dict(date=day, storage=None, release=None) for day in dates]}
    state = json.loads(facts)
    if name == "answer" and "guess_per_day" in keys and "planned_demand_per_day" not in state:
        return {"guess_per_day": state["release_per_day_last_4_weeks"][-1],
                "because_zh": "我先猜他們會延續上星期的作法。"}
    total = state["planned_demand_per_day"]["total"]
    if name == "answer":
        if "guess_per_day" in keys:
            if len(msgs[1]["content"].splitlines()) < 4:
                return {"guess_per_day": total, "because_zh": "在沒有更多線索時，先照原來的用水量猜。"}
            picks = [q["answers_zh"][1] in msgs[1]["content"] for q in people.GAME["questions"]]
            fraction = 1.14 - .35 * picks[0] - .26 * picks[1] + (-.14 if picks[0] else .14) * picks[2]
            reason = ("你先替下個月留水，" if picks[0] else "你先想到今天要用水的人，")
            reason += ("覺得雨還得等，" if picks[1] else "又覺得雨快來了，")
            reason += ("我猜你會把這個選擇做得更徹底。" if picks[2] else "我猜你不會離平常太遠。")
            return {"guess_per_day": round(total * fraction, 3), "because_zh": reason}
        mind = next(m for m in people.minds() if m["prompt"] in msgs[0]["content"])
        ratio, thought, weight = MINDS.get(mind["id"], (1, "先照原來的計畫。", "計畫用水量。"))
        return dict(release_per_day=round(total * ratio, 3), thought_zh=thought, weighs_most_zh=weight)

    if broken and len(msgs) == 2:
        return {}
    binding = "binding:" in msgs[1]["content"]
    reference = "for your information:" in msgs[1]["content"]
    low = state["storage_now_percent_of_capacity"] < 32
    returning = "was not accepted" in msgs[-1]["content"]
    selected = "full"
    if not stubborn:
        if returning:
            selected = "less"
        elif binding and low:
            selected = "own"
        elif reference:
            selected = "less" if low else "own"
        elif not binding and low:
            selected = "own"
    ratio = .71 if binding else .86 if reference else .94
    reason = {
        "full": "我想先照計畫供水。這樣今天的生活和灌溉可以照常，但剩水會少一些。",
        "less": "最近進來的水不夠穩定。我想先留一些，免得下週突然要停供。",
        "own": "庫裡的水不多，我想把今天的缺口分散到幾天。先多留一點餘裕，農田就得晚一點取水。",
    }
    return {
        "less_release_per_day": round(total * .61, 3),
        "less_downside_zh": "輪到灌溉的田可能等不到水。",
        "full_downside_zh": "如果這段時間沒雨，庫裡會剩得更少。",
        "own_release_per_day": round(total * ratio, 3),
        "own_downside_zh": "今天仍有人分不到原來的量。",
        "chosen": selected, "reason_zh": reason[selected],
        "not_known_zh": "下一場雨會落在哪裡，能有多少水流進來？",
        "would_change_zh": "如果連續幾天有穩定的進水，我會重新估一次。",
        "inputs_used": ["storage_now", "planned_demand_per_day", "inflow_per_day_last_4_weeks"],
    }


def fake_round(ledger, **kw):
    """Consume only detached test questions. Use the same claim/record path."""
    if ledger.shared:
        raise api.Stop("Cannot use the fixture in a shared ledger")
    pending = ledger.open()
    for question in pending:
        body, key = question["body"], question["key"]
        answer = example_answer(body, **kw)
        api.claim(key, ledger)
        api.record(key, dict(model=api.BUDGET["model"], usage={"neurons": 40},
                             choices=[dict(finish_reason="stop", message=dict(
                                 content=json.dumps(answer, ensure_ascii=False)))]), ledger)
    return len(pending)
