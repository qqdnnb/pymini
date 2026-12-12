"""递归：阶乘、汉诺塔、记忆化斐波那契。"""


def factorial(n):
    return 1 if n <= 1 else n * factorial(n - 1)


print(factorial(10))


def hanoi(n, source, spare, target, moves):
    if n == 0:
        return
    hanoi(n - 1, source, target, spare, moves)
    moves.append(source + "->" + target)
    hanoi(n - 1, spare, source, target, moves)


moves = []
hanoi(3, "A", "B", "C", moves)
print(len(moves), moves[0], moves[-1])

cache = {}


def fib(n):
    if n in cache:
        return cache[n]
    result = n if n < 2 else fib(n - 1) + fib(n - 2)
    cache[n] = result
    return result


print(fib(25), fib(30))
