import json, os, sys, tempfile, unittest
from datetime import datetime
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import board, compare


def route():
    side = {f"2027-01-{d:02d}": [["KE071", "18:15", "EPU" if d % 2 else "EU"]] for d in range(1, 31)}
    return {"code": "YVR", "city": "밴쿠버", "cont": "북미", "O": side, "I": dict(side)}


def zoom_rows(skip_p=(), extra=()):
    rows = []
    for k in ("O", "I"):
        for d in range(1, 31):
            date = f"2027-01-{d:02d}"
            rows.append([date, k, "18:15", 0, "U"])
            if d % 2 and (date, k) not in skip_p:
                rows.append([date, k, "18:15", 0, "B"])
    return rows + [list(x) for x in extra]


class CompareTest(unittest.TestCase):
    def test_identical(self):
        r = compare.compare_city(zoom_rows(), route(), "2026-12-27")
        self.assertEqual(r["rate"], 1.0)
        self.assertEqual((r["only_direct"], r["only_zoom"]), ([], []))

    def test_differences_and_range(self):
        z = zoom_rows(skip_p={("2027-01-03", "O")}, extra=[["2027-01-04", "I", "14:00", 0, "B"]])
        r = compare.compare_city(z, route(), "2026-12-27")
        self.assertEqual(r["only_direct"], [["2027-01-03", "O", "B"]])
        self.assertEqual(r["only_zoom"], [["2027-01-04", "I", "B"]])
        self.assertLess(r["rate"], 1.0)
        self.assertEqual(r["by_tag"]["U"]["rate"], 1.0)
        # zoommytrip 이 더 먼 날짜까지 가지고 있어도 직접 수집 범위 밖은 세지 않는다
        z2 = zoom_rows(extra=[["2027-03-01", "O", "18:15", 0, "B"]])
        self.assertEqual(compare.compare_city(z2, route(), "2026-12-27")["rate"], 1.0)

    def test_run_and_log(self):
        now = datetime(2026, 12, 27, 9, 0, tzinfo=board.KST)
        built = {"updated": "2026-12-27T08:27+09:00", "cities": [{"cont": "북미", "city": "밴쿠버", "seats": zoom_rows()}]}
        with tempfile.TemporaryDirectory() as t:
            p, lg = os.path.join(t, "direct.json"), os.path.join(t, "s", "log.json")
            json.dump({"collected": "2026-12-27T08:50+09:00", "routes": [route()]}, open(p, "w", encoding="utf-8"))
            res = compare.run(built, p, now=now)
            self.assertEqual(res["cities"]["밴쿠버"]["rate"], 1.0)
            self.assertEqual(len(compare.log(res, lg)), 1)
            self.assertEqual(len(compare.log(res, lg)), 1)      # 같은 수집분은 한 줄만 남긴다
            self.assertIsNone(compare.run(built, os.path.join(t, "none.json"), now=now))


if __name__ == "__main__":
    unittest.main()
