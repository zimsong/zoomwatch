import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import direct_alert as da

NOW = datetime.fromisoformat("2026-12-28T08:00+09:00")


def days(n=60, p=range(0, 60, 2), skip=()):
    d0 = NOW.replace(tzinfo=None)
    return {(d0 + timedelta(days=i)).strftime("%Y-%m-%d"):
            [["KE071", "18:15", "EP" if i in p else "E"]] for i in range(n) if i not in skip}


def date(i):
    return (NOW + timedelta(days=i)).strftime("%Y-%m-%d")


def run(seen, collected="2026-12-28T07:50+09:00", o=None, i=None, now=NOW):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"collected": collected, "routes": [
            {"city": "밴쿠버", "O": o or days(), "I": i or days()}]}, f)
    try:
        return da.check(f.name, seen, now)
    finally:
        os.unlink(f.name)


def rec(trip="oneway", direction="outbound", dep="2027-01-05", ret=None):
    return {"rec": {"airline": "KE", "trip": trip, "city": "밴쿠버", "cabin": "business",
                    "direction": direction, "dep_date": dep, "ret_date": ret}}


class DirectAlert(unittest.TestCase):
    def setUp(self):
        self.new, self.seen = run({}, "2026-12-27T13:58+09:00")

    def test_first_collection_is_baseline_only(self):
        self.assertEqual(self.new, [])
        self.assertEqual(len(self.seen["밴쿠버"]["seats"]["O"]), 30)

    def test_only_newly_opened_seat(self):
        new, st = run(self.seen, o=days(p=[*range(0, 60, 2), 7]))
        self.assertEqual(new, [("밴쿠버", "O", date(7), "18:15")])
        self.assertEqual(run(st, o=days(p=[*range(0, 60, 2), 7]))[0], [])   # 같은 수집을 또 읽어도 한 번만

    def test_economy_only_is_ignored_and_calendar_end_is_new(self):
        new, _ = run(self.seen, o=days(n=62, p=[*range(0, 60, 2), 60]))
        self.assertEqual([x[2] for x in new], [date(60)])

    def test_missing_days_do_not_alert_when_they_return(self):
        _, st = run(self.seen, "2026-12-28T07:00+09:00", o=days(skip=range(10, 20)))
        self.assertEqual(run(st)[0], [])
        _, st = run({}, "2026-12-27T13:58+09:00", o=days(skip=range(10, 20)))
        self.assertEqual(run(st)[0], [])

    def test_collapse_keeps_baseline(self):
        _, st = run(self.seen, "2026-12-28T07:00+09:00", o=days(p=[2]), i=days(p=[2]))
        self.assertEqual(st, self.seen)
        self.assertEqual(run(st)[0], [])

    def test_old_or_missing_file(self):
        self.assertEqual(run(self.seen, now=NOW + timedelta(days=5)), ([], self.seen))
        self.assertEqual(da.check("/nonexistent", self.seen, NOW), ([], self.seen))

    def test_not_sent_twice_across_sources(self):
        log = da.record({}, "direct", ["밴쿠버|O|2027-01-05"], NOW)
        later = NOW + timedelta(hours=6)
        alerts = [rec(), rec(direction="inbound"), rec("roundtrip", "roundtrip", ret="2027-01-20"),
                  rec("roundtrip", "roundtrip", dep="2027-01-06", ret="2027-01-20")]
        self.assertEqual(da.drop_sent_records(alerts, log, later), [alerts[1], alerts[3]])
        self.assertEqual(len(da.drop_sent_records(alerts, log, NOW + timedelta(hours=49))), 4)
        self.assertFalse(da.sent_elsewhere(log, "direct", "밴쿠버|O|2027-01-05", later))
        log = da.record({}, "zoom", ["밴쿠버|O|2027-01-05"], NOW)
        self.assertTrue(da.sent_elsewhere(log, "direct", "밴쿠버|O|2027-01-05", later))
        self.assertEqual(da.record(log, "", [], NOW + timedelta(hours=49)), {})


if __name__ == "__main__":
    unittest.main()
