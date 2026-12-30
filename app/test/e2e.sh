#!/usr/bin/env bash
# 가상 휴대폰에서 처음부터 끝까지 해 본다. 1) 진짜 보드 주소의 앱이 켜지는지 2) 시험용 주소로 바꾼 앱에서 비밀번호 → 지문 → 더블체크 → 로그인 → 읽기 → 비교(e2e.py)
set -uo pipefail
mkdir -p shots; P=io.github.zimsong.watch
BT="$ANDROID_HOME/build-tools/$(ls $ANDROID_HOME/build-tools | grep -E '^[0-9.]+$' | sort -V | tail -1)"
sign(){ "$BT/apksigner" sign --ks /tmp/t.p12 --ks-pass pass:testtest --out "$2" "$1" 2>/dev/null; }
xy(){ adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml | python3 -c "
import re,sys
for n in re.findall(r'<node [^>]*>',sys.stdin.read()):
    if re.search(sys.argv[1],re.search(r' text=\"([^\"]*)\"',n).group(1)):
        a=list(map(int,re.search(r'bounds=\"\[(\d+),(\d+)\]\[(\d+),(\d+)\]',n).groups())); print((a[0]+a[2])//2,(a[1]+a[3])//2); break" "$1"; }
keytool -genkeypair -keystore /tmp/t.p12 -storepass testtest -alias t -keyalg RSA -dname CN=test -validity 30 2>/dev/null
sign app/out/watch-unsigned.apk /tmp/real.apk; sign /tmp/mock/app/out/watch-unsigned.apk /tmp/mock.apk
python3 app/test/serve.py >/dev/null 2>&1 & sleep 2; adb reverse tcp:8000 tcp:8000; adb reverse tcp:8001 tcp:8001; adb logcat -c
adb install --no-incremental /tmp/real.apk; adb shell am start -W -n $P/.MainActivity; sleep 8; adb exec-out screencap -p > shots/1-real.png
adb shell locksettings set-pin 1111; adb shell am start -a android.settings.FINGERPRINT_ENROLL >/dev/null; sleep 2; adb shell input text 1111; adb shell input keyevent 66; sleep 2
for i in 1 2 3 4; do c=$(xy '(?i)^(more|i agree|agree|next|start|continue)$'); [ -n "$c" ] && adb shell input tap $c || break; sleep 1; done
for i in $(seq 1 8); do adb emu finger touch 1 >/dev/null; sleep 0.6; adb emu finger remove >/dev/null; sleep 0.4; done; c=$(xy '(?i)^done$'); [ -n "$c" ] && adb shell input tap $c
adb install -r --no-incremental /tmp/mock.apk; adb shell am start -W -n $P/.MainActivity; timeout 150 python3 app/test/e2e.py; r=$?
sort /tmp/mock.log | uniq -c > shots/mock.txt; cat shots/mock.txt
adb logcat -d | grep -E "FATAL|AndroidRuntime.*(Exception|at )|zimsong.watch.*(died|crash|killed)|Killing.*zimsong|RenderProcess|chromium.*CONSOLE" | cut -c1-300 | tail -40 > shots/log.txt; cat shots/log.txt
grep -q "FATAL" shots/log.txt && r=1
exit $r
