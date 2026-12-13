"""把 pymini 源码打成单个 JSON，减少启动时的请求次数（手机上几十次 fetch 很慢）。"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "pymini")
OUT = os.path.join(ROOT, "android", "assets", "pymini_bundle.json")

bundle = {}
for folder, _dirs, files in os.walk(SRC):
    for name in files:
        if not name.endswith(".py"):
            continue
        full = os.path.join(folder, name)
        relative = "pymini/" + os.path.relpath(full, SRC).replace(os.sep, "/")
        with open(full, encoding="utf-8") as handle:
            bundle[relative] = handle.read()

with open(OUT, "w", encoding="utf-8") as handle:
    json.dump(bundle, handle, ensure_ascii=False)
print("bundle:", OUT, len(bundle), "files")
