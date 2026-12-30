"""시험용 앱의 두 화면(보드, 대한항공 흉내)을 개발자 도구로 움직여 본다."""
import json, re, subprocess, time, urllib.request
import websocket
sh = lambda c: subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
P = "io.github.zimsong.watch"


def pages():
    pid = sh(f"adb shell pidof {P}"); sh(f"adb forward tcp:9333 localabstract:webview_devtools_remote_{pid}")
    try: return json.load(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=5))
    except Exception: return []


def js(port, code):
    t = next((p for p in pages() if f"localhost:{port}" in p["url"]), None)
    if not t: return None
    w = websocket.create_connection(t["webSocketDebuggerUrl"], timeout=10, suppress_origin=True)
    w.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {"expression": code, "returnByValue": True, "awaitPromise": True}}))
    while True:
        m = json.loads(w.recv())
        if m.get("id") == 1: w.close(); return m["result"].get("result", {}).get("value")


def until(what, port, code, sec):
    end = time.time() + sec
    while time.time() < end:
        v = js(port, code)
        if v: print("됨:", what, v if v is not True else ""); return v
        time.sleep(0.7)
    shot("fail"); raise SystemExit(f"안 됨: {what}")


def shot(n): sh(f"adb exec-out screencap -p > shots/{n}.png")
def finger(): sh("adb emu finger touch 1"); time.sleep(.6); sh("adb emu finger remove")


until("잠금 화면", 8000, "!document.querySelector('#lock').hidden&&!document.querySelector('#fingerOpt').disabled", 25)
js(8000, "document.querySelector('#pw').value='test-River-Bike-9';document.querySelector('#pwForm').requestSubmit();1"); time.sleep(3); finger()
until("지문 켜기", 8000, "!!localStorage.getItem('watch_finger')", 12)
until("보드 열림", 8000, "!!document.querySelector('#checkBtn')&&!document.querySelector('#checkBtn').hidden", 15); shot("2-board")
js(8000, "document.querySelector('#checkBtn').click();1")
until("로그인 화면", 8001, "!!document.querySelector('#f')", 20); shot("3-login")
js(8001, "document.querySelector('#f').requestSubmit();1"); time.sleep(9); shot("4-reading"); print("읽는 화면 너비", js(8001, "innerWidth"))
r = until("비교 결과", 8000, "location.hash==='#compare'&&!!document.querySelector('#cpNow .cprow')&&document.querySelector('#cpNow').innerText", 70); shot("5-result")
assert re.search("미지정 → 12J", r) and re.search("4건", r), "비교 결과가 다름"
until("대한항공 화면 닫힘", 8000, "true", 5); assert not any("8001" in p["url"] for p in pages()), "대한항공 화면이 남아 있음"
js(8000, "document.querySelector('#tab-target').click();1"); time.sleep(1); shot("6-trips")
for n in range(3):   # 가상 휴대폰의 구글 서비스가 스스로 갱신하면서 앱을 닫는 때가 있어 세 번까지 연다
    sh(f"adb shell am force-stop {P}"); sh(f"adb shell am start -W -n {P}/.MainActivity"); time.sleep(5); finger(); time.sleep(5)
    if js(8000, "document.querySelector('#bkList').innerText.includes('12J')"): print("됨: 지문으로 다시 열고 읽은 예약이 남아 있음"); break
else: raise SystemExit("안 됨: 지문으로 다시 열기")
shot("7-reopen")
print("모두 됨")
