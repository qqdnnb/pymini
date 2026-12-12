"""闭包与装饰器。"""
def memoize(fn):
    cache = {}

    def wrapper(value):
        if value in cache:
            return cache[value]
        result = fn(value)
        cache[value] = result
        return result

    return wrapper


@memoize
def fib(n):
    return n if n < 2 else fib(n - 1) + fib(n - 2)


print([fib(n) for n in range(10)])


def counter():
    total = 0

    def step(delta=1):
        nonlocal total
        total += delta
        return total

    return step


tick = counter()
print(tick(), tick(5), tick())
