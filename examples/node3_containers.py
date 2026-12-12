"""节点 3 示例：列表、字典、元组、集合、切片与常用内建。"""

scores = {"小明": 92, "小红": 88, "小刚": 95}
for name in scores:
    print(name, scores[name])

values = [5, 3, 8, 1]
print("原样", values)
print("排序", sorted(values))
print("倒序", values[::-1])
print("切片", values[1:3])
print("求和", sum(values), "最大", max(values), "最小", min(values))

pairs = [("a", 1), ("b", 2)]
for key, value in pairs:
    print(key, "->", value)

letters = {"a", "b", "c"}
print("集合", sorted(letters), len(letters))


def by_length(word):
    return len(word)


words = ["pear", "fig", "banana"]
print("按长度排序", sorted(words, key=by_length))

total = 0
for i, v in enumerate(values):
    total += i * v
print("加权和", total)
