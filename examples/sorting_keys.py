"""各种排序与 key 函数。"""

words = ["pear", "fig", "banana", "kiwi"]
print(sorted(words))
print(sorted(words, key=len))
print(sorted(words, key=lambda w: (-len(w), w)))
print(sorted(words, reverse=True))

people = [("ann", 30), ("bob", 25), ("carl", 40)]
print(sorted(people, key=lambda p: p[1]))
print(sorted(people, key=lambda p: p[0], reverse=True))

numbers = [5, 3, 8, 1]
print(sorted(numbers), sorted(numbers)[::-1])
print(min(numbers), max(numbers), sum(numbers) / len(numbers))
print(sorted({3, 1, 2}, reverse=True))
