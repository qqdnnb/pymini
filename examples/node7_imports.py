"""节点 7 示例：import、标准库、文件读写。"""

import math
import os
import json
import itertools
import functools
from collections import Counter

print("圆周率", round(math.pi, 4), "开方", math.sqrt(144))
print("平方和", sum(x * x for x in range(5)))

words = "the quick brown fox jumps over the lazy dog the end".split()
counts = Counter(words)
print("出现最多的词", counts.most_common(2))
print("单词数", len(words))

data = {"name": "pymini", "version": 1, "tags": ["python", "interpreter"]}
text = json.dumps(data, sort_keys=True)
print("JSON", text)
print("回读", json.loads(text)["tags"])

print("切片迭代", list(itertools.islice(itertools.count(1), 5)))
print("累乘", functools.reduce(lambda a, b: a * b, [1, 2, 3, 4]))

path = os.path.join("examples", "_node7_demo.txt")
with open(path, "w") as f:
    f.write("第一行\n")
    f.write("第二行\n")

with open(path) as f:
    lines = f.read().splitlines()
print("写进去又读回来：", lines)
os.remove(path)
print("文件已删除", os.path.exists(path))
