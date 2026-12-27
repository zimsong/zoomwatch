import json, os, sys, tempfile, unittest
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import board, direct


def make(collected, days=30):
    def side():
        base = datetime(2027, 1, 1)
        return {(base + timedelta(days=i)).strftime("%Y-%m-%d"):
                [["KE071", "18:15", "EU" if i % 2 else "E"], ["KE075", "22:55", "EPU" if i % 3 == 0 else "E"]]
                for i in range(days)}
    return {"collected": collected, "routes": [{"code": "YVR", "city": "밴쿠버", "cont": "북미", "O": side(), "I": side()}]}


class DirectTest(unittest.TestCase):
    def run_overlay(self, d, now):
        bd = {"updated": "2026-12-27T08:00+09:00", "cities": [
            {"cont": "북미", "city": "밴쿠버", "seats": [["2027-01-02", "O", "01:10", 0, "B"]]},
            {"cont": "일본", "city": "도쿄", "seats": [["2027-01-02", "O", "09:00", 0, "B"]]}]}
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "direct.json")
            if d is not None:
                json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False)
            return bd, direct.overlay(bd, p, now=now)

    def test_applies_fresh(self):
        now = datetime(2026, 12, 27, 9, 0, tzinfo=board.KST)
        bd, applied = self.run_overlay(make("2026-12-27T03:10+09:00"), now)
        self.assertEqual(applied, ["밴쿠버"])
        van = [c for c in bd["cities"] if c["city"] == "밴쿠버"][0]
        self.assertIn(["2027-01-01", "O", "22:55", 0, "B"], van["seats"])   # P는 KE075만
        self.assertIn(["2027-01-01", "O", "22:55", 0, "U"], van["seats"])
        self.assertIn(["2027-01-02", "O", "18:15", 0, "U"], van["seats"])   # U는 KE071
        self.assertNotIn(["2027-01-02", "O", "01:10", 0, "B"], van["seats"])
        self.assertIn(["2027-01-02", "O", "18:15", 0, "E"], van["seats"])   # 일반석도 싣는다
        self.assertEqual(len([c for c in bd["cities"] if c["city"] == "도쿄"][0]["seats"]), 1)

    def test_skips_old_missing_thin(self):
        now = datetime(2026, 12, 30, 9, 0, tzinfo=board.KST)
        self.assertEqual(self.run_overlay(make("2026-12-27T03:10+09:00"), now)[1], [])
        self.assertEqual(self.run_overlay(None, now)[1], [])
        now2 = datetime(2026, 12, 27, 9, 0, tzinfo=board.KST)
        self.assertEqual(self.run_overlay(make("2026-12-27T03:10+09:00", days=5), now2)[1], [])


if __name__ == "__main__":
    unittest.main()
