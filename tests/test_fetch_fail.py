import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import main
from zoomwatch import guard, source

SITE = source.SiteError("https://x/data/index.json", 200, "403 Forbidden openresty")


class T(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = os.path.join(d.name, "f.json")
        for t in (mock.patch.object(main, "FETCH_FAIL_PATH", self.path),):
            t.start()
            self.addCleanup(t.stop)

    def go(self, err, send=None):
        with mock.patch.object(source, "collect", side_effect=err), \
             mock.patch.object(main.notify, "notify", side_effect=send) as n:
            return main.main(), n.call_count

    def test_status_from_page(self):
        self.assertEqual(SITE.status, 403)

    def test_once_silent_twice_tells_once(self):
        self.assertEqual(self.go(SITE), (0, 0))
        self.assertEqual(self.go(SITE), (0, 1))
        self.assertEqual(self.go(SITE), (0, 0))

    def test_undelivered_alert_is_a_failure_and_tried_again(self):
        self.go(SITE)
        self.assertEqual(self.go(SITE, RuntimeError("x")), (1, 1))
        self.assertEqual(self.go(SITE), (0, 1))

    def test_other_errors_still_fail(self):
        self.assertEqual(self.go(KeyError("columns")), (1, 0))
        self.assertFalse(os.path.exists(self.path))

    def test_success_resets(self):
        guard.save(self.path, {"count": 2, "notified": True})
        class Stop(BaseException):
            pass
        with mock.patch.object(source, "collect", return_value=([], {})), \
             mock.patch.object(main.board, "build_board_data", side_effect=Stop), \
             mock.patch.object(main, "vault", None):
            with self.assertRaises(Stop):
                main.main()
        self.assertEqual(guard.load(self.path, None), {"count": 0})


if __name__ == "__main__":
    unittest.main()
