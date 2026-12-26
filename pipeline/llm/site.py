"""Static replay documents. Keep the private ledger and the site in different trees."""
from __future__ import annotations

import json
from pathlib import Path
import re
from statistics import fmean

from pipeline.simulate.history import baseline
from pipeline.simulate.rules import CURVES, ROOT, RULE_NOTE, curve
from .book import check_scope, encode, verify
from .inputs import START, WEEK, ONE, END
from .rounds import ARMS, CHOOSE, DRY, MODEL

PATHS = {"index.json": "index", "reservoirs.json": "index",
         "people/2021-05-25.json": "check", "choose/2021-05-25.json": "policy",
         "policy/drought_2020_21.json": "policy"}
FORBIDDEN = ["f" + "hy.wra.gov.tw", "翡" + "翠", "直" + "潭", "feit" + "sui", "zhi" + "tan",
             "api." + "cloudflare.com", "api." + "openai.com", "/chat/completions",
             "reasoning_" + "content", "chain_" + "of_thought", "<th" + "ink>"]
SECRET = re.compile(r"(?:ghp_|github_pat_|sk-|cfut_|cfat_|Bearer )[a-zA-Z0-9_-]{16,}"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|(?<![0-9a-f])[0-9a-f]{32}(?![0-9a-f])", re.I)


def files_for(inputs, result):
    def document(name, label, **kwargs):
        return dict(track=PATHS[name], label_zh=label, sample=inputs.sample,
                    rule_note=RULE_NOTE, rule_verified=CURVES["verified"],
                    rebuilt=[] if inputs.sample else ["storage"],
                    sources=["石門水庫營運統計", "2022 年版石門水庫運用要點",
                             "示範情境，非實際 AI 回答" if inputs.sample else "水利署營運與容量資料，用後來的修正版。重播已保存的決定。"],
                    **kwargs)

    proposed = result["people"]
    people_page = document("people/2021-05-25.json", "AI 猜你和換一種想法", **proposed)
    comparison = None
    week = [WEEK + i * ONE for i in range(7)]
    period = [START + i * ONE for i in range((END - START).days + 1)]
    if inputs.operators is not None:
        comparison = dict(release=fmean(inputs.operators[d]["release"] for d in week),
                          days=[inputs.operators[d] for d in week], estimated=True)
    choose = document("choose/2021-05-25.json", "換你決定", arms=result[CHOOSE],
                      start=inputs.openings[WEEK], demand=inputs.plan[WEEK].total,
                      capacity=inputs.cap(WEEK), comparison=comparison,
                      reference=inputs.plan[WEEK].baseline(inputs.openings[WEEK], curve(WEEK)),
                      inflows=[inputs.observations[d].inflow for d in week],
                      rain=[inputs.observations[d].rain_mm for d in week],
                      adjustments=[inputs.corrections[d] for d in week])
    history = [inputs.observations[d] for d in period]
    base = {name: baseline(history, inputs.openings[START], inputs.capacity, inputs.plan,
                           inputs.corrections, name) for name in ("rule", "full")}
    policy = document("policy/drought_2020_21.json", "四種管法與兩條程式對照線",
                      arms=result[DRY], baselines=base, levels=[curve(d) for d in period],
                      capacity=[inputs.cap(d) for d in period],
                      demand=[inputs.plan[d].total for d in period],
                      comparison=[inputs.operators[d] for d in period] if inputs.operators else None)
    return {
        "people/2021-05-25.json": people_page, "choose/2021-05-25.json": choose,
        "policy/drought_2020_21.json": policy,
        "index.json": document("index.json", "台灣水庫平行世界", version=1, recall=result["recall"],
                               model="mock-v1" if inputs.sample else MODEL,
                               note="示範數字，沒有發出模型請求。" if inputs.sample else "重播已保存的回答。"),
        "reservoirs.json": document("reservoirs.json", "水庫清單",
                                    items=[dict(id="shihmen", name="石門水庫", public=True,
                                                latest=None, status="即時資料未取得")]),
    }


def scan_text(text, name):
    if any(x.lower() in text.lower() for x in FORBIDDEN) or SECRET.search(text):
        raise ValueError(f"{name}: forbidden source, remote model endpoint or private material")


def review(files, *, production, models=None):
    if set(files) != set(PATHS):
        raise ValueError("Missing or unexpected replay document")
    if models is None:
        models = json.loads((ROOT / "config/models.example.json").read_text("utf-8"))["models"]
    allowed = {m["model"] for m in models if m.get("public_ok") is True and m.get("enabled") is True}

    def inspect(obj, path):
        if isinstance(obj, list):
            for i, item in enumerate(obj):
                inspect(item, f"{path}/{i}")
        if not isinstance(obj, dict):
            return
        for key, item in obj.items():
            at = f"{path}/{key}"
            if key in {"reasoning", "analysis", "raw_response", "raw_reasoning", "token", "account_id"}:
                raise ValueError(f"{at}: forbidden field")
            if production:
                if key in ("sample", "mock", "test_only", "is_sample") and item is not False:
                    raise ValueError(f"{at}: sample record")
                if key in ("public", "public_ok", "verified", "rule_verified") and item is not True:
                    raise ValueError(f"{at}: missing approval")
                if key in ("source", "provider") and item in ("mock", "fixture", "test"):
                    raise ValueError(f"{at}: mock provider")
                if key in ("requested", "returned", "model", "model_returned", "model_id") and isinstance(item, str):
                    if item != MODEL or item not in allowed:
                        raise ValueError(f"{at}: unknown or unapproved model")
            inspect(item, at)

    for name, track in PATHS.items():
        page = files[name]
        if page.get("track") != track or not {"label_zh", "sources", "rebuilt"} <= page.keys():
            raise ValueError(f"{name}: wrong track or provenance")
        scan_text(encode(page), name)
        if production and (page.get("sample") is not False or page.get("rule_verified") is not True
                           or CURVES.get("verified") is not True):
            raise ValueError(f"{name}: sample or unchecked rule table")
        inspect(page, name)
        if "arms" in page:
            if set(page["arms"]) != set(ARMS):
                raise ValueError(f"{name}: missing decision line")
            for arm, line in page["arms"].items():
                check_scope(track, name, line)
                verify(line["records"])
                for record in line["records"]:
                    if record["track"] != track or record["scenario"]["arm"] != arm:
                        raise ValueError(f"{name}: mixed records")
                    if production:
                        meta = record["model"]
                        if meta.get("requested") not in allowed or meta.get("provider") != "cloudflare_workers_ai":
                            raise ValueError(f"{name}: unapproved model")
                        if record["rule_check"]["decided_by"] == "model" and not meta.get("receipts"):
                            raise ValueError(f"{name}: missing receipts")
                        for receipt in meta["receipts"]:
                            real(receipt, allowed, name)
    if production:
        if files["index.json"].get("model") != MODEL or MODEL not in allowed:
            raise ValueError("index.json: no approved model")
        people = files["people/2021-05-25.json"]["items"]
        if not people or sum(k.startswith("you") for k in people) != 8:
            raise ValueError("people: missing visitor branches")
        for item in people.values():
            real(item["receipt"], allowed, "people")
        earlier = files["people/2021-05-25.json"].get("earlier_weeks", [])
        from pipeline.simulate.calendar_audit import verified
        expected = [w for w in verified()[2]["weeks"] if not w.get("fixed")]
        if len(earlier) != len(expected):
            raise ValueError("people: missing historical comparison or reason")
        for entry, selection in zip(earlier, expected, strict=True):
            if any(selection[k] != entry[k] for k in ("date", "year")):
                raise ValueError("people: wrong historical dates")
            if entry["date"] is None:
                if entry != dict(year=selection["year"], date=None, status="unavailable",
                                 reason=selection["reason"]):
                    raise ValueError("people: unsupported week")
            elif entry["status"] == "budget":
                if set(entry) != {"year", "date", "status", "reason"} or entry["reason"] != ["core_reserved"]:
                    raise ValueError("people: incorrect omission")
            else:
                real(entry["receipt"], allowed, "earlier week")
                if entry["status"] not in ("ok", "failed") or (
                        (entry["status"] == "ok") != (entry["amount"] is not None)):
                    raise ValueError("people: inconsistent earlier guess")
        real(files["index.json"]["recall"]["receipt"], allowed, "recall")


def real(row, allowed, name):
    if (row.get("test_only") is not False or row.get("source") != "outbox"
            or row.get("status") == "ok" and row.get("model_returned") not in allowed):
        raise ValueError(f"{name}: unverified or mock receipt")


def write_files(files, folder, *, production=False):
    review(files, production=production)
    folder = Path(folder)
    for name, item in files.items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".tmp")
        tmp.write_text(encode(item) + "\n", encoding="utf-8", newline="\n")
        tmp.replace(target)
