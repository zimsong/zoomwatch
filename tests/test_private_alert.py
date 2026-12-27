import os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from zoomwatch import trips_alert as T, vault

PRIV = {"flights": [
    {"date": "2030-03-01", "from": "인천", "to": "밴쿠버", "code": "W01-가", "people": [{"name": "갑", "seat": "1A"}]},
    {"date": "2030-03-20", "from": "밴쿠버", "to": "인천", "code": "W01-오", "people": [{"name": "갑", "seat": ""}, {"name": "을", "status": "waitlist"}]},
    {"date": "2030-03-20", "from": "밴쿠버", "to": "인천", "code": "W01-오", "people": [{"name": "병", "status": "waitlist"}, {"name": "을", "status": "waitlist"}]},
    {"date": "2030-05-01", "from": "인천", "to": "밴쿠버", "code": "W02-가", "people": []},
    {"date": "2029-01-01", "from": "인천", "to": "밴쿠버", "code": "W00-가", "people": []}]}


def bd(*seats, stale=None):
    return {"cities": [{"city": "밴쿠버", "seats": [list(x) for x in seats], **({"stale": stale} if stale else {})}]}


class PrivateAlertTest(unittest.TestCase):
    def setUp(self):
        self.pts = T.watch_points(PRIV, "2030-01-01")

    def test_points(self):   # 모두 확정된 구간과 지난 구간은 보지 않는다
        self.assertEqual(self.pts, [("밴쿠버", "I", "2030-03-20", "W01", ["을", "병"]), ("밴쿠버", "O", "2030-05-01", "W02", [])])

    def test_alert_once(self):
        b = bd(["2030-03-20", "I", "14:50", 1, "U"], ["2030-03-20", "I", "00:55", 0, "E"], ["2030-03-01", "O", "18:45", 1, "B"])
        a, st = T.check_private(self.pts, b, {})
        msg = T.format_private(a)
        self.assertEqual(len(a), 1); self.assertIn("좌석승급 14:50 출발", msg); self.assertIn("을, 병", msg)
        self.assertEqual(T.check_private(self.pts, b, st)[0], [])
        gone = T.check_private(self.pts, bd(), st)[1]
        self.assertEqual(len(T.check_private(self.pts, b, gone)[0]), 1)              # 사라졌다 다시 뜨면 다시 알린다
        self.assertEqual(T.check_private(self.pts, bd(stale="2030"), st), ([], st))   # 자료가 끊기면 판단하지 않는다

    def test_sealed_state(self):
        lock = vault.make_lock("시험용 파도 자전거 구름 라디오"); keys = (lock, vault.open_lock(lock, "시험용 파도 자전거 구름 라디오"))
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "s.json")
            self.assertTrue(vault.save_sealed(keys, p, {"밴쿠버|I|2030-03-20|U": True}))
            self.assertFalse(vault.save_sealed(keys, p, {"밴쿠버|I|2030-03-20|U": True}))
            with open(p) as f:
                self.assertNotIn("2030", f.read())
            self.assertEqual(vault.load_sealed(keys, p, {}), {"밴쿠버|I|2030-03-20|U": True})


if __name__ == "__main__":
    unittest.main()
