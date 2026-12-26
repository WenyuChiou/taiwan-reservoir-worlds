"""The drought run of release 1: when the AI is asked, and how code fills the days between.
44 weeks from 2020-09-01 to 2021-07-05. The AI decides 10 times: every six weeks in the first half year, every four weeks after that, every two weeks when it gets serious, then once for the recovery.

A run that ends with Stop is simply started again: the saved answers are read back for free and the line goes on where it was."""
import datetime as dt
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.balance import step
from ask_ai import BUDGET, CallFailed, OverBudget, Waiting, ask, digest
from prompt import body, demand, limit, messages, read_answer, rejection
WEEKS = [6] * 4 + [4] * 3 + [2] * 2 + [4]
START = dt.date(2020, 9, 1)
assert sum(WEEKS) == 44


def starts():
    d = START
    for w in WEEKS:
        yield d, 7 * w
        d += dt.timedelta(days=7 * w)


def exceeds(release, ceiling):
    """Local numeric precondition, compared with WAGF RuleCondition (MIT)."""
    return ceiling is not None and release > ceiling * 1.02


def decide(state, arm, rule, part, ledger, *, audit=None, before=None, **kw):
    """One decision: the release, who decided, every answer that was sent back, and the last one that code had to overrule."""
    msgs, top = messages(state, arm, rule), limit(state, rule)
    out = {"limit": top, "sent_back": [], "overruled": None, "answer": None, "broke_rule": None}
    def request(contents):
        question = body(contents, BUDGET)
        if before:
            before(question)
        if audit is not None:
            audit.append({"key": digest(question), "body": question})
        return ask(question, part, ledger, **kw)[0]

    try:
        for turn in range(1 + BUDGET["gate_rejections_per_decision"]):
            content = request(msgs)
            a, release, problem = read_answer(content, state)
            if a is None:                                          # one repair for a broken format
                fix = [{"role": "user", "content": "The response format was invalid. Return only the complete requested JSON object."}]
                content = request(msgs + fix)
                a, release, problem = read_answer(content, state)
            if problem:
                return {**out, "release": None, "by": "failed", "why": problem, "answer": a}
            broke = exceeds(release, top)
            if arm != "gate" or not broke:
                return {**out, "release": release, "by": "model", "answer": a, "broke_rule": broke}
            if turn < BUDGET["gate_rejections_per_decision"]:
                out["sent_back"].append({"answer": a, "release": release, "reason": rejection(release, state, rule),
                                         "key": audit[-1]["key"] if audit is not None else None})
                msgs = msgs + [{"role": "assistant", "content": content}, {"role": "user", "content": rejection(release, state, rule)}]
        return {**out, "release": top, "by": "code_after_rejection", "overruled": {"answer": a, "release": release}, "broke_rule": True}
    except CallFailed as e:
        return {**out, "release": None, "by": "failed", "why": str(e)}
    except OverBudget as e:
        if arm != "gate":
            raise
        return {**out, "release": demand(state) if top is None else top, "by": "code_no_calls_left", "why": str(e)}


def run(arm, storage, history, inflow, rain, rule_on, need, capacity, ledger, part="r1", **kw):
    """history and rain start 28 days before 2020-09-01. history: those 28 inflows. inflow: 308 daily values. rain: 28 + 308 daily values.
    rule_on(day) gives the three levels, need(day) public and farm demand. All volumes already multiplied by the hidden factor."""
    assert len(history) == 28 and len(inflow) == 308 and len(rain) == 336
    known, day, out = list(history) + list(inflow), 0, []
    for start, days in starts():
        past, wet = known[day:day + 28], rain[day:day + 28]        # the 28 days before this decision, never the day itself
        state = {"days": days, "month": f"{'early' if start.day < 11 else 'middle of' if start.day < 21 else 'late'} {start:%B}", "capacity": capacity, "storage_now": round(storage),
                 "planned_demand_per_day": need(day), "inflow_per_day_last_4_weeks": [round(sum(past[i:i + 7]) / 7) for i in range(0, 28, 7)],
                 "rain_mm_last_4_weeks": [round(sum(wet[i:i + 7])) for i in range(0, 28, 7)], "expected_inflow_per_day": round(sorted(past[-7:])[3])}
        try:
            d = decide(state, arm, rule_on(day), part, ledger, **kw)
        except OverBudget as e:                                    # the line ends here and the page says so
            out.append({"start": start.isoformat(), "days": days, "by": "stopped", "why": str(e)})
            return out
        plan = d["release"]
        if plan is None:                                           # failed: the same as last time, and in gate never above the limit
            plan = out[-1]["release"] if out else demand(state)
            if arm == "gate" and d["limit"] is not None:
                plan = min(plan, d["limit"])
        short = 0
        for _ in range(days):
            result = step(storage, inflow[day], plan, 0, capacity)
            short += result.unserved > 0
            storage = result.end
            day += 1
        out.append({"start": start.isoformat(), "days": days, "storage_now": state["storage_now"], "storage_end": round(storage), **d, "release": plan, "days_without_enough_water": short})
    return out


def run_all(*given, **kw):
    """The four lines. By the outbox road every line lays out its next question before we stop to wait, so the whole drought takes about 11 rounds."""
    out, waiting = {}, None
    for arm in ("none", "reference", "must", "gate"):
        try:
            out[arm] = run(arm, *given, **kw)
        except Waiting as e:
            waiting = e
    if waiting:
        raise waiting
    return out


def plan_text():
    from people import minds
    n, k = len(WEEKS), len(minds())
    base = 3 + 8 + 1 + k + 1 + 3 * n
    worst, cap = base + 1 + 2 * n, BUDGET["calls_max"]["r1"]
    return (f"AI guesses you: 8\nAI guesses the operators: 1\none morning, {k} minds: {k}\nthe same week, three ways to give the rule: 3\ndoes it remember, ten dates in one question: 1\n"
            f"the drought: {n} decisions x 3 = {3 * n}, on " + ", ".join(d.isoformat() for d, _ in starts()) +
            f"\ntogether {base}. gate reuses the answers of must until the first one that breaks the rule. If it breaks every one, {worst} would be needed; the cap is {cap}, then code goes on alone.\n"
            f"tested averages, 57 and 31 neurons: about {57 * (3 * n + 4) + 31 * (9 + k)} for all, at most {57 * cap} at the cap. Daily stop {BUDGET['stop_at_neurons_per_day']}, free {BUDGET['free_neurons_per_day']}.")
