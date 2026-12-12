"""装饰器与闭包。"""


def memoize(fn):
    cache = {}

    def wrapper(*args):
        if args in cache:
            return cache[args]
        value = fn(*args)
        cache[args] = value
        return value

    return wrapper


@memoize
def square(n):
    return n * n


print([square(i) for i in range(6)])
print(square(4), square(10))


def make_counter():
    count = 0

    def step(delta=1):
        nonlocal count
        count += delta
        return count

    return step


counter = make_counter()
print(counter(), counter(5), counter())


def repeat(n):
    def decorator(fn):
        def wrapper(*args):
            results = []
            for _ in range(n):
                results.append(fn(*args))
            return results

        return wrapper

    return decorator


@repeat(3)
def greet(name):
    return "hi " + name


print(greet("ann"))
