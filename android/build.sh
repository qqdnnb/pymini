#!/bin/bash
# pymini 安卓 App 构建（不依赖 gradle：aapt2 + javac + d8 + zipalign + apksigner）
# 用法: ./build.sh [输出.apk]
set -euo pipefail

SDK=${ANDROID_SDK:-/usr/lib/android-sdk}
AJAR=$SDK/platforms/android-23/android.jar
BT=$SDK/build-tools/29.0.3
R8=${R8_JAR:-/root/.tools/android/r8-8.5.35.jar}
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)

# 源码打成单文件，减少启动请求
python3 "$ROOT/tools/pack_assets.py"
BUILD=$HERE/build
OUT=${1:-$HERE/pymini-android.apk}
ASSETS=$HERE/assets

[ -f "$AJAR" ] || { echo "缺少 android.jar: $AJAR"; exit 1; }
[ -f "$R8" ] || { echo "缺少 r8 jar: $R8"; exit 1; }
[ -f "$ASSETS/pyodide/pyodide.asm.wasm" ] || {
  echo "缺少 Pyodide 资源。先运行 android/fetch_assets.sh 下载。"; exit 1; }

echo "[1/6] 拷贝 pymini 源码到 assets"
rm -rf "$ASSETS/pymini"
mkdir -p "$ASSETS/pymini"
(cd "$ROOT" && find pymini -name '*.py' -not -path '*/__pycache__/*' -print) > "$BUILD.files" 2>/dev/null || true
mkdir -p "$BUILD"
while IFS= read -r file; do
  mkdir -p "$ASSETS/$(dirname "$file")"
  cp "$ROOT/$file" "$ASSETS/$file"
done < "$BUILD.files"

echo "[2/6] 生成资源清单 pymini_files.json"
python3 - "$ASSETS" <<'PY'
import json, os, sys
root = sys.argv[1]
files = []
for base, _dirs, names in os.walk(os.path.join(root, "pymini")):
    for name in sorted(names):
        if name.endswith(".py"):
            files.append(os.path.relpath(os.path.join(base, name), root).replace(os.sep, "/"))
files.sort()
with open(os.path.join(root, "pymini_files.json"), "w", encoding="utf-8") as handle:
    json.dump(files, handle, ensure_ascii=False, indent=1)
print("files:", len(files))
PY

echo "[3/6] javac"
rm -rf "$BUILD"
mkdir -p "$BUILD/classes" "$BUILD/dex"
javac --release 8 -encoding UTF-8 -nowarn -cp "$AJAR" -d "$BUILD/classes" \
  $(find "$HERE/src" -name '*.java')

echo "[4/6] d8"
java -cp "$R8" com.android.tools.r8.D8 --release --min-api 23 --lib "$AJAR" \
  --output "$BUILD/dex" $(find "$BUILD/classes" -name '*.class')

echo "[5/6] aapt2 编译资源并 link（含 assets）"
RES_ARG=()
if [ -d "$HERE/res" ]; then
  "$BT/aapt2" compile --dir "$HERE/res" -o "$BUILD/res.zip"
  RES_ARG=("$BUILD/res.zip")
fi
"$BT/aapt2" link -o "$BUILD/base.apk" -I "$AJAR" --manifest "$HERE/AndroidManifest.xml" \
  -A "$ASSETS" "${RES_ARG[@]}" --min-sdk-version 23 --target-sdk-version 33 \
  --version-code 40 --version-name "0.19.1"

cd "$BUILD"
cp base.apk unsigned.apk
zip -q -j unsigned.apk dex/classes.dex
"$BT/zipalign" -f -p 4 unsigned.apk aligned.apk

echo "[6/6] 签名"
# 固定发布密钥（pymini-release.keystore，口令 android，仅用于侧载升级，不要用于上架）
KS=${KEYSTORE:-$HERE/pymini-release.keystore}
KS_PASS=${KEYSTORE_PASS:-android}
KEY_ALIAS=${KEY_ALIAS:-pymini}
if [ ! -f "$KS" ]; then
  keytool -genkeypair -v -keystore "$KS" -storepass "$KS_PASS" -keypass "$KS_PASS" \
    -alias "$KEY_ALIAS" -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=pymini, O=pymini, C=CN" >/dev/null 2>&1
fi
"$BT/apksigner" sign --ks "$KS" --ks-pass "pass:$KS_PASS" --key-pass "pass:$KS_PASS" \
  --v1-signing-enabled true --v2-signing-enabled true --out "$OUT" aligned.apk
echo "OK -> $OUT"
