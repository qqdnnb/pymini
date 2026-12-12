"""节点 6 示例：生成器、推导式、f-string、lambda。"""


def fib():
    a, b = 0, 1
    while True:
        yield a
        a, b = b, a + b


g = fib()
first = [next(g) for _ in range(8)]
print(f"前 8 个斐波那契数：{first}")

squares = [n * n for n in range(6)]
print(f"平方：{squares}")
print(f"只留奇数：{[n for n in range(10) if n % 2]}")

word = "pymini"
counts = {ch: word.count(ch) for ch in sorted({c for c in word})}
print("字母统计：", counts)

double = lambda x: x * 2
print(f"lambda：{list(map(double, [1, 2, 3]))}")

total = sum(n for n in range(101))
print(f"1 到 100 求和 = {total}")


def take(iterable, n):
    result = []
    for i, value in enumerate(iterable):
        if i >= n:
            break
        result.append(value)
    return result


print("生成器转列表：", take(fib(), 5))
print(f"格式：{3.14159:.2f} / {42:04d} / {'右对齐':>6}|")
