#!/bin/bash
# 在真机上安装并截图（给 README 用）。需要 adb 与已连接的设备。
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
APK=${1:-$ROOT/android/pymini-android.apk}
OUT=${2:-$ROOT/docs/screenshots}

command -v adb >/dev/null || { echo "需要 adb"; exit 1; }
mkdir -p "$OUT"
adb install -r "$APK"
adb shell am start -n dev.pymini.app/.MainActivity
sleep 6
adb exec-out screencap -p > "$OUT/app-main.png"
echo "已保存 $OUT/app-main.png"
