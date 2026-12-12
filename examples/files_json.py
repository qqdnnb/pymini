"""文件读写与 JSON 序列化。"""

import json
import os

path = os.path.join("examples", "_files_json_demo.json")
data = {
    "名字": "pymini",
    "版本": 1,
    "功能": ["语法", "类", "生成器"],
    "稳定": True,
}

with open(path, "w") as handle:
    json.dump(data, handle, ensure_ascii=False, indent=2)

with open(path) as handle:
    loaded = json.load(handle)

print(loaded["名字"], loaded["版本"], loaded["功能"])
print(len(json.dumps(loaded, sort_keys=True)))

with open(path) as handle:
    print(handle.read().count("\n") > 0)

os.remove(path)
print("已清理", os.path.exists(path))
