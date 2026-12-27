import contextlib
import io
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools import telegram_check as tc

TOKEN = "123:SECRET"


def run(env, updates=(), post=None):
    buf = io.StringIO()
    with mock.patch.dict(os.environ, env, clear=True), \
            mock.patch.object(tc, "get_updates", return_value=list(updates)), \
            mock.patch.object(tc, "bot_mark", return_value="abc"), \
            mock.patch.object(tc.notify, "_post_form", side_effect=post) as p, \
            contextlib.redirect_stdout(buf):
        code = tc.main()
    return code, p, buf.getvalue()


class TelegramCheck(unittest.TestCase):
    def test_no_token(self):
        code, p, _ = run({})
        self.assertEqual((code, p.call_count), (1, 0))

    def test_sends_each_room_its_own_number_once(self):
        ups = [{"message": {"chat": {"id": 7, "type": "private"}}},
               {"message": {"chat": {"id": 7, "type": "private"}}},
               {"my_chat_member": {"chat": {"id": -5, "type": "group"}}},
               {"channel_post": {"chat": {"id": 9, "type": "channel"}}}]
        code, p, out = run({"TELEGRAM_BOT_TOKEN": TOKEN}, ups)
        self.assertEqual([c.args[1]["chat_id"] for c in p.call_args_list], ["7", "-5"])
        self.assertEqual(code, 0)
        self.assertNotIn("-5", out)
        self.assertNotIn(TOKEN, out)

    def test_test_message_goes_to_saved_room(self):
        code, p, _ = run({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "7"})
        self.assertEqual((code, p.call_count, p.call_args.args[1]["chat_id"]), (0, 1, "7"))

    def test_wrong_value_in_room_box_never_leaves(self):
        code, p, out = run({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "NotARoom99"})
        self.assertEqual((code, p.call_count), (1, 0))
        self.assertNotIn("NotARoom99", out)

    def test_error_does_not_print_token(self):
        err = urllib.error.HTTPError(f"https://x/bot{TOKEN}/y", 401, "no", {}, None)
        code, _, out = run({"TELEGRAM_BOT_TOKEN": TOKEN, "TELEGRAM_CHAT_ID": "7"}, post=err)
        self.assertEqual(code, 1)
        self.assertNotIn(TOKEN, out)


if __name__ == "__main__":
    unittest.main()
