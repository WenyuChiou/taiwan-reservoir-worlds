"""Balance fixtures, chronology, curve anchors and missing-data checks."""
from datetime import date, timedelta
import json
import unittest

from pipeline.balance import step, trace
from pipeline.simulate.history import (Observation, MissingSource, baseline, feedback,
                                       prior_adjustment, read_days, reconcile)
from pipeline.simulate.rules import (ROOT, RULE_NOTE, CURVES, Demand, capacity_for, curve,
                                     historical_version, linked_inflow, volume, zone)
from scripts.baselines import report, sample_scenario


def fixture(name):
    return json.loads((ROOT / "fixtures" / (name + ".json")).read_text(encoding="utf-8"))


class Balance(unittest.TestCase):
    def test_02_edges(self):
        for case in fixture("step_cases"):
            with self.subTest(case["name"]):
                v = step(case["start"], case["inflow"], case["requested"],
                         case["residual"], case["capacity"])
                self.assertEqual(dict(rel=v.applied, out=v.out, spill=v.overflow, end=v.end),
                                 case["expected"])
        self.assertEqual(step(1, 0, 2, -4, 5).underflow, 3)
        self.assertEqual(step(50, 0, 2, 0, 40).overflow, 8)
        for value in (None, -1, True, float("nan"), float("inf"), "1"):
            with self.assertRaises(ValueError):
                step(1000, 0, value, 0, 1200)
        with self.assertRaises(ValueError):
            list(trace(1, [1, 2], [1], [0], [3]))

    def test_01_02_replay_synthetic_month(self):
        f = fixture("water_balance_shihmen")
        for policy, field in (("human", "human_release"), ("model", "model_requested")):
            replay = list(trace(f["start_storage"], f["inflow"], f[field],
                                f["residual"], [f["capacity"]] * 30))
            self.assertEqual(len(replay), 30)
            self.assertEqual([x.end for x in replay], f[policy + "_storage_end"])
            if policy == "model":
                self.assertEqual([x.out for x in replay], f["model_applied_out"])
                self.assertEqual([x.overflow for x in replay], f["model_spill"])

    def test_11_linked(self):
        for item in fixture("linked_cases")["cases"]:
            self.assertAlmostEqual(linked_inflow(item["recorded_inflow"], item["human_up"],
                                                 item["line_up"]), item["expected_inflow"])
        self.assertAlmostEqual(volume(56), 483.84)
        self.assertEqual(linked_inflow(505, 484, 800), 505)
        self.assertEqual(linked_inflow(30, 200, 400), 30)
        self.assertEqual(linked_inflow(40, 200, 400), 240)

    def test_12_transfer_conserves_total(self):
        totals = []
        for upstream in [200, 100]:
            high = step(2000, 300, upstream, 0, 5000)
            low = step(1200, linked_inflow(300, 200, high.out), 90, 0, 4000)
            totals.append((high.end, low.end))
        self.assertEqual(totals[0][1] - totals[1][1], 100)
        self.assertEqual(sum(totals[0]), sum(totals[1]))


class Policy(unittest.TestCase):
    def test_03_17_all_anchors_and_interpolation(self):
        from calendar import monthrange
        for version, expected in [("shihmen_2022", 12), ("tsengwen_2024", 36)]:
            self.assertEqual(len(CURVES[version]["rows"]), expected)
            for r in CURVES[version]["rows"]:
                d = date(2024, r["month"], r.get("from_day", monthrange(2024, r["month"])[1]))
                self.assertEqual(curve(d, version),
                                 {k: r[k] for k in ("upper", "lower", "severe")})
        self.assertEqual(curve(date(2020, 12, 31))["upper"], 19500)
        self.assertAlmostEqual(curve(date(2020, 2, 1))["lower"], 17500 - 2500 / 29)
        self.assertEqual(curve(date(2021, 1, 1))["upper"], 19500)
        anchors = curve(date(2020, 12, 21), "tsengwen_2024")
        self.assertEqual(anchors, dict(upper=50849, lower=36000, severe=25000))
        self.assertEqual(zone(38000, curve(date(2020, 12, 25), "tsengwen_2024"), 5300),
                         "upper_to_lower")
        self.assertEqual(zone(33000, anchors, 5300), "upper_to_lower")
        self.assertEqual(zone(51000, anchors, 3000), "above_upper")

    def test_23_versions_and_capacity(self):
        self.assertEqual(historical_version(date(2018, 4, 16)), "shihmen_2017")
        self.assertEqual(historical_version(date(2022, 6, 8)), "shihmen_2018")
        self.assertEqual(historical_version(date(2022, 6, 9)), "shihmen_2022")
        for old in ["shihmen_2017", "shihmen_2018"]:
            with self.assertRaises(MissingSource):
                curve(date(2020, 1, 1), old)
        caps = {2021: 20000, 2022: 19700}
        self.assertEqual([capacity_for(date(y, 5, 1), caps) for y in caps], list(caps.values()))
        with self.assertRaises(MissingSource):
            capacity_for(date(2023, 1, 1), caps)
        self.assertEqual(RULE_NOTE, "" if CURVES["verified"] else "規線還沒有人工核對")

    def test_daily_plan_and_boundaries(self):
        plan = Demand.annual(80 * 366, 20 * 366, 60 * 366, 2020)
        levels = dict(upper=19500, lower=8000, severe=4000)
        self.assertEqual(plan, Demand(100, 60))
        self.assertEqual(plan.limit(3999, levels), 130)
        self.assertEqual(plan.limit(4000, levels), 145)
        self.assertIsNone(plan.limit(8000, levels))
        self.assertEqual(plan.baseline(20200, levels), 260)

    def test_drought_scenario(self):
        sample = sample_scenario()
        for name in ("rule", "full"):
            line = baseline(*sample, name)
            self.assertEqual(len(line), 308)
            self.assertEqual(line[-1]["date"], "2021-07-05")
            for i, r in enumerate(line):
                self.assertEqual(r["requested"], line[i - i % 7]["requested"])
                self.assertGreaterEqual(r["end"], 0)
        result = report()
        self.assertTrue(result["sample"])
        self.assertTrue(all(x["worst_balance_error"] < 1e-7
                            for x in result["baselines"].values()))
        self.assertFalse(result["annual_audit"])
        measured = report(example=False)
        self.assertFalse(measured["sample"])
        self.assertEqual(measured["comparison"]["days"], 308)
        self.assertEqual(sorted(map(int, measured["annual_audit"])), list(range(2015, 2027)))
        self.assertTrue(all(r["replay_max_error"] == 0 for r in measured["annual_audit"].values() if r["ok"]))
        for row in measured["baselines"].values():
            self.assertLess(row["worst_balance_error"], 1e-7)


class Timing(unittest.TestCase):
    @staticmethod
    def year(y):
        return [Observation(date(y, 1, 1) + timedelta(days=i), 5, 0, 5)
                for i in range((date(y + 1, 1, 1) - date(y, 1, 1)).days)]

    def annual(self, y, end, published=None):
        return reconcile(y, 6000, end, 10000, self.year(y), definition_checked=True,
                         published_on=published or date(y + 1, 3, 15))

    def test_22_annual_closure_and_reporting(self):
        for y in (2018, 2019, 2020, 2021, 2022):
            audit, rows = self.annual(y, 6300)
            self.assertEqual(audit.status, "reconciled")
            self.assertAlmostEqual(rows[-1].end, 6300)
            self.assertAlmostEqual(audit.adjustment, 300 / len(rows))
        self.assertEqual(self.annual(2020, 6500)[0].status, "reconciled")
        self.assertEqual(self.annual(2020, 6501)[0].status, "mismatch")
        partial, rows = reconcile(2026, 6000, None, 10000, self.year(2026)[:302],
                                  definition_checked=True)
        self.assertIsNone(partial.replay_gap)
        self.assertEqual(partial.status, "unpublished")
        self.assertEqual(rows[-1].end, 6000)
        with self.assertRaises(MissingSource):
            reconcile(2021, 1, 2, 20, self.year(2021), definition_checked=False)
        with self.assertRaises(MissingSource):
            reconcile(2021, 1, 2, 20, self.year(2021)[:-1], definition_checked=True)
        rows = self.year(2021)
        rows[0] = Observation(rows[0].day, 210, 0, 5)
        rows[1] = Observation(rows[1].day, 5, 0, 210)
        clipped, _ = reconcile(2021, 9900, 9900, 10000, rows, definition_checked=True,
                               published_on=date(2022, 6, 1))
        self.assertGreater(clipped.max_clip, 0)
        self.assertFalse(clipped.usable)

    def test_24_four_weeks_no_future_or_operator_data(self):
        d = date(2021, 5, 25)
        days = list(read_days(d - timedelta(days=28), d + timedelta(days=6)))
        observations = {r.day: r for r in days}
        def build():
            return feedback(d - timedelta(days=28), d - timedelta(days=1), observations)
        before = build()
        for r in days:
            observations[r.day] = Observation(r.day, r.inflow if r.day < d else 1234567,
                                             r.rain_mm if r.day < d else 1234567, 98765)
        self.assertEqual(before, build())
        del observations[d - timedelta(days=1)]
        with self.assertRaises(MissingSource):
            build()

    def test_30_prior_years_only(self):
        day = date(2021, 5, 25)
        eligible = self.annual(2019, 6365)[0]
        future = self.annual(2021, 6438)[0]
        late = self.annual(2020, 6450, date(2021, 6, 1))[0]
        unreliable = self.annual(2018, 6600)[0]
        self.assertEqual(prior_adjustment(day, [future, late, eligible, unreliable]), 1.0)
        with self.assertRaises(MissingSource):
            prior_adjustment(day, [future, late, unreliable])
        with self.assertRaises(ValueError):
            prior_adjustment(day, [eligible, eligible])
