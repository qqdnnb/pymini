"""节点 2 示例：变量、控制流、函数。"""

total = 0
for i in range(1, 6):
    total += i
print("1..5 求和 =", total)


def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)


print("fib(10) =", fib(10))

i = 0
while i < 3:
    print("while", i)
    i += 1
else:
    print("while 正常结束")


def describe(value, upper=False):
    if upper:
        return "大写开关打开：" + str(value)
    return str(value)


print(describe(3.5))
print(describe("abc", upper=True))
print("big" if total > 10 else "small")
