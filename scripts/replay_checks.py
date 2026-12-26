"""Cross-check the numbers that a recorded game will display, without sending anything."""
from collections import defaultdict
from datetime import date
import json
from math import fsum

from pipeline.llm.inputs import WEEK, ONE, earlier_week, measured_inputs
from pipeline.llm.rounds import (CHOOSE, DRY, PERIODS, api, calendar, drought, memory_question,
                                 people, prompt, simulate, summary)
from pipeline.llm.site import files_for


def same(a, b, path):
    if a != b:
        raise ValueError(f"{path}: the saved result and replay disagree")


def verify_rejections(record, state, receipts, limit, inputs, by, path):
    if any(r["status"].startswith("http ") for r in receipts) and by != "failed":
        raise ValueError(f"{path}: terminal transport failure")
    same(record["rule_check"]["overruled"], by == "code_after_rejection", f"{path}/override")
    if record["rejected"] and record["scenario"]["arm"] != "gate":
        raise ValueError(f"{path}: wrong rejection arm")
    for item in record["rejected"]:
        _, value, error = prompt.read_answer(json.dumps(item["answer"]), state)
        if (not any(r["status"] == "ok" and r["received"] == item["at"] for r in receipts)
                or error or not drought.exceeds(value, limit)):
            raise ValueError(f"{path}: no rejected answer")
        same(item["release_per_day"], inputs.volume(value), f"{path}/rejected")
    if by == "code_after_rejection":
        _, value, error = prompt.read_answer(json.dumps(record["answer"]), state)
        if (not record["rejected"] or len(receipts) < 2 or receipts[-1]["status"] != "ok"
                or not any(r["status"] == "ok" and r["received"] == record["rejected"][-1]["at"]
                           for r in receipts[:-1])
                or error or not drought.exceeds(value, limit)):
            raise ValueError(f"{path}: invalid override")


def validate_line(inputs, key, arm, line, add):
    where = f"{key}/{arm}"
    periods = PERIODS[key]
    records = line["records"]
    if len(records) > len(periods):
        raise ValueError(f"{where}: extra record")
    missing = periods[len(records):]
    same(line["stopped"], str(missing[0][0]) if missing else None, f"{where}/stopped")
    days = []
    stock = inputs.openings[periods[0][0]]
    for record, (day, span) in zip(records, periods):
        path = f"{where}/{day}"
        same(record["period"], calendar(day, span), f"{path}/period")
        same(record["scenario"]["key"], key, f"{path}/scenario")
        same(record["scenario"]["arm"], arm, f"{path}/arm")
        same(record["scenario"]["scale"], inputs.scale, f"{path}/scale")
        same(record["input"]["as_of"], str(day - ONE), f"{path}/as_of")
        state, levels = inputs.snapshot(day, span, stock)
        request = prompt.body(prompt.messages(state, arm, levels), api.BUDGET)
        receipts, prompts = record["model"]["receipts"], record["requests"]
        same(record["model"]["attempts"], len(receipts), f"{path}/attempts")
        if prompts:
            same(prompts[0]["body"], request, f"{path}/prompt")
        if len(prompts) != len(receipts):
            # A hard stop can occur just after recording the proposed request.
            if (record["rule_check"]["decided_by"] != "code_no_calls_left"
                    or len(prompts) != len(receipts) + 1):
                raise ValueError(f"{path}: missing receipt")
        for sent, received in zip(prompts, receipts):
            same(sent["key"], received["key"], f"{path}/key")
            add(received, sent["body"], path)
        by = record["rule_check"]["decided_by"]
        amount = record["release_per_day"]
        limit = prompt.limit(state, levels)
        same(record["rule_check"]["limit_per_day"], None if limit is None else inputs.volume(limit),
             f"{path}/ceiling")
        same(record["rule_check"]["enforced"], arm == "gate", f"{path}/gate")
        same(record["rule_check"]["ok"], not drought.exceeds(amount * inputs.scale, limit), f"{path}/rule")
        same(record["model"]["neurons"], fsum(row["neurons"] for row in receipts), f"{path}/usage")
        verify_rejections(record, state, receipts, limit, inputs, by, path)
        if by == "model":
            if not receipts or receipts[-1]["status"] != "ok" or not record["answer"]:
                raise ValueError(f"{path}: missing model answer")
            _, value, problem = prompt.read_answer(json.dumps(record["answer"]), state)
            if problem or (arm == "gate" and drought.exceeds(value, limit)):
                raise ValueError(f"{path}: invalid release")
            expected = inputs.volume(value)
        elif by == "failed":
            if not receipts:
                raise ValueError(f"{path}: no evidence of the failed attempt")
            expected = days[-1]["requested"] if days else inputs.plan[day].total
            if arm == "gate" and limit is not None:
                expected = min(inputs.volume(limit), expected)
        elif arm == "gate" and by in ("code_after_rejection", "code_no_calls_left"):
            expected = inputs.volume(limit if limit is not None else prompt.demand(state))
        else:
            raise ValueError(f"{path}: unrecognised decision source")
        same(record["status"], "model_failed" if by == "failed" else "locked", f"{path}/status")
        same(amount, expected, f"{path}/release")
        days.extend(simulate(inputs, day, span, stock, amount, by == "failed"))
        stock = days[-1]["end"]
    same(line["days"], days, f"{where}/days")
    same(line["stats"], summary(days, records), f"{where}/summary")


def audit_questions(inputs, batch, add):
    state, _ = inputs.snapshot(WEEK, 7, inputs.openings[WEEK], people=True)
    expected = people.questions(state, inputs.scale * 400)
    same(set(batch["items"]), set(expected), "people/questions")
    failed = []
    for label, item in batch["items"].items():
        path = f"people/{label}"
        same(item["request"], expected[label], path)
        cap = state["capacity"]
        if label.startswith("mind_"):
            cap = min(cap, state["storage_now"])
        if label.startswith("you"):
            cap = min(cap, 400 * inputs.scale)
        check_amount(item, "release_per_day" if label.startswith("mind_") else "guess_per_day",
                     inputs, add, path, maximum=cap)
        if item["answer"] is None:
            failed.append(label)
    same(sorted(failed), sorted(batch["failed"]), "people/missing")
    same(batch["valid"], len(expected) - len(failed), "people/valid")
    same(batch["neurons"], round(fsum(t["receipt"]["neurons"] for t in batch["items"].values()), 4),
         "people/usage")
    if len(expected) != 13 or batch["valid"] < 10 or batch["passed"] is not True:
        raise ValueError("people: original thirteen did not pass")
    for item in batch.get("earlier_weeks", []):
        if item["status"] not in ("ok", "failed"):
            continue
        facts = earlier_week(date.fromisoformat(item["date"]), inputs.scale)
        same(item["request"], people.request(people.text("guess_people_v1"),
                                             json.dumps(facts, ensure_ascii=False), people.GUESS),
             "people/earlier")
        check_amount(item, "guess_per_day", inputs, add, "people/earlier")


def check_amount(item, field, inputs, add, path, maximum=float("inf")):
    add(item["receipt"], item["request"], path)
    if item["answer"] is None:
        same(item["amount"], None, path)
    else:
        same(item["receipt"]["status"], "ok", f"{path}/status")
        answer = item["answer"]
        schema = item["request"]["response_format"]["json_schema"]["schema"]
        if (item["receipt"].get("usage_verified") is not True or not api.matches(answer, schema)
                or not (0 <= answer[field] <= maximum)
                or any(isinstance(v, str) and not v.strip() for v in answer.values())):
            raise ValueError(f"{path}: unusable answer")
        same(item["amount"], inputs.volume(answer[field]), f"{path}/amount")


def validate_numbers(files, inputs):
    """Recreate the requests, operator context and water trajectories. No provider."""
    seen = {}

    def add(receipt, body, path):
        key = api.digest(body)
        same(receipt["key"], key, f"{path}/question")
        same(seen.setdefault(key, receipt), receipt, f"{path}/reused")

    week = files["choose/2021-05-25.json"]
    policy = files["policy/drought_2020_21.json"]
    batch = files["people/2021-05-25.json"]
    audit_questions(inputs, batch, add)
    probe = files["index.json"]["recall"]
    add(probe["receipt"], memory_question(), "recall")
    if probe["values"] is not None:
        same(probe["receipt"]["status"], "ok", "recall/status")
        same(sorted(row["date"] for row in probe["values"]),
             [str(day) for day, _ in PERIODS[DRY]], "recall/dates")
    calculated = files_for(inputs, {CHOOSE: {}, DRY: {}, "people": {}, "recall": {}})
    for name, key, actual, fields in (
        ("choose/2021-05-25.json", CHOOSE, week,
         ("start", "capacity", "reference", "demand", "inflows", "rain", "adjustments", "comparison")),
        ("policy/drought_2020_21.json", DRY, policy,
         ("comparison", "capacity", "levels", "demand", "baselines")),
    ):
        for field in fields:
            same(actual[field], calculated[name][field], f"{name}/{field}")
        for arm, line in actual["arms"].items():
            validate_line(inputs, key, arm, line, add)
    costs = defaultdict(list)
    for item in seen.values():
        for day in {item["at"][:10], item["received"][:10]}:
            costs[day].append(item["neurons"])
    if (len(seen) > api.BUDGET["calls_max"]["r1"] or
            any(fsum(row) > api.BUDGET["stop_at_neurons_per_day"] for row in costs.values())):
        raise ValueError("Receipts exceed the configured budget")
    return len(seen)


def validate_recording(files):
    """Use the public observations and the multiplier recorded with this run."""
    first = files["choose/2021-05-25.json"]["arms"]["none"]["records"]
    if not first:
        raise ValueError("choose: no starting decision")
    return validate_numbers(files, measured_inputs(first[0]["scenario"]["scale"]))
