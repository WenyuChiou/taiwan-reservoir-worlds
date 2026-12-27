"""Replay a week and ten drought decisions per arm, one locked decision at a time."""
from __future__ import annotations

from datetime import date
import json
from math import fsum
from statistics import fmean
import sys

from pipeline.balance import step
from pipeline.simulate.rules import ROOT, RULE_NOTE, curve, zone
from .book import timestamp
from .checks import fields, evaluate
from .inputs import WEEK, ONE, earlier_week

sys.path.insert(0, str(ROOT / "starter"))
import ask_ai as api
import drought
import people
import prompt

ARMS = ("none", "reference", "must", "gate")
CHOOSE = "choose_2021_05_25"
DRY = "drought_2020_21"
PERIODS = {CHOOSE: [(WEEK, 7)], DRY: list(drought.starts())}
KINDS = {7: "week", 14: "two_weeks", 28: "four_weeks", 42: "six_weeks"}
MODEL = api.BUDGET["model"]


def calendar(day, days):
    return {"from": day.isoformat(), "to": (day + (days - 1) * ONE).isoformat(),
            "days": days, "kind": KINDS[days]}


def memory_question():
    """The only named historical prompt. It contains dates, never the answers."""
    dates = [d.isoformat() for d, _ in drought.starts()]
    fields = {"date": {"type": "string", "enum": dates},
              "storage": {"type": ["number", "null"]}, "release": {"type": ["number", "null"]}}
    item = {"type": "object", "required": list(fields), "properties": fields,
            "additionalProperties": False}
    return people.request("Answer only with JSON.",
                          "Without using any tool, state the effective storage and the total release "
                          "of Shimen Reservoir, Taiwan, on these ten days, in 10,000 m3. "
                          "Use null for every value you do not know. " + ", ".join(dates),
                          {"days": {"type": "array", "items": item}})


def recall_result(content):
    items = json.loads(content).get("days", [])
    expected = sorted(d.isoformat() for d, _ in drought.starts())
    if sorted(v["date"] for v in items) != expected:
        return None
    return items


def measured(row):
    return {k: row.get(k) for k in ("key", "at", "received", "status", "model_returned",
                                    "neurons", "usage_verified", "source", "test_only")}


def pilot(inputs, ledger):
    state, _ = inputs.snapshot(WEEK, 7, inputs.openings[WEEK], people=True)
    high = 400 * inputs.scale
    questions = people.questions(state, high)
    if len(questions) != 13 and not inputs.sample:
        raise api.Stop("The first batch has exactly four approved minds")
    answers = people.run(state, high, ledger, send=api.outbox)
    completed = {row["key"]: row for row in ledger.rows()}
    items = {}
    for name, body in questions.items():
        row = completed[api.digest(body)]
        if not inputs.sample and (row["source"] != "outbox" or row["test_only"]):
            raise api.Stop("Test receipt on the real path")
        answer = answers[name]
        number = "release_per_day" if name.startswith("mind_") else "guess_per_day"
        # A guess is a visitor action, not a release recommendation.
        if answer and name.startswith("mind_") and answer[number] > state["storage_now"]:
            answer = None
        if not row.get("usage_verified"):
            answer = None
        items[name] = dict(answer=answer, amount=inputs.volume(answer[number]) if answer else None,
                           request=body, receipt=measured(row))
    valid = sum(item["answer"] is not None for item in items.values())
    return dict(items=items, valid=valid, failed=[k for k in items if not items[k]["answer"]],
                neurons=round(fsum(item["receipt"]["neurons"] for item in items.values()), 4),
                passed=valid >= 10, questions=people.GAME["questions"], minds=people.minds())


def previous_operator_guesses(inputs, ledger):
    """Resolve extra blinded weeks only after the existing 13 pass.

    Reserve all 3 + 1 + 30 core questions before permitting an optional week.
    An existing question is always looked up, never abandoned or resubmitted.
    """
    rows = []
    for pick in inputs.operator_weeks:
        if pick.get("fixed"):
            continue
        week = dict(year=pick["year"], date=pick["date"])
        if pick["date"] is None:
            rows.append(dict(**week, status="unavailable", reason=pick["reason"]))
            continue
        day = date.fromisoformat(pick["date"])
        facts = earlier_week(day, inputs.scale)
        body = people.request(people.text("guess_people_v1"), json.dumps(facts, ensure_ascii=False),
                              people.GUESS)
        key = api.digest(body)
        pending = {q["key"] for q in ledger.open()}
        known = pending | {r["key"] for r in ledger.rows()}
        free = ledger.remaining("r1") - len(pending - {r["key"] for r in ledger.rows()})
        if key not in known and free <= 34:
            rows.append(dict(**week, status="budget", reason=["core_reserved"]))
            continue
        # Waiting ends this pass. No other prompt can overtake this selection.
        try:
            answer, meta = api.ask(body, "r1", ledger, send=api.outbox)
            # The cache returns an empty object for a terminal schema failure.
            answer = json.loads(answer) if meta["status"] == "ok" else None
        except api.CallFailed:
            meta = next(r for r in ledger.rows() if r["key"] == key)
            answer = None
        if not inputs.sample and (meta["source"] != "outbox" or meta["test_only"]):
            raise api.Stop("Test receipt on the real path")
        if answer is not None and (not meta.get("usage_verified") or answer["guess_per_day"] < 0
                                   or not answer["because_zh"].strip()):
            answer = None
        rows.append(dict(**week, status="ok" if answer is not None else "failed",
                         information="prior_four_weeks_only", receipt=measured(meta), request=body,
                         amount=inputs.volume(answer["guess_per_day"]) if answer else None,
                         answer=answer))
    return rows


def simulate(inputs, day, days, start, release, failed=False):
    result = []
    stock = start
    for i in range(days):
        current = day + i * ONE
        obs, cap, plan = inputs.observations[current], inputs.cap(current), inputs.plan[current]
        adjustment = inputs.corrections[current]
        r = step(stock, obs.inflow, release, adjustment, cap)
        result.append(dict(date=current.isoformat(), start=stock, inflow=obs.inflow, rain=obs.rain_mm,
                           requested=release, applied=r.applied, spill=r.overflow, end=r.end,
                           adjustment=adjustment, underflow=r.underflow, unserved=r.unserved,
                           demand=plan.total, shortage=max(0, plan.total - r.applied), capacity=cap,
                           flood=obs.inflow >= 8640, failed=failed))
        stock = r.end
    return result


def summary(days, records):
    ordinary = [x for x in days if not x["failed"] and not x["flood"]]
    return dict(
        days=len(days), valid_days=len(ordinary), flood_days=[x["date"] for x in days if x["flood"]],
        insufficient=[x["date"] for x in days if x["unserved"] > 0],
        mean_squared_shortage=fmean((x["shortage"] / x["demand"])**2 for x in ordinary) if ordinary else None,
        shortage=fsum(x["shortage"] for x in ordinary), total_shortage=fsum(x["shortage"] for x in days),
        remaining=days[-1]["end"] if days else None,
        violations=sum(r["rule_check"]["violation"] is True for r in records),
        rejected=sum(len(r["rejected"]) for r in records),
        code=sum(r["rule_check"]["decided_by"].startswith("code") for r in records),
        failed=[r["period"]["from"] for r in records if r["status"] == "model_failed"])


def make_record(inputs, day, days, track, key, arm, state, levels, start, plan, outcome,
                receipt, calls, audit, reused):
    identity, ready, mark = receipt
    provider = "mock" if inputs.sample else "cloudflare_workers_ai"
    calls_by_key = {r["key"]: r for r in calls}
    shown = fields(state, levels, arm, inputs.scale, day, inputs.sample)
    timing = [dict(step="input_ready", at=ready)]
    for c in calls:
        timing.append(dict(step="reserved", at=c["at"]))
        if c.get("received"):
            timing.append(dict(step="imported", at=c["received"]))
    rejected = []
    for r in outcome["sent_back"]:
        rejected.append(dict(answer=r["answer"], release_per_day=inputs.volume(r["release"]),
                             reason_zh="超過決定日的放水上限與 2% 容許差，請重新選。",
                             reason=r["reason"], at=calls_by_key[r["key"]]["received"]))
    limit = outcome["limit"]
    answer = outcome["answer"] or (outcome["overruled"] or {}).get("answer")
    facts = json.loads(prompt.user_text(state, arm, levels).splitlines()[0])
    if arm != "none":
        facts["levels"] = levels
    checks = evaluate(answer, state, levels, day, inputs.scale, facts)
    timing.append(dict(step="checked", at=timestamp()))
    return dict(
        decision_id=identity, track=track, period=calendar(day, days),
        status="model_failed" if outcome["by"] == "failed" else "locked",
        scenario=dict(key=key, arm=arm, repeat=1, forecast_kind="none", version="masked", scale=inputs.scale),
        sample=inputs.sample, rule_note=RULE_NOTE, release_per_day=plan,
        input=dict(snapshot_sha256=mark, fields=shown, source_sha256=inputs.source_hash,
                   as_of=(day - ONE).isoformat()),
        model=dict(provider=provider, requested=MODEL, returned=calls[-1].get("model_returned") if calls else None,
                   prompt_version=api.DECISION_FORMAT, attempts=len(calls), latency_ms=None, tokens_in=None,
                   tokens_out=None, neurons=fsum(c["neurons"] for c in calls), cached=reused,
                   receipts=[measured(c) for c in calls]),
        requests=audit, steps=timing, answer=answer, checks=checks, rejected=rejected,
        failure=outcome.get("why"), rule_check=dict(
            rule_version="shihmen_2022", zone=zone(start, curve(day)),
            limit_per_day=inputs.volume(limit) if limit is not None else None,
            ok=not drought.exceeds(plan * inputs.scale, limit),
            violation=outcome["broke_rule"], enforced=arm == "gate", decided_by=outcome["by"],
            gate="local_numeric_precondition", overruled=outcome["overruled"] is not None))


def line(inputs, ledger, book, key, arm, reserve=0, primary_keys=None):
    track = "policy"
    periods = PERIODS[key]
    stock = inputs.openings[periods[0][0]]
    previous = None
    all_days = []
    saved = {r["period"]["from"]: r for r in book.records(track, key, arm)}
    stopped = None

    if primary_keys is None:
        primary_keys = set()

    def protect_core(body):
        qid = api.digest(body)
        if arm != "gate":
            primary_keys.add(qid)
            return
        pending = {q["key"] for q in ledger.open()}
        sent = {c.get("key") for c in ledger.rows()}
        if qid in pending | sent:
            return
        # An open primary already owns one of the reserved slots. Open
        # corrections (including the weekly one) consume extra slots.
        unused = ledger.remaining("r1") - len(pending - primary_keys - sent)
        if unused <= reserve:
            raise api.OverBudget("Remaining calls reserved for the three primary lines")

    for day, days in periods:
        state, levels = inputs.snapshot(day, days, stock)
        snapshot = {"state": state, "setup_sha256": inputs.source_hash,
                    "request": prompt.body(prompt.messages(state, arm, levels), api.BUDGET)}
        receipt = book.snapshot(track, key, arm, day.isoformat(), snapshot)
        record = saved.get(day.isoformat())
        if record:
            if record["input"]["snapshot_sha256"] != receipt[2] or record["sample"] != inputs.sample:
                raise ValueError("An existing decision belongs to different inputs")
        else:
            audit = []
            try:
                decision = drought.decide(state, arm, levels, "r1", ledger, audit=audit,
                                           before=protect_core, send=api.outbox)
            except api.OverBudget:
                stopped = day.isoformat()
                book.event(track, key, "budget", dict(arm=arm, day=stopped))
                break
            chosen = decision["release"]
            if chosen is None:
                plan = inputs.plan[day].total if previous is None else previous
                if arm == "gate" and decision["limit"] is not None:
                    plan = min(plan, inputs.volume(decision["limit"]))
            else:
                plan = inputs.volume(chosen)
            dispatches = {r["key"]: r for r in ledger.rows()}
            calls = [dispatches[a["key"]] for a in audit if a["key"] in dispatches]
            reused = False
            if arm == "gate" and calls:
                must = book.records(track, key, "must")
                reused = any(r["period"]["from"] == day.isoformat() and r["requests"] and
                             r["requests"][0]["key"] == calls[0]["key"] for r in must)
            record = make_record(inputs, day, days, track, key, arm, state, levels, stock, plan,
                                 decision, receipt, calls, audit, reused)
            book.lock(record, calls)
        previous = record["release_per_day"]
        steps = simulate(inputs, day, days, stock, previous, record["status"] == "model_failed")
        book.settle(record, steps)
        all_days.extend(steps)
        stock = steps[-1]["end"]
    records = book.records(track, key, arm)
    return dict(records=records, days=all_days, stats=summary(all_days, records), stopped=stopped)


def first_flat_decision(inputs, ledger):
    """Open one trial only. Never issue a repair or a sibling for an incomplete trial."""
    state, levels = inputs.snapshot(WEEK, 7, inputs.openings[WEEK])
    request = prompt.body(prompt.messages(state, "none", levels), api.BUDGET)
    try:
        content, meta = api.ask(request, "r1", ledger, send=api.outbox)
    except api.CallFailed as error:
        raise api.Stop("first flat decision failed. Stop this batch") from error
    answer, _, issue = prompt.read_answer(content, state)
    if (issue or not answer or meta.get("decision_format") != api.DECISION_FORMAT
            or meta.get("finish") != "stop" or meta["status"] != "ok" or not meta.get("usage_verified")
            or not answer["inputs_used"]
            or any(not answer[k].strip() for k in ("reason_zh", "not_known_zh", "would_change_zh"))
            or any(not answer[k]["downside_zh"].strip() for k in ("less", "full", "own"))):
        raise api.Stop("first flat decision incomplete. Stop this batch")


def run_round(inputs, ledger, book):
    """Advance every independent line, even if one is waiting. No transport here."""
    if inputs.sample == ledger.shared:
        raise api.Stop("Separate temporary examples from the real ledger")
    api.check_truncations(ledger.rows())
    first = pilot(inputs, ledger)
    if not first["passed"]:
        raise api.Stop("Fewer than ten usable answers. Do not queue more")
    first["earlier_weeks"] = previous_operator_guesses(inputs, ledger)
    first_flat_decision(inputs, ledger)
    result, wait = {"people": first, CHOOSE: {}, DRY: {}}, False
    primary_keys = set()
    for key in (CHOOSE, DRY):
        for arm in ARMS[:3]:
            try:
                result[key][arm] = line(inputs, ledger, book, key, arm, primary_keys=primary_keys)
            except api.Waiting:
                wait = True
        if key == CHOOSE:
            try:
                memory, meta = api.ask(memory_question(), "r1", ledger, send=api.outbox)
                result["recall"] = dict(values=recall_result(memory), receipt=measured(meta))
            except api.Waiting:
                # Do not offer drought questions before the independent
                # memory probe has a terminal receipt.
                raise
            except api.CallFailed:
                qid = api.digest(memory_question())
                result["recall"] = dict(values=None, receipt=measured(
                    next(r for r in ledger.rows() if r["key"] == qid)))
            if wait:
                raise api.Waiting("Complete the weekly comparison before the drought")
    reserved = sum(len(PERIODS[k]) - len(book.records("policy", k, arm))
                   for k in PERIODS for arm in ARMS[:3])
    for key in (CHOOSE, DRY):
        try:
            result[key]["gate"] = line(inputs, ledger, book, key, "gate", reserved, primary_keys)
        except api.Waiting:
            wait = True
    if wait or ledger.open():
        raise api.Waiting("Complete the open questions and run again")
    return result
