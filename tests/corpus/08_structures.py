"""容器综合：列表/字典/集合/切片/解包。"""
data = [5, 3, 8, 1, 9]
print(sorted(data), sorted(data, reverse=True))
print(data[1:4], data[::-1], data[::2])
head, *middle, tail = data
print(head, middle, tail)
mapping = {value: value * value for value in data}
print(sorted(mapping.items()))
print(sorted({value % 3 for value in data}))
counts = dict.fromkeys(["a", "b"], 0) if False else {"a": 0}
print(counts, list(zip(data, sorted(data))))
