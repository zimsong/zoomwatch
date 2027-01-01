import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from zoomwatch import source


class R:
    def __init__(self, status, body):
        self.status, self.body = status, body

    def text(self):
        return self.body


def session(answers):
    """answers: 한 번 읽을 때마다 돌려줄 (번호, 본문)"""
    state = {"i": 0}
    ctx, page = mock.Mock(), mock.Mock()
    ctx.request.get.side_effect = lambda *a, **k: R(*answers[min(state["i"], len(answers) - 1)])

    def goto(*a, **k):
        r = R(*answers[min(state["i"], len(answers) - 1)])
        page.query_selector.return_value = None
        page.evaluate.return_value = r.body
        state["i"] += 1
        return r
    page.goto.side_effect = goto
    return (None, None, ctx, page), page


class T(unittest.TestCase):
    def run_it(self, answers):
        s, page = session(answers)
        with mock.patch.object(source, "_browser_session", return_value=s), mock.patch("time.sleep") as sl:
            try:
                return source._browser_get_json("https://x/data/index.json"), page, sl
            except source.SiteError as e:
                return e, page, sl

    def test_recovers_after_5xx(self):
        out, page, sl = self.run_it([(502, "502 Bad Gateway"), (200, '{"a": 1}')])
        self.assertEqual(out, {"a": 1})
        self.assertIn(mock.call(20), sl.call_args_list)

    def test_refusal_is_not_retried(self):
        out, page, sl = self.run_it([(403, "403 Forbidden")])
        self.assertEqual(out.status, 403)
        self.assertEqual(page.goto.call_count, 1)

    def test_5xx_gives_up(self):
        out, page, sl = self.run_it([(503, "503 Service Unavailable")])
        self.assertEqual(out.status, 503)
        self.assertEqual(page.goto.call_count, 3)
        self.assertIn("503", str(out))


if __name__ == "__main__":
    unittest.main()
