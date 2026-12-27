import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import daily_new


def bd(*rows):
    return {"cities": [{"city": "밴쿠버", "seats": [list(r) for r in rows]}]}


class DailyNewTest(unittest.TestCase):
    def test_new_seat_marked_but_new_type_is_not(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "s.json")
            json.dump({"date": "2000-01-01", "baseline": [], "last": ["밴쿠버|O|2027-01-02|B"]}, open(p, "w", encoding="utf-8"))
            b = bd(["2027-01-02", "O", "18:15", 0, "B"], ["2027-01-03", "O", "18:15", 0, "B"],
                   ["2027-01-02", "O", "18:15", 0, "E"], ["2027-01-03", "O", "18:15", 0, "E"])
            r = daily_new.mark_new(b, p)
            flags = {(s[0], s[4]): s[3] for s in b["cities"][0]["seats"]}
            self.assertEqual(flags[("2027-01-03", "B")], 1)      # 어제 없던 프레스티지 좌석 → 신규
            self.assertEqual(flags[("2027-01-02", "B")], 0)
            self.assertEqual(flags[("2027-01-02", "E")], 0)      # 어제는 E 자료 자체가 없었다 → 신규 아님
            self.assertEqual(r["new"], 1)


if __name__ == "__main__":
    unittest.main()
