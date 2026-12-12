"""itertools 与 functools 的常用工具。"""

import itertools
import functools

print(list(itertools.chain([1, 2], (3, 4), "ab")))
print(list(itertools.islice(itertools.count(5, 5), 4)))
print(list(itertools.repeat("x", 3)))
print(list(itertools.takewhile(lambda n: n < 5, [1, 3, 5, 1])))
print(list(itertools.product([1, 2], ["a"])))
print(list(itertools.islice(itertools.cycle([1, 2]), 5)))
print(list(itertools.dropwhile(lambda n: n < 3, [1, 2, 3, 4, 1])))

print(functools.reduce(lambda a, b: a + b, range(1, 6)))
print(functools.reduce(lambda a, b: a * b, [1, 2, 3, 4], 1))

square = functools.partial(lambda n: n * n, 7)
print(square())
