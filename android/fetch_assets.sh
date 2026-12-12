#!/bin/bash
# 下载/放置 APK 需要的 Pyodide 与 CodeMirror 资源（不提交进仓库，避免仓库过大）
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ASSETS=$HERE/assets
PYODIDE_VER=${PYODIDE_VER:-0.26.4}
CM_VER=${CM_VER:-5.65.16}
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

echo "下载 Pyodide $PYODIDE_VER"
python3 - "$TMP/pyodide.tgz" "$PYODIDE_VER" <<'PY'
import sys, urllib.request
target, version = sys.argv[1], sys.argv[2]
url = f"https://registry.npmmirror.com/pyodide/-/pyodide-{version}.tgz"
req = urllib.request.Request(url, headers={"User-Agent": "pymini-android"})
with urllib.request.urlopen(req, timeout=300) as resp, open(target, "wb") as handle:
    handle.write(resp.read())
PY
mkdir -p "$TMP/pyodide" && tar xzf "$TMP/pyodide.tgz" -C "$TMP/pyodide" --strip-components=1
mkdir -p "$ASSETS/pyodide"
cp "$TMP/pyodide"/{pyodide.js,pyodide.asm.js,pyodide.asm.wasm,python_stdlib.zip,pyodide-lock.json} "$ASSETS/pyodide/"

echo "下载 CodeMirror $CM_VER"
python3 - "$TMP/codemirror.tgz" "$CM_VER" <<'PY'
import sys, urllib.request
target, version = sys.argv[1], sys.argv[2]
url = f"https://registry.npmmirror.com/codemirror/-/codemirror-{version}.tgz"
req = urllib.request.Request(url, headers={"User-Agent": "pymini-android"})
with urllib.request.urlopen(req, timeout=300) as resp, open(target, "wb") as handle:
    handle.write(resp.read())
PY
mkdir -p "$TMP/cm" && tar xzf "$TMP/codemirror.tgz" -C "$TMP/cm" --strip-components=1
mkdir -p "$ASSETS/codemirror/theme"
cp "$TMP/cm/lib/codemirror.js" "$TMP/cm/lib/codemirror.css" "$ASSETS/codemirror/"
cp "$TMP/cm/theme/dracula.css" "$TMP/cm/theme/material-darker.css" "$ASSETS/codemirror/theme/"
cp "$TMP/cm/mode/python/python.js" "$ASSETS/codemirror/mode/python.js"
for addon in edit/matchbrackets edit/closebrackets selection/active-line \
             fold/foldcode fold/foldgutter lint/lint hint/show-hint \
             dialog/dialog search/search search/searchcursor; do
  base=$(basename "$addon")
  cp "$TMP/cm/addon/$addon.js" "$ASSETS/codemirror/cm_$base.js"
done
for css in fold/foldgutter lint/lint hint/show-hint dialog/dialog; do
  base=$(basename "$css")
  cp "$TMP/cm/addon/$css.css" "$ASSETS/codemirror/cm_$base.css"
done
echo "下载 JetBrains Mono 字体"
python3 - "$TMP/font.tgz" <<'PY2'
import sys, urllib.request
url = "https://registry.npmmirror.com/@fontsource/jetbrains-mono/-/jetbrains-mono-5.0.20.tgz"
req = urllib.request.Request(url, headers={"User-Agent": "pymini-android"})
with urllib.request.urlopen(req, timeout=300) as resp, open(sys.argv[1], "wb") as handle:
    handle.write(resp.read())
PY2
mkdir -p "$TMP/font" "$ASSETS/fonts"
tar xzf "$TMP/font.tgz" -C "$TMP/font" --strip-components=1
for f in "$TMP/font/files/jetbrains-mono-latin-400-normal.woff2" \
         "$TMP/font/files/jetbrains-mono-latin-700-normal.woff2"; do
  [ -f "$f" ] && cp "$f" "$ASSETS/fonts/"
done
echo "OK"
