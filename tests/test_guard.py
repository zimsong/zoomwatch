import copy
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from zoomwatch import guard, trips_alert  # noqa: E402


def bd(updated, **cities):
    return {"updated": updated + "+09:00", "cities": [
        {"cont": "북미", "city": c, "seats": seats} for c, seats in cities.items()]}


def seats(n, start=1):
    return [[f"2027-0{1 + i // 28}-{1 + i % 28:02d}", "O", "18:15", 1, "B"] for i in range(start, start + n)]


class Board(unittest.TestCase):
    prev = bd("2026-12-16T20:42", 밴쿠버=seats(60), 멜버른=seats(4))

    def test_total_outage_keeps_seats_and_marks_time(self):
        out = guard.protect_board(self.prev, bd("2026-12-17T00:35"), {"밴쿠버"})
        self.assertEqual(len(out["cities"]), 1)
        self.assertEqual(len(out["cities"][0]["seats"]), 60)
        self.assertEqual(out["cities"][0]["stale"], "2026-12-16T20:42+09:00")
        self.assertTrue(out["alert"]["all"])
        self.assertFalse(any(s[3] for s in out["cities"][0]["seats"]))

    def test_last_ok_survives_long_outage_and_past_dates_go(self):
        b = guard.protect_board(self.prev, bd("2026-12-17T00:35"), {"밴쿠버"})
        b = guard.protect_board(b, bd("2027-01-20T00:35"), {"밴쿠버"})
        self.assertEqual(b["cities"][0]["stale"], "2026-12-16T20:42+09:00")
        self.assertTrue(all(s[0] >= "2027-01-20" for s in b["cities"][0]["seats"]))

    def test_unwatched_city_released_after_limit(self):
        b = guard.protect_board(self.prev, bd("2026-12-17T00:35"))
        self.assertEqual(guard.protect_board(b, bd("2027-01-08T00:35"))["cities"], [])

    def test_normal_drop_and_recovery_are_not_flagged(self):
        out = guard.protect_board(self.prev, bd("2026-12-17T00:35", 밴쿠버=seats(25)), {"밴쿠버"})
        self.assertNotIn("alert", out)
        held = guard.protect_board(self.prev, bd("2026-12-17T00:35"), {"밴쿠버"})
        back = guard.protect_board(held, bd("2026-12-18T00:35", 밴쿠버=seats(58)), {"밴쿠버"})
        self.assertNotIn("alert", back)
        self.assertNotIn("stale", back["cities"][0])


class Messages(unittest.TestCase):
    def test_once_down_once_up(self):
        down = guard.protect_board(Board.prev, bd("2026-12-17T00:35"), {"밴쿠버"})
        up = bd("2026-12-18T00:35", 밴쿠버=seats(58))
        m1, st = guard.status_message(down, {"밴쿠버"}, {})
        m2, st = guard.status_message(down, {"밴쿠버"}, st)
        m3, st = guard.status_message(up, {"밴쿠버"}, st)
        m4, st = guard.status_message(up, {"밴쿠버"}, st)
        self.assertIn("자료 이상", m1)
        self.assertLessEqual(len(m1), 200)  # 카카오 글자 수 제한
        self.assertIn("복구", m3)
        self.assertEqual((m2, m4), (None, None))


class Snapshot(unittest.TestCase):
    def test_held_group_does_not_become_new(self):
        prev = {f"KE|oneway|밴쿠버|business|outbound|2027-01-{d:02d}||18:15|": ["O", None] for d in range(1, 32)}
        snap, held = guard.protect_snapshot(prev, {}, "2026-12-17")
        self.assertEqual(snap, prev)
        self.assertEqual(held, [("KE", "oneway", "밴쿠버")])
        self.assertEqual(guard.protect_snapshot(prev, prev, "2026-12-17")[1], [])


class Trips(unittest.TestCase):
    def test_stale_city_waits_for_recovery(self):
        path = os.path.join(tempfile.mkdtemp(), "seen.json")
        with open(path, "w") as f:
            json.dump({"밴쿠버|O|2027-01-05": True}, f)
        trips = [{"city": "밴쿠버", "out": "2027-01-05", "in": None},
                 {"city": "밴쿠버", "out": "2027-01-06", "in": None}]
        b = bd("2026-12-17T00:35", 밴쿠버=seats(60))
        held = copy.deepcopy(b)
        held["cities"][0]["stale"] = "x"
        self.assertEqual(trips_alert.check(trips, held, path)[0], [])
        self.assertEqual(trips_alert.check(trips, b, path)[0], [("밴쿠버", "O", "2027-01-06")])


if __name__ == "__main__":
    unittest.main()
