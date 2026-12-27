import base64, contextlib, io, json, os, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import tell
from zoomwatch import vault

PW = "시험용 파도 자전거 구름 라디오"


class TellTest(unittest.TestCase):
    def run_it(self, **env):
        out, buf = [], io.StringIO()
        env = {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1", "BOARD_PASSWORD": "", **env}
        with mock.patch.dict(os.environ, env), mock.patch.object(tell.notify, "telegram_post", side_effect=lambda t, c, x: out.append(x)), contextlib.redirect_stdout(buf):
            rc = tell.main()
        return rc, out, buf.getvalue()

    def test_plain_and_unknown(self):
        self.assertEqual(self.run_it(KIND="login")[1], [tell.TEXT["login"]])
        self.assertEqual(self.run_it(KIND="이름을 넣은 글")[:2], (1, []))

    def test_sealed(self):
        lock = vault.make_lock(PW)
        sealed = base64.b64encode(json.dumps(vault.seal(lock, {"text": "홍길동 1/2 발권"})).encode()).decode()
        self.assertLess(len(sealed), 60000)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "lock.json")
            with open(p, "w") as f:
                json.dump(lock, f)
            with mock.patch.object(vault, "LOCK_PATH", p):
                rc, out, log = self.run_it(KIND="change", SEALED=sealed, BOARD_PASSWORD=PW)
                self.assertEqual((rc, out), (0, ["홍길동 1/2 발권"])); self.assertNotIn("홍길동", log)
                self.assertEqual(self.run_it(KIND="change", SEALED=sealed, BOARD_PASSWORD="틀린 비밀번호")[1], [tell.TEXT["change"]])


if __name__ == "__main__":
    unittest.main()
