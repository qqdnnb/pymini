"""JSON 往返 + 分数统计。"""
import json

data = {"name": "pymini", "ok": True, "scores": [1, 2, 3], "meta": {"x": None}}
text = json.dumps(data, sort_keys=True)
print(text)
back = json.loads(text)
print(back["name"], back["scores"], back["meta"]["x"])
print(sum(back["scores"]), len(back["scores"]))
