import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import direct_alert, logic, notify


def rec(trip, direction, dep, tm, ret=None, city="밴쿠버"):
    return {"airline": "KE", "trip": trip, "city": city, "continent": "north_america", "cabin": "business", "direction": direction,
            "dep_date": dep, "ret_date": ret, "dep_time": tm, "ret_time": "14:00" if ret else None,
            "seat_out": "O", "seat_ret": "O" if ret else None}


class Message(unittest.TestCase):
    def test_roundtrip_is_collected_but_not_alerted(self):
        watches = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "watchlist.json"), encoding="utf-8"))["watches"]
        recs = [rec("roundtrip", "roundtrip", "2027-02-05", "18:15", f"2027-02-{d}") for d in range(12, 28)]
        recs += [rec("oneway", "inbound", "2027-02-13", "14:00"), rec("oneway", "outbound", "2027-02-05", "18:15")]
        alerts, snap = logic.run(watches, recs, {"x": ["O", None]})
        self.assertEqual([a["rec"]["trip"] for a in alerts], ["oneway", "oneway"])
        self.assertEqual(len(snap), 18)

    def test_all_oneway_dates_in_order(self):
        rows = [("oneway", "outbound", f"2027-0{m}-{d:02d}", t) for m in (3, 2) for d in range(28, 0, -1) for t in ("22:55", "18:15")]
        msg = notify.format_alerts([{"reason": "new", "rec": rec(*r)} for r in rows + [("oneway", "inbound", "2027-01-01", "14:00")]])
        lines = msg.split("\n")
        self.assertEqual(lines[:4], ["[마일리지 좌석 113건] 줌마이트립 기준", "", "🆕 밴쿠버 프레스티지 가는편", "2027-02-01(월) 18:15, 22:55"])
        self.assertEqual(lines[-2:], ["🆕 밴쿠버 프레스티지 오는편", "2027-01-01(금) 14:00"])
        self.assertNotIn("외", msg)
        self.assertLess(len(msg), 4096)

    def test_direct_uses_same_form_and_empty_is_none(self):
        self.assertEqual(direct_alert.format_msg([("밴쿠버", "O", "2027-01-10", "22:55")]),
                         "[마일리지 좌석 1건] 대한항공 조회 기준\n\n🆕 밴쿠버 프레스티지 가는편\n2027-01-10(일) 22:55")
        self.assertIsNone(direct_alert.format_msg([]))
        self.assertIsNone(notify.format_alerts([]))

    def test_very_long_list_is_cut_with_note(self):
        import datetime as d
        rows = [("밴쿠버", k, str(d.date(2027, 1, 1) + d.timedelta(i)), "18:15, 22:55", "프레스티지") for k in "OI" for i in range(300)]
        msg = notify.format_seats(rows, "줌마이트립")
        self.assertLess(len(msg), 4096)
        self.assertIn("…외 200일", msg)
        self.assertIn("…외 300일", msg)


if __name__ == "__main__":
    unittest.main()
