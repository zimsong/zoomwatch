"""시험용: 8000 = 왓치 보드 사본(지어낸 예약, 시험 비밀번호), 8001 = 대한항공 흉내 화면."""
import http.server, json, os, shutil, sys, threading
sys.path.insert(0, os.getcwd())
from zoomwatch import vault
D = "/tmp/site/zoomwatch"
shutil.rmtree("/tmp/site", ignore_errors=True); shutil.copytree("docs", D)
s = open(D + "/check.js", encoding="utf-8").read().replace("https://www.koreanair.com", "http://localhost:8001"); open(D + "/check.js", "w", encoding="utf-8").write(s)
f = lambda code, date, fl, a, b, dep, arr, arrd, people: {"code": code, "date": date, "flight": fl, "from": a, "to": b, "dep": dep, "arr": arr, "arrDate": arrd, "people": people}
P, U = "프레스티지(보너스)", "프레스티지(마일리지 승급)"
fl = [f("W01-오", "2027-04-23", "KE072", "밴쿠버", "인천", "14:30", "17:50", "2027-04-24", [{"name": "홍길동", "cls": P, "seat": ""}]),
      f("W02-오", "2027-07-18", "KE076", "밴쿠버", "인천", "00:55", "04:25", "2027-07-19", [{"name": "성춘향", "cls": P, "status": "waitlist"}])]
priv = {"v": 1, "checked": "시험", "checked_at": "2026-12-27T14:40:00-07:00", "flights": fl, "names": {"HONGGILDONG": "홍길동", "KIMCHUNHYANG": "성춘향", "HONGDONGSAENG": "홍동생"},
        "trips": [{"code": "W01", "city": "밴쿠버", "out": None, "in": "2027-04-23"}, {"code": "W02", "city": "밴쿠버", "out": None, "in": "2027-07-18"}]}
lock = vault.make_lock("test-River-Bike-9", 100000)
json.dump(lock, open(D + "/lock.json", "w")); json.dump(vault.seal(lock, priv), open(D + "/private.enc.json", "w"))


class Board(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a): super().__init__(*a, directory="/tmp/site")
    def log_message(self, *a): pass


class Mock(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith("/beat"):
            open("/tmp/mock.log", "a").write(self.path + "\n"); self.send_response(204); self.end_headers(); return
        b = open("app/test/mock.html", "rb").read(); self.send_response(200); self.send_header("content-type", "text/html; charset=utf-8"); self.send_header("content-length", str(len(b))); self.end_headers(); self.wfile.write(b)


S = http.server.ThreadingHTTPServer
threading.Thread(target=S(("127.0.0.1", 8001), Mock).serve_forever, daemon=True).start()
S(("127.0.0.1", 8000), Board).serve_forever()
