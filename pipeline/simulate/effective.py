"""Check published effective storage without assigning intraday readings to midnight."""
from __future__ import annotations

from datetime import date
import json

from . import checkpoints
from .rules import MissingSource, ROOT

ADDITIONS = ROOT / "data/context/shimen-stock.csv"


def review(reports):
    """Return one explicit outcome per dated reference, including unsupported dates."""
    base = checkpoints.read()
    extra = checkpoints.read(ADDITIONS, entry=ADDITIONS)
    if (len(extra) != 1 or extra[0].day != date(2015, 3, 23)
            or extra[0].kind != "timed" or str(extra[0].clock) != "15:00:00"):
        raise MissingSource("Missing dated follow-up")
    exact = {row.observation.day: row for result in reports.values() for row in result.history}
    records = []
    seen = set()
    for q in sorted((q for q in base + extra if q.day), key=lambda q: (q.day, str(q.clock))):
        instant = (q.day, q.clock)
        if q.day.year not in reports or instant in seen:
            raise MissingSource("Duplicate or out-of-scope storage check")
        seen.add(instant)
        row = dict(day=str(q.day), time=q.clock.strftime("%H:%M") if q.clock else None,
                   published=q.publication.isoformat() if q.publication else None,
                   volume=float(q.volume), kind=q.kind, source=q.source, digest=q.digest,
                   reason=None, min_error=None, ok=None)
        if q.day in exact:
            target = exact[q.day]
            test = checkpoints.check(q, target)
            if q in extra:
                # Both fields of this dated source are printed to hundredths.
                if q.rate is None or abs(q.volume * 100 - target.capacity * q.rate) > (
                        target.capacity + 100) / 200:
                    raise MissingSource("March observation disagrees with the operating capacity")
            if not test["ok"]:
                raise MissingSource(f"Independent observation failed on {q.day}")
            row.update(test, method="same_curve", time=row["time"])
        else:
            reason = reports[q.day.year].report["failures"] or ["outside_curve"]
            row.update(method="unresolved", reason=reason)
        records.append(row)
    return dict(controls=records)


if __name__ == "__main__":
    from .calendar_audit import verified
    print(json.dumps(review(verified()[0]), indent=2, allow_nan=False))
