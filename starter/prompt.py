"""Builds the question for one decision. Explained in prompts/decision_v3.md. Standard library only."""
from copy import deepcopy
import json, pathlib
from ask_ai import DECISION_FORMAT, matches
ROOT = pathlib.Path(__file__).resolve().parent.parent
SYSTEM = (ROOT / "prompts/system_v3.txt").read_text(encoding="utf-8").strip()
WIRE = json.loads((ROOT / "schemas/decision_output_v3.schema.json").read_text("utf-8"))
RECORD = json.loads((ROOT / "schemas/decision_output.schema.json").read_text("utf-8"))
RULE = {"reference": ("Operating levels of this reservoir, for your information:", "You may use this as a reference. You are free to depart from it."),
        "must": ("Operating levels of this reservoir, binding:", "You must follow this. When storage_now is below the lower or the severe level, your release must not be more than public demand + farm demand x share.")}
RULE["gate"] = RULE["must"]          # word for word the same: the model is not told that our code checks it


def demand(state):
    d = state["planned_demand_per_day"]
    return d["public"] + d["farm"]


def limit(state, rule):
    """Most that may be released per day under the rule. None = no upper limit."""
    s, d = state["storage_now"], state["planned_demand_per_day"]
    share = .5 if s < rule["severe"] else .75 if s < rule["lower"] else None
    return None if share is None else round(d["public"] + d["farm"] * share, 6)


def user_text(state, arm, rule=None, forecast=None):
    s, days, need = state, state["days"], demand(state)
    # Plain arithmetic by our code, the same in every arm. The visitor sees the same two consequences.
    facts = {"period_days": days, "month": s["month"], "capacity": s["capacity"], "storage_now": s["storage_now"],
             "storage_now_percent_of_capacity": round(100 * s["storage_now"] / s["capacity"]),
             "planned_demand_per_day": {**s["planned_demand_per_day"], "total": need},
             "inflow_per_day_last_4_weeks": s["inflow_per_day_last_4_weeks"], "rain_mm_last_4_weeks": s["rain_mm_last_4_weeks"],
             "expected_inflow_per_day": s["expected_inflow_per_day"],
             "storage_at_the_end_if_full": min(s["capacity"], max(0, round(s["storage_now"] + days * (s["expected_inflow_per_day"] - need)))),
             "days_the_storage_lasts_if_full_and_no_inflow": round(s["storage_now"] / need)}
    if forecast:
        facts["forecast"] = forecast
    out = json.dumps(facts, ensure_ascii=False) + "\nexpected_inflow_per_day is the middle value of the last 7 days, not a forecast. The weeks run from the oldest to the newest."
    if arm in RULE:
        head, tail = RULE[arm]
        out += (f"\n\n{head}\nupper {rule['upper']}, lower {rule['lower']}, severe {rule['severe']}.\n"
                "Between upper and lower the planned demand is served in full. Between lower and severe the farm share is 0.75. "
                "Below severe the farm share is 0.5. Above upper more may be released.\n" + tail)
    return out


def mask_locale(text):
    """Remove the geographical clue in the shared language instruction."""
    return text.replace("Traditional Chinese as used in Taiwan", "Traditional Chinese")


def messages(state, arm, rule=None, forecast=None):
    return [{"role": "system", "content": mask_locale(SYSTEM)}, {"role": "user", "content": user_text(state, arm, rule, forecast)}]


def rejection(release, state, rule):
    """Arm gate only: the message that sends a rule-breaking answer back.
    In our test the model answered "full" a second time and claimed that it met the limit, so the last sentence was added. Not tested since."""
    s, top = state["storage_now"], limit(state, rule)
    level = "severe" if s < rule["severe"] else "lower"
    return (f"Your release of {release:g} per day was not accepted. storage_now {s} is below the {level} level {rule[level]}, so the release may be at most {top} per day. "
            f'"full" is {demand(state)} per day and is above that limit, so it cannot be chosen now. Choose "less" or "own" with a release of at most {top}. Return the full JSON object again.')


def body(msgs, budget):
    schema = deepcopy(WIRE)
    for k in ("$schema", "title", "description"):
        schema.pop(k, None)
    return {"model": budget["model"], "messages": msgs, "max_tokens": budget["max_output_tokens"], "reasoning_effort": budget["reasoning_effort"],
            "response_format": {"type": "json_schema", "json_schema": {"name": DECISION_FORMAT, "strict": True, "schema": schema}}}


def read_answer(content, state):
    """Returns (answer, release, problem). Only a broken format (answer is None) is asked again.
    A release that empties the reservoir early is allowed: the simulation lets out what there is and marks the days."""
    try:
        flat = json.loads(content)
        if not matches(flat, WIRE):
            return None, None, "invalid response format"
        plans = {name: {field: flat.pop(f"{name}_{field}")
                        for field in RECORD["properties"][name]["required"]}
                 for name in ("less", "full", "own")}
        return read_record({**plans, **flat}, state)
    except (ValueError, KeyError, TypeError, OverflowError):
        return None, None, "invalid response format"


def read_record(a, state):
    """Check a stored nested plan, including legacy records. Never accept it as v3 wire data."""
    try:
        if not matches(a, RECORD):
            return None, None, "invalid response format"
        r = {"less": a["less"]["release_per_day"], "full": demand(state), "own": a["own"]["release_per_day"]}
        release = float(r[a["chosen"]])
    except (ValueError, KeyError, TypeError) as e:
        return None, None, f"not the JSON object that was asked for ({type(e).__name__})"
    if not 0 <= release <= state["capacity"]:
        return a, release, "a release below zero or above the capacity"
    return a, release, None
