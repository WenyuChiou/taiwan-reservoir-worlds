"""Read only Shimen rows from the two publicly licensed WRA annual bulletins.

The books change layout, units and meaning over time. Use the printed text,
including the measurement month and revision sign, not buried workbook formulas.
"""
from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from .shimen import sha256, write

OPS = "https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7396"
CAP = "https://www.wra.gov.tw/News_Content.aspx?n=2945&s=7395"
LICENSE = "https://www.wra.gov.tw/cp.aspx?n=6274"
TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
TARGET = "石門水庫"
FIELDS = ("year", "start", "inflow", "power", "farm", "domestic", "industry", "loss", "end",
          "opening_source", "ops_status", "effective_capacity", "survey", "effective_from",
          "reported_unit", "ops_workbook", "capacity_workbook")


def cells(row):
    out = []
    for cell in row:
        if cell.tag not in (TABLE + "table-cell", TABLE + "covered-table-cell"):
            continue
        text = "".join("".join(p.itertext()) for p in cell.findall(".//{*}p"))
        count = int(cell.get(TABLE + "number-columns-repeated", "1"))
        if count < 1:
            raise ValueError("Invalid column span")
        out.extend([re.sub(r"\s+", "", text)] * min(count, 64 - len(out)))
        if len(out) == 64:
            break
    return out


def reports(path):
    with ZipFile(path) as ods:
        if ods.getinfo("content.xml").file_size > 55_000_000:
            raise ValueError("Oversized report")
        xml = ods.read("content.xml")
    if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
        raise ValueError("Expected plain ODS content")
    for tab in ET.fromstring(xml).findall(".//{*}table"):
        first = []
        for source in tab.findall(".//{*}table-row"):
            row = cells(source)
            if not any(row):
                continue
            if len(first) < 7:
                first.append(row)
            if TARGET in row:
                yield first, row


def amount(text, scale=1):
    text = text.removesuffix("®")
    if text in ("", "-", "…", "'-"):
        return None
    if not re.fullmatch(r"(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", text):
        raise ValueError("Unknown annotation in annual report: " + text)
    return Decimal(text.replace(",", "")) * scale


def headings(rows):
    return ["".join(row[i] for row in rows if len(row) > i)
            for i in range(max(map(len, rows)))]


def position(columns, pattern, optional=False):
    hits = [i for i, title in enumerate(columns) if re.search(pattern, title)]
    if not hits and optional:
        return None
    if len(hits) != 1:
        raise ValueError(f"Expected one column matching {pattern}: {hits}")
    return hits[0]


def operations(headers, row):
    titles = "".join("".join(r) for r in headers)
    if "百萬立方公尺" in titles:
        scale = 100
    elif "萬立方公尺" in titles:
        scale = 1
    else:
        raise ValueError("Missing operational volume unit")
    cols = headings(headers[4:])
    old = "未經發電" in titles

    def value(pattern, optional=False):
        at = position(cols, pattern, optional)
        return None if at is None else amount(row[at], scale)

    return dict(start=value("期初存水量", True), inflow=value("進水量|入流量"),
                power=value("(?<!未經)發電水量"), loss=value("損耗水量"),
                end=value("(?<!期初)存水量"), farm=value("農業用水|灌溉用水"),
                domestic=value("生活用水|公共給水"), industry=value("工業用水"),
                reported_unit="million_m3" if scale == 100 else "10k_m3",
                ops_status="nonpower_uses_only" if old else "reported")


def capacity(headers, row, year):
    cols = headings(headers[4:])
    at = position(cols, r"^(目前|最新施測)?有效容量")
    if "萬立方公尺" not in cols[at]:
        raise ValueError("Missing capacity unit")
    measurement = position(cols, "完成庫容", optional=True)
    text = row[measurement].removesuffix("®") if measurement is not None else ""
    if text:
        parts = re.fullmatch(r"(\d{2,3})(?:\.(\d{2}))?", text)
        if not parts:
            raise ValueError("Unexpected survey month")
        surveyed = int(parts[1]) + 1911
        month = int(parts[2] or 0)
        if not 0 <= month <= 12 or surveyed > year:
            raise ValueError("Invalid survey date")
        start = date(surveyed + 1, 1, 1) if month in (0, 12) else date(surveyed, month + 1, 1)
        label = str(surveyed) + (f"-{month:02}" if month else "")
    else:
        # Early books have only a year-end inventory. Never backdate it to January.
        start, label = date(year + 1, 1, 1), ""
    return dict(effective_capacity=amount(row[at]), survey=label, effective_from=str(start))


def extract(path, year, kind):
    matches = []
    if kind not in ("ops", "cap"):
        raise ValueError("Unknown bulletin type")
    for header, row in reports(path):
        title = "".join("".join(r) for r in header)
        if not re.search(rf"(?<!\d){year - 1911}年", title):
            raise ValueError(f"{path.name} lacks the expected year")
        item = operations(header, row) if kind == "ops" else capacity(header, row, year)
        if item not in matches:
            matches.append(item)
    if not matches:
        raise ValueError(f"No Shimen row in {path.name}")
    if len(matches) == 1:
        return matches[0]
    if kind == "cap":
        raise ValueError("Conflicting measurements")
    # A worksheet conflict cannot be resolved by choosing whichever total fits.
    result = {k: v if all(row[k] == v for row in matches) else None
              for k, v in matches[0].items()}
    result["ops_status"] = "conflicting_sheets"
    return result


def collect(folder: Path, manifest: Path):
    with manifest.open(encoding="utf-8", newline="") as f:
        sources = list(csv.DictReader(f))
    yearly = {}
    for source in sources:
        year, kind = int(source["year"]), source["kind"]
        name = source["file"]
        if Path(name).name != name or not re.fullmatch(r"[\w()（）-]+\.ods", name):
            raise ValueError("Invalid source name")
        path = folder / name
        if sha256(path) != source["sha256"]:
            raise ValueError(f"Changed report: {name}")
        group = yearly.setdefault(year, {})
        if kind in group:
            raise ValueError("Duplicate report")
        group[kind] = (name, extract(path, year, kind))
    if set(yearly) != set(range(2001, 2026)):
        raise ValueError("Incomplete calendar")
    previous_end = None
    output = []
    for year, pair in sorted(yearly.items()):
        op_name, ops = pair["ops"]
        cap_name, cap = pair["cap"]
        origin = "reported" if ops["start"] is not None else "missing"
        if year < 2015 and ops["start"] is None and previous_end is not None:
            ops["start"] = previous_end
            origin = "previous_december_31"
        output.append(dict(year=year, opening_source=origin, **ops, **cap,
                           ops_workbook=op_name, capacity_workbook=cap_name))
        previous_end = ops["end"]
    return output


def save_annual(rows, output):
    write(output, FIELDS, [[row[k] for k in FIELDS] for row in rows])
