"""Checks for the public explanation. No private reasoning or extra model calls."""
from __future__ import annotations

from datetime import timedelta
import json
import re

from pipeline.balance import step
from pipeline.simulate.rules import curve, zone

LABELS = {
    "days": ("這次要決定幾天", "天"),
    "month": ("時節", ""),
    "capacity": ("有效容量", "萬立方公尺"),
    "storage_now": ("起點蓄水", "萬立方公尺"),
    "planned_demand_per_day": ("計畫需求（推估）", "萬立方公尺／天"),
    "inflow_per_day_last_4_weeks": ("過去四週的日均進水", "萬立方公尺／天"),
    "rain_mm_last_4_weeks": ("過去四週的累積雨量", "毫米"),
    "expected_inflow_per_day": ("前七天進水中位數", "萬立方公尺／天"),
    "upper": ("規線上限", "萬立方公尺"),
    "lower": ("規線下限", "萬立方公尺"),
    "severe": ("規線嚴重下限", "萬立方公尺"),
}
UNSCALE = set(LABELS) - {"days", "month", "rain_mm_last_4_weeks"}


def converted(value, scale):
    if isinstance(value, list):
        return [converted(n, scale) for n in value]
    if isinstance(value, dict):
        return {k: converted(n, scale) for k, n in value.items()}
    return round(value / scale, 4)


def fields(state, levels, arm, scale, day, sample):
    shown = {**state, **(levels if arm != "none" else {})}
    out = []
    for key, raw in shown.items():
        label, unit = LABELS[key]
        if key not in UNSCALE:
            value = raw
        else:
            value = converted(raw, scale)
        if key in levels:
            source = "2022 年版操作規線內插"
        elif key in ("inflow_per_day_last_4_weeks", "rain_mm_last_4_weeks", "expected_inflow_per_day"):
            source = "石門水庫營運統計日表"
        elif key in ("month", "days"):
            source = "事先排定的決定日期"
        elif sample:
            source = "示範情境與先前模擬（樣本）"
        elif key == "storage_now":
            source = "依進出水重建起點，之後按本線逐日計算"
        else:
            source = "水庫基本資料與年度用水推估"
        out.append(dict(name=key, label_zh=label, unit=unit, value=value, masked=raw,
                        source_zh=source, observed_at=(day - timedelta(days=1)).isoformat()))
    return out


def numbers(text):
    return {float(s) for s in re.findall(r"(?<![\d.])-?\d+(?:\.\d+)?", text.replace(",", ""))}


def evaluate(answer, state, levels, day, scale, shown_facts):
    """Check the three options in model units. Compute consequences in physical units."""
    result = dict(schema_ok=False, feasible=False, less_is_less=False,
                  numbers_found=False, text_ok=False, computed={})
    if not answer:
        return result
    demand = sum(state["planned_demand_per_day"].values())
    proposed = {"less": answer["less"]["release_per_day"], "full": demand,
                "own": answer["own"]["release_per_day"]}
    end_levels = curve(day + timedelta(days=state["days"] - 1))
    for name, choice in proposed.items():
        available = 0 <= choice <= state["capacity"]
        stock = state["storage_now"] / scale
        if available:
            for _ in range(state["days"]):
                stock = step(stock, state["expected_inflow_per_day"] / scale, choice / scale,
                             0, state["capacity"] / scale).end
        result["computed"][name] = dict(
            release_per_day=round(choice / scale, 4), masked_release=choice,
            projected_end=round(stock, 4) if available else None,
            zone=zone(stock, end_levels) if available else None,
            feasible=available, downside_zh=answer[name]["downside_zh"])
    wanted = [answer[k] for k in ("reason_zh", "not_known_zh", "would_change_zh")]
    wanted += [answer[k]["downside_zh"] for k in proposed]
    valid = numbers(json.dumps([shown_facts, proposed], ensure_ascii=False))
    used = numbers(answer["reason_zh"])
    result.update(
        schema_ok=True,
        feasible=all(v["feasible"] for v in result["computed"].values()),
        less_is_less=proposed["less"] < demand and len(set(proposed.values())) == 3,
        numbers_found=used <= valid, unknown_numbers=sorted(used - valid),
        text_ok=all(t.strip() and not re.search(r"[a-z]+_[a-z_]+|\b(?:capacity|month|forecast)\b", t, re.I)
                    for t in wanted),
        inputs_ok=(2 <= len(set(answer["inputs_used"])) <= 3 and
                   set(answer["inputs_used"]) <= set(state)),
    )
    return result
