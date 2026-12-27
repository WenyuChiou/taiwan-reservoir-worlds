"""Track-scoped snapshots, receipts and one immutable lock per decision slot."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import sqlite3

TRACKS = {"check", "policy", "history", "live", "future"}


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":"))


def digest(value):
    return sha256(encode(value).encode()).hexdigest()


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def check_scope(track, key, obj):
    if track not in TRACKS:
        raise ValueError("Unknown track")
    if track in ("history", "live") and key not in ("wrong_forecast", "farm", "grow"):
        return
    if isinstance(obj, list):
        for x in obj:
            check_scope(track, key, x)
    if isinstance(obj, dict):
        for name, value in obj.items():
            if name.startswith(("human", "operator_", "observed_release", "observed_storage")):
                raise ValueError("Do not put operator observations inside this track")
            check_scope(track, key, value)


def verify(records):
    last = ""
    for record in records:
        plain = {k: v for k, v in record.items() if k != "record_sha256"}
        if record["prev_record_sha256"] != last or record["record_sha256"] != digest(plain):
            raise ValueError("Record chain mismatch")
        last = record["record_sha256"]
    return last


class Book:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=3)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS snapshot(
              id TEXT PRIMARY KEY, track TEXT, case_key TEXT, arm TEXT, period_from TEXT,
              created_at TEXT, sha256 TEXT, body_json TEXT,
              UNIQUE(track,case_key,arm,period_from));
            CREATE TABLE IF NOT EXISTS decision(
              id TEXT PRIMARY KEY REFERENCES snapshot(id), track TEXT, case_key TEXT, arm TEXT,
              period_from TEXT, status TEXT, release_per_day REAL, decided_by TEXT,
              locked_at TEXT, record_sha256 TEXT, prev_record_sha256 TEXT, record_json TEXT,
              UNIQUE(track,case_key,arm,period_from));
            CREATE TABLE IF NOT EXISTS llm_call(
              id TEXT PRIMARY KEY, content_sha256 TEXT, provider TEXT, model_returned TEXT,
              reserved_at TEXT, received_at TEXT, neurons REAL, status TEXT);
            CREATE TABLE IF NOT EXISTS used_call(
              decision_id TEXT REFERENCES decision(id), call_id TEXT REFERENCES llm_call(id),
              PRIMARY KEY(decision_id,call_id));
            CREATE TABLE IF NOT EXISTS sim_day(
              track TEXT, case_key TEXT, arm TEXT, day TEXT, decision_id TEXT REFERENCES decision(id),
              start_storage REAL, applied_release REAL, spill REAL, end_storage REAL, body_json TEXT,
              PRIMARY KEY(track,case_key,arm,day));
            CREATE TABLE IF NOT EXISTS events(
              track TEXT, case_key TEXT, event TEXT, at TEXT, detail TEXT,
              UNIQUE(track,case_key,event,detail));
        """)

    def close(self):
        self.db.close()

    def event(self, track, key, event, detail):
        check_scope(track, key, detail)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",
                            (track, key, event, timestamp(), encode(detail)))

    def snapshot(self, track, key, arm, day, data):
        check_scope(track, key, data)
        identity = digest([track, key, arm, day, "shihmen", "run", "masked", 1, "none", "decision_v3"])
        mark = digest(data)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO snapshot VALUES(?,?,?,?,?,?,?,?)",
                            (identity, track, key, arm, day, timestamp(), mark, encode(data)))
        row = self.db.execute(
            "SELECT created_at,sha256,body_json FROM snapshot WHERE track=? AND id=?",
            (track, identity)).fetchone()
        if not row or row[1:] != (mark, encode(data)):
            self.event(track, key, "corrected_input", dict(id=identity, changed_to=mark))
            raise ValueError("Snapshot changed. Keep the previous lock and inspect corrected_input")
        return identity, row[0], mark

    def records(self, track, key, arm):
        if track not in TRACKS:
            raise ValueError("Unknown track")
        values = [json.loads(x[0]) for x in self.db.execute(
            "SELECT record_json FROM decision WHERE track=? AND case_key=? AND arm=? ORDER BY period_from",
            (track, key, arm))]
        verify(values)
        return values

    def history(self, track, key, arm):
        if track not in TRACKS:
            raise ValueError("Unknown track")
        return [json.loads(x[0]) for x in self.db.execute(
            "SELECT body_json FROM sim_day WHERE track=? AND case_key=? AND arm=? ORDER BY day",
            (track, key, arm))]

    def lock(self, record, calls):
        track = record["track"]
        key, arm = record["scenario"]["key"], record["scenario"]["arm"]
        check_scope(track, key, record)
        records = self.records(track, key, arm)
        start = record["period"]["from"]
        if records and start <= records[-1]["period"]["from"]:
            raise ValueError("Out-of-order or duplicate decision")
        record["prev_record_sha256"] = records[-1]["record_sha256"] if records else ""
        record["locked_at"] = timestamp()
        record["steps"].append(dict(step="locked", at=record["locked_at"]))
        record["record_sha256"] = digest(record)
        verify([*records, record])
        with self.db:
            self.db.execute("INSERT INTO decision VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (
                record["decision_id"], track, key, arm, start, record["status"],
                record["release_per_day"], record["rule_check"]["decided_by"], record["locked_at"],
                record["record_sha256"], record["prev_record_sha256"], encode(record)))
            for call in calls:
                self.db.execute("INSERT OR IGNORE INTO llm_call VALUES(?,?,?,?,?,?,?,?)", (
                    call["key"], call.get("payload_sha256"), record["model"]["provider"],
                    call.get("model_returned"), call["at"], call.get("received"), call["neurons"],
                    call["status"]))
                self.db.execute("INSERT OR IGNORE INTO used_call VALUES(?,?)",
                                (record["decision_id"], call["key"]))
        return record

    def settle(self, record, days):
        track, scenario = record["track"], record["scenario"]
        key, arm = scenario["key"], scenario["arm"]
        check_scope(track, key, days)
        with self.db:
            for day in days:
                params = (track, key, arm, day["date"])
                saved = self.db.execute(
                    "SELECT body_json FROM sim_day WHERE track=? AND case_key=? AND arm=? AND day=?",
                    params).fetchone()
                if saved and saved[0] != encode(day):
                    raise ValueError("Changed daily result")
                if not saved:
                    self.db.execute("INSERT INTO sim_day VALUES(?,?,?,?,?,?,?,?,?,?)", (
                        *params, record["decision_id"], day["start"], day["applied"],
                        day["spill"], day["end"], encode(day)))
