"""生成器流水线。"""
def numbers(limit):
    for value in range(limit):
        yield value


def even(values):
    for value in values:
        if value % 2 == 0:
            yield value


def squares(values):
    for value in values:
        yield value * value


pipeline = squares(even(numbers(10)))
print(list(pipeline))


def countdown(n):
    while n > 0:
        yield n
        n -= 1


generator = countdown(3)
print(next(generator), generator.send(None))
