"""字典与集合的常用操作。"""

ages = {"ann": 30, "bob": 25}
ages["carl"] = 40
print(ages)
print(sorted(ages), sorted(ages.items()), len(ages))
print(ages.get("ann"), ages.get("zoe", -1), "bob" in ages)
print(list(ages.keys()), sorted(ages.values()))

for name, age in sorted(ages.items()):
    print(name, age)

del ages["bob"]
print(sorted(ages.items()))

nums = {1, 2, 3}
nums.add(4)
nums.discard(2)
print(sorted(nums), 3 in nums, len(nums))
print(sorted({1, 2} | {2, 3}), sorted({1, 2} & {2, 3}), sorted({1, 2} - {2}))

squares = {n: n * n for n in range(4)}
print(sorted(squares.items()))
