#!/usr/bin/env bash
# 안드로이드 도구만으로 만든다(외부 라이브러리 없음). 결과: app/out/watch-unsigned.apk
set -euo pipefail
cd "$(dirname "$0")"; SDK="${ANDROID_HOME:?}"
BT="$SDK/build-tools/$(ls "$SDK/build-tools" | grep -E '^[0-9.]+$' | sort -V | tail -1)"
JAR="$SDK/platforms/$(ls "$SDK/platforms" | grep -E '^android-[0-9]+$' | sort -V | tail -1)/android.jar"
rm -rf out; mkdir -p out/classes
"$BT/aapt2" compile --dir res -o out/res.zip
"$BT/aapt2" link -o out/base.apk -I "$JAR" --manifest AndroidManifest.xml --min-sdk-version 26 --target-sdk-version 34 --version-code "${VERSION:-1}" --version-name "0.${VERSION:-1}" out/res.zip
javac -encoding UTF-8 -source 11 -target 11 -Xlint:-options -cp "$JAR" -d out/classes $(find src -name '*.java')
"$BT/d8" --release --min-api 26 --lib "$JAR" --output out $(find out/classes -name '*.class')
(cd out && zip -q base.apk classes.dex)
"$BT/zipalign" -f 4 out/base.apk out/watch-unsigned.apk
