"""The 13 opening questions cover eight visitor choices, one fixed week and four minds.
Other eligible operator weeks are handled by pipeline.llm.rounds after this batch passes.
All questions are prepared ahead of time. See prompts/people_v1.md."""
import itertools, json, pathlib, re
from ask_ai import BUDGET, CallFailed, Waiting, ask
from prompt import ROOT, demand, mask_locale
N, S = {"type": "number"}, {"type": "string"}
MIND = {"release_per_day": N, "thought_zh": S, "weighs_most_zh": S}
GUESS = {"guess_per_day": N, "because_zh": S}
GAME = json.loads((ROOT / "config/guess_you.json").read_text(encoding="utf-8"))
LEADS = re.compile(r"\d|percent|release|save|saving|spare|cut|reduce|less water|more water|keep water|store", re.I)
FIELDS = ("id", "order", "name_zh", "line_zh", "theory", "theory_zh", "sources", "prompt", "careful_zh")


def check_mind(m, name):
    """Returns what is wrong with a mind file. An empty list means that it may be asked."""
    bad = [f"{f} is missing" for f in FIELDS if f not in m]
    if bad:
        return bad
    if m["id"] != name: bad.append("id is not the file name")
    hit = LEADS.search(m["prompt"])
    if hit: bad.append(f"the prompt leads to an answer: '{hit.group()}'")
    if m["theory"] != "none" and not any(s.get("url") for s in m["sources"]): bad.append("a theory needs a source with an address")
    if len(m["name_zh"]) > 6 or len(m["line_zh"]) > 20: bad.append("name or line is too long")
    return bad


def minds():
    out = []
    for f in sorted((ROOT / "minds").glob("*.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        bad = check_mind(m, f.stem)
        if bad:
            raise ValueError(f"{f.name}: " + "; ".join(bad))
        out.append(m)
    return sorted(out, key=lambda m: m["order"])


def facts(s):
    """What a person could see that morning. It holds the releases of the four weeks before, never one of the coming week. Without the operators' record that field is left out."""
    need = demand(s)
    return json.dumps({"period_days": s["days"], "month": s["month"], "capacity": s["capacity"], "storage_now": s["storage_now"], "storage_now_percent_of_capacity": round(100 * s["storage_now"] / s["capacity"]),
                       "planned_demand_per_day": {**s["planned_demand_per_day"], "total": need}, **{k: s[k] for k in ("release_per_day_last_4_weeks",) if k in s}, "inflow_per_day_last_4_weeks": s["inflow_per_day_last_4_weeks"],
                       "rain_mm_last_4_weeks": s["rain_mm_last_4_weeks"], "storage_at_the_end_if_all_demand_is_served": max(0, round(s["storage_now"] + s["days"] * (s["expected_inflow_per_day"] - need))),
                       "days_the_storage_lasts_if_all_demand_is_served_and_no_inflow": round(s["storage_now"] / need)}, ensure_ascii=False)


def text(name, **k):
    t = (ROOT / f"prompts/{name}.txt").read_text(encoding="utf-8").strip()
    for a, b in k.items():
        t = t.replace("{" + a + "}", str(b))
    return mask_locale(t)


def request(system, user, fields):
    return {"model": BUDGET["model"], "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}], "max_tokens": BUDGET["max_output_tokens"], "reasoning_effort": BUDGET["reasoning_effort"],
            "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": {"type": "object", "additionalProperties": False, "required": list(fields), "properties": fields}}}}


def questions(state, slider_max):
    """Every question of this part, in the order of the page: {key: request}. slider_max is 400 times the hidden factor."""
    f, q = facts(state), {}
    for picks in itertools.product((0, 1), repeat=3):
        said = "\n".join(f"{g['ask_zh']} {g['answers_zh'][p]}" for g, p in zip(GAME["questions"], picks))
        q["you" + "".join(map(str, picks))] = request(text("guess_you_v1", slider_max=slider_max), f"{f}\nThe three answers of the visitor:\n{said}", GUESS)
    q["people"] = request(text("guess_people_v1"), f, GUESS)
    for m in minds():
        q["mind_" + m["id"]] = request(text("mind_v1", mind=m["prompt"]), f, MIND)
    return q


def run(state, slider_max, ledger, part="r1", **kw):
    """One question, one call. A broken answer is not asked again: that head or that guess says 沒有答案."""
    out, waiting = {}, None
    for key, body in questions(state, slider_max).items():
        try:
            a = json.loads(ask(body, part, ledger, **kw)[0])
            n = a["guess_per_day" if "guess_per_day" in a else "release_per_day"]
            ok = (type(n) in (int, float) and 0 <= n <= state["capacity"]
                  and (not key.startswith("you") or n <= slider_max)
                  and all(not isinstance(v, str) or v.strip() for v in a.values()))
        except Waiting as e:
            waiting = e
            continue
        except (CallFailed, ValueError, KeyError, TypeError):
            a, ok = None, False
        out[key] = a if ok else None
    if waiting:
        raise waiting
    return out
