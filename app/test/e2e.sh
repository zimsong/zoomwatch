#!/usr/bin/env bash
# 가상 휴대폰에서 처음부터 끝까지 해 본다. 1) 진짜 보드 주소의 앱이 켜지는지 2) 시험용 주소로 바꾼 앱에서 비밀번호 → 더블체크 → 로그인 → 읽기 → 비교
set -uo pipefail
mkdir -p shots; P=io.github.zimsong.watch
BT="$ANDROID_HOME/build-tools/$(ls $ANDROID_HOME/build-tools | grep -E '^[0-9.]+$' | sort -V | tail -1)"
sign(){ "$BT/apksigner" sign --ks /tmp/t.p12 --ks-pass pass:testtest --out "$2" "$1" 2>/dev/null; }
shot(){ adb exec-out screencap -p > "shots/$1.png"; }
xml(){ adb shell uiautomator dump /sdcard/u.xml >/dev/null 2>&1; adb shell cat /sdcard/u.xml; }
find_xy(){ python3 -c "
import re,sys
for n in re.findall(r'<node [^>]*>',sys.stdin.read()):
    t=re.search(r' text=\"([^\"]*)\"',n).group(1); d=re.search(r'content-desc=\"([^\"]*)\"',n).group(1); c=re.search(r'class=\"([^\"]*)\"',n).group(1)
    if re.search(sys.argv[1],t) or re.search(sys.argv[1],d) or (sys.argv[1]=='EDIT' and c.endswith('EditText')):
        a=list(map(int,re.search(r'bounds=\"\[(\d+),(\d+)\]\[(\d+),(\d+)\]',n).groups()))
        if a[2]>a[0] and a[3]>a[1]: print((a[0]+a[2])//2,(a[1]+a[3])//2); break" "$1"; }
tap(){ for i in $(seq 1 ${2:-10}); do xy=$(xml | find_xy "$1"); [ -n "$xy" ] && { adb shell input tap $xy; echo "눌렀음: $1"; return 0; }; sleep 1; done; echo "못 찾음: $1"; return 1; }
wait_for(){ for i in $(seq 1 ${2:-20}); do xml | grep -qE "$1" && { echo "보임: $1"; return 0; }; sleep 1; done; echo "안 보임: $1"; return 1; }
keytool -genkeypair -keystore /tmp/t.p12 -storepass testtest -alias t -keyalg RSA -dname CN=test -validity 30 2>/dev/null
sign app/out/watch-unsigned.apk /tmp/real.apk; sign /tmp/mock/app/out/watch-unsigned.apk /tmp/mock.apk
python3 app/test/serve.py & sleep 2; adb reverse tcp:8000 tcp:8000; adb reverse tcp:8001 tcp:8001
adb logcat -c; bad=0
adb install /tmp/real.apk; adb shell am start -W -n $P/.MainActivity; wait_for "왓치 열기" 40 || bad=1; shot 1-real
# 지문 등록(가상 휴대폰). 안 되면 비밀번호로만 시험한다
adb shell locksettings set-pin 1111; adb shell am start -a android.settings.FINGERPRINT_ENROLL >/dev/null; sleep 2
adb shell input text 1111; adb shell input keyevent 66; sleep 2
for i in $(seq 1 8); do xy=$(xml | find_xy '(?i)^(more|i agree|agree|next|start|continue)$'); [ -n "$xy" ] && adb shell input tap $xy; sleep 1; done
for i in $(seq 1 8); do adb emu finger touch 1; sleep 0.7; adb emu finger remove; sleep 0.5; done; shot 2-enroll; tap '(?i)^done$' 4
adb install -r /tmp/mock.apk; adb shell am start -W -n $P/.MainActivity; wait_for "왓치 열기" 40 || bad=1; sleep 1; shot 3-lock
tap EDIT; adb shell input text "test-River-Bike-9"; adb shell input keyevent 66; sleep 3; shot 4-finger; adb emu finger touch 1; sleep 0.5; adb emu finger remove
wait_for "더블체크" 25 || bad=1; sleep 2; shot 5-board
tap "^더블체크$" || bad=1; wait_for "로그인하기" 25 || bad=1; shot 6-login
tap "로그인하기"; sleep 7; shot 7-reading; wait_for "마지막 확인" 90 || bad=1; sleep 2; shot 8-result
xml | grep -oE 'text="[^"]{2,60}"' | sort -u | grep -E "좌석 변경|새 예약|대기|예약 |12J" > shots/result.txt; cat shots/result.txt
grep -q "12J" shots/result.txt || bad=1
adb shell am force-stop $P; adb shell am start -W -n $P/.MainActivity; sleep 5; shot 9-reopen; adb emu finger touch 1; sleep 0.5; adb emu finger remove; sleep 5; shot 10-reopened
sort /tmp/mock.log | uniq -c > shots/mock.txt; cat shots/mock.txt
adb logcat -d | grep -E "FATAL|AndroidRuntime.*(Exception|at )|chromium.*CONSOLE" | cut -c1-300 | tail -40 > shots/log.txt; cat shots/log.txt
grep -q "FATAL" shots/log.txt && bad=1
exit $bad
