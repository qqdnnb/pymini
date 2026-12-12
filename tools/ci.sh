#!/bin/bash
# 一键 CI：冒烟、单元/差分测试、示例与语料对照、可选基准与 APK 静态校验。
# 用法： ./tools/ci.sh            （默认跳过 APK 构建）
#        BUILD_APK=1 ./tools/ci.sh（有 Android SDK 时顺便打包并验签）
#        BENCH=1 ./tools/ci.sh    （额外跑基准）
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
cd "$ROOT"
PM="./pm"

step() { printf '\n==> %s\n' "$1"; }

step "1/6 冒烟"
$PM -c 'print(1 + 2 * 3)'

step "2/6 Python 测试（单元 + 差分 + 语料 + 前端）"
python3 -m unittest discover -s tests

step "3/6 示例脚本 vs python3"
fail=0
for file in examples/*.py; do
  $PM "$file" > /tmp/pymini_ci_mine.txt 2>&1 || true
  python3 "$file" > /tmp/pymini_ci_theirs.txt 2>&1 || true
  if ! diff -q /tmp/pymini_ci_mine.txt /tmp/pymini_ci_theirs.txt >/dev/null; then
    echo "DIFF: $file"; fail=1
  fi
done
[ "$fail" = 0 ] && echo "示例全部一致"

step "4/6 语料 vs python3"
fail=0
for file in tests/corpus/*.py; do
  $PM "$file" > /tmp/pymini_ci_mine.txt 2>&1 || true
  python3 "$file" > /tmp/pymini_ci_theirs.txt 2>&1 || true
  if ! diff -q /tmp/pymini_ci_mine.txt /tmp/pymini_ci_theirs.txt >/dev/null; then
    echo "DIFF: $file"; fail=1
  fi
done
[ "$fail" = 0 ] && echo "语料全部一致"

step "5/6 基准（BENCH=1 时执行）"
if [ "${BENCH:-0}" = "1" ]; then
  python3 tools/bench.py
else
  echo "跳过（BENCH=1 开启）"
fi

step "6/6 APK 构建与验签（BUILD_APK=1 且资源齐全时执行）"
if [ "${BUILD_APK:-0}" = "1" ] && [ -f android/build.sh ] && [ -x "$(command -v javac)" ]; then
  ( cd android && ./build.sh )
  if [ -x /usr/lib/android-sdk/build-tools/29.0.3/apksigner ]; then
    /usr/lib/android-sdk/build-tools/29.0.3/apksigner verify android/pymini-android.apk
    echo "APK 验签通过"
  fi
else
  echo "跳过（需要 BUILD_APK=1 与 Android SDK）"
fi

step "CI 完成"
