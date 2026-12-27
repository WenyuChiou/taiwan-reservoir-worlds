"""Read unmodified Shimen ODS exports and the daily rainfall HTML table offline.

No row is a storage observation. Never replace an absent measurement by zero.
Only the dedicated inflow series is used as inflow. Operations has an independent
inflow column and published aggregates that can differ from the sums of days.
"""
from __future__ import annotations

import calendar
import csv
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

from pipeline.period import FIRST, LAST

LICENSE = "https://web.wra.gov.tw/shihmen/cp.aspx?n=7653"
INDEX = "https://web.wra.gov.tw/shihmen/cl.aspx?n=7471"
FIELDS = ("inflow_kt", "ops_inflow_kt", "flood_sediment_kt", "power_kt", "direct_kt",
          "afterbay_kt", "downstream_kt", "allocated_kt", "rain_mm")
OPS = ["水庫入流量", "排洪排砂", "發電", "庫區直接供水", "後池供水", "後池下游配水", "標的總配水"]
EXPORTS = {"inflow": "inflow", "outflow": "UsefulWater", "rain": "rainfall"}
PROVENANCE = ["path", "source", "downloaded_utc", "license", "sha256", "rows",
              "missing_days", "role", "source_sha256", "last_day"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def integer(text: str) -> int | None:
    text = text.strip()
    if not text:
        return None
    if not re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)", text):
        raise ValueError(f"Expected an integer or an empty cell, received {text!r}")
    return int(text.replace(",", ""))


class Tables(HTMLParser):
    """Read table cells only. No scripts, form data or hidden fields are exported."""

    def __init__(self):
        super().__init__()
        self.tables = []
        self.cell = None
        self.row = None
        self.table = None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = []
        if tag == "tr" and self.table is not None:
            self.row = []
        if tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data.strip())

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append("".join(self.cell))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def daily_table(path: Path, year: int, kind: str) -> list:
    parser = Tables()
    parser.feed(path.read_text("utf-8-sig"))
    parser.close()
    title = {"inflow": "日入流量", "rain": "日降雨量", "outflow": "運轉水量"}[kind]
    candidates = [t for t in parser.tables if len(t) >= 34 and title in "".join(t[0])]
    if len(candidates) != 1:
        raise ValueError(f"Missing or ambiguous {kind} table in {year}")
    table = candidates[0]
    if kind != "outflow" and (len(table) != 34 or str(year - 1911) not in table[0][0]
                              or table[1][1:] != [f"{m:02}月" for m in range(1, 13)]):
        raise ValueError(f"Unexpected calendar in {path.name}")
    return table


def calendar_series(table: list, year: int) -> dict[date, int | None]:
    result = {}
    for day, row in enumerate(table[2:33], 1):
        if row[0] != str(day) or len(row) != 13:
            raise ValueError(f"Bad day row {year}, {day}")
        for month, cell in enumerate(row[1:], 1):
            if day <= calendar.monthrange(year, month)[1]:
                result[date(year, month, day)] = integer(cell)
    return result


def sheets(path: Path) -> list:
    with ZipFile(path) as package:
        if package.getinfo("content.xml").file_size > 12_000_000:
            raise ValueError("Oversized ODS")
        raw = package.read("content.xml")
        if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
            raise ValueError("Not a plain ODS export")
        doc = ElementTree.fromstring(raw)
    return [[[("".join(cell.itertext())).strip() for cell in row]
             for row in sheet.findall(".//{*}table-row")]
            for sheet in doc.findall(".//{*}table")]


def flow_tables(path: Path, year: int, kind: str) -> tuple[dict, list]:
    book = sheets(path)
    intake = kind == "inflow"
    header = ["日期", "入流量（千噸）"] if intake else ["日", *OPS]
    if len(book) != 13 or len(book[0]) != 13:
        raise ValueError(f"Expected an annual summary and twelve sheets in {path.name}")
    if book[0][0] != (["月份", "石門水庫入流量（千噸）"] if intake else ["月份", *OPS]):
        raise ValueError("Unexpected monthly columns")
    days, monthly = {}, []
    for month, rows in enumerate(book[1:], 1):
        summary = book[0][month]
        if (rows[0] != header or len(summary) != len(header) or
                summary[0].removesuffix("月") != str(month)):
            raise ValueError(f"Unexpected sheet in {year}-{month}")
        monthly.append([integer(cell) for cell in summary[1:]])
        for row in rows[1:]:
            if len(row) != len(header):
                raise ValueError(f"Bad column count in {path.name}")
            if intake:
                m, day = map(int, row[0].split("/"))
                if m != month:
                    raise ValueError("Month shifted")
            else:
                day = int(row[0].removesuffix("日"))
            key = date(year, month, day)
            if key in days:
                raise ValueError(f"Duplicate date {key}")
            days[key] = [integer(cell) for cell in row[1:]]
    return days, monthly


def check_source(path: Path, year: int, kind: str) -> dict:
    meta = json.loads(path.with_suffix(path.suffix + ".meta").read_text("utf-8"))
    url = urlsplit(meta["url"])
    if (url.scheme != "https" or url.netloc != "web.wra.gov.tw" or
            meta["status"] != 200 or sha256(path) != meta["sha256"] or
            datetime.fromisoformat(meta["when"]).utcoffset() != timedelta(0)):
        raise ValueError(f"Unverified source for {path.name}")
    if path.suffix == ".ods":
        args = parse_qs(url.query)
        if args.get("year") != [str(year)] or args.get("n") != [EXPORTS[kind]]:
            raise ValueError("Export identity mismatch")
    return meta


def write(path: Path, fields, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(fields)
        out.writerows(rows)


def read_year(folder: Path, year: int, cut: date):
    """Return source observations through the last complete reporting day."""
    end = min(date(year, 12, 31), cut)
    if end.year != year:
        raise ValueError("Year is after the cut")
    sources, inputs = {}, {}
    for kind in EXPORTS:
        for fmt in ("html", "ods"):
            path = folder / f"{year}-{kind}.{fmt}"
            if not path.exists() and fmt == "html" and year == cut.year:
                path = folder / f"{kind}.html"
            sources[kind, fmt] = check_source(path, year, kind)
            inputs[kind, fmt] = path
    inflow, i_months = flow_tables(inputs["inflow", "ods"], year, "inflow")
    operations, o_months = flow_tables(inputs["outflow", "ods"], year, "outflow")
    rain = daily_table(inputs["rain", "html"], year, "rain")
    rain_mm = calendar_series(rain, year)
    rain_book = sheets(inputs["rain", "ods"])
    if len(rain_book) != 1 or len(rain_book[0]) != 33:
        raise ValueError("Unexpected rainfall workbook")
    if any(cell for row in rain_book[0][1:32] for cell in row[1:]):
        raise ValueError("Rainfall export changed. Compare the two sources first.")
    intake_html = daily_table(inputs["inflow", "html"], year, "inflow")
    online = calendar_series(intake_html, year)
    page_ops = daily_table(inputs["outflow", "html"], year, "outflow")
    online_ops = {}
    month = 0
    for row in page_ops[2:]:
        if "月" in row[0]:
            month = int(row[0].split("月")[0])
        else:
            key = date(year, month, int(row[0].removesuffix("日")))
            if key > end and len(row) == 1:
                continue
            if key in online_ops or len(row) != 8:
                raise ValueError("Invalid operations page")
            online_ops[key] = list(map(integer, row[1:]))
    day = date(year, 1, 1)
    rows, differences = [], []
    while day <= end:
        i = inflow.get(day, [None])[0]
        op = operations.get(day, [None] * 7)
        if i != online.get(day):
            differences.append((day.isoformat(), "inflow", i, online.get(day)))
        if op != online_ops.get(day):
            differences.append((day.isoformat(), "operations", op, online_ops.get(day)))
        rows.append([day.isoformat(), i, *op, rain_mm[day]])
        day += timedelta(days=1)
    summaries = []
    for month in range(end.month):
        values = [*i_months[month], *o_months[month], integer(rain[-1][month + 1])]
        selected = [r for r in rows if int(r[0][5:7]) == month + 1]
        if values[0] != integer(intake_html[-1][month + 1]):
            raise ValueError("Monthly inflow mismatch between ODS and HTML")
        if sum(r[1] for r in selected if r[1] is not None) != values[0]:
            raise ValueError("Available inflow cells do not reproduce published aggregate")
        summaries.append([f"{year}-{month + 1:02}", *values])
    return rows, summaries, sources, differences


def build(folder: Path, output: Path, cut: date = LAST):
    destination = output / "history"
    provenance, reports = [], []
    for year in range(FIRST.year, cut.year + 1):
        rows, monthly, sources, differences = read_year(folder, year, cut)
        missing = {name: [r[0] for r in rows if r[i] is None]
                   for i, name in enumerate(FIELDS, 1)}
        report = {"year": year, "rows": len(rows), "through": rows[-1][0],
                  "missing": {k: v for k, v in missing.items() if v},
                  "html_ods_differences": differences,
                  "different_inflow": sum(1 for r in rows if r[1] != r[2]),
                  "ops_inflow_kt_published_minus_daily":
                      sum(m[2] for m in monthly) - sum(r[2] for r in rows if r[2] is not None)}
        reports.append(report)
        print(json.dumps(report, ensure_ascii=False))
        for suffix, table, label in (("daily", rows, "day"), ("monthly", monthly, "month")):
            path = destination / f"shimen-{year}-{suffix}.csv"
            write(path, [label, *FIELDS], table)
            for (kind, fmt), source in sources.items():
                cols = {"inflow": [1], "outflow": range(2, 9), "rain": [9]}[kind]
                count = sum(any(r[c] is None for c in cols) for r in rows)
                if fmt == "html":
                    for when, col, ods, web in differences:
                        if col == kind:
                            def missing_row(value):
                                return value is None or (isinstance(value, list) and None in value)
                            count += int(missing_row(web)) - int(missing_row(ods))
                if kind == "rain" and fmt == "ods":
                    count = len(rows)
                used = fmt == ("html" if kind == "rain" else "ods")
                role = ("input" if used else "audit") + f"/{kind}/{fmt}"
                provenance.append(["data/history/" + path.name, source["url"], source["when"],
                                   LICENSE, sha256(path), len(table), count, role,
                                   source["sha256"], rows[-1][0]])
    write(output / "PROVENANCE.csv", PROVENANCE, provenance)
    return reports
