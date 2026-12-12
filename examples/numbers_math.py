"""整数、浮点数与 math 模块。"""

import math

print(7 // 2, 7 % 2, 7 / 2, 2 ** 10)
print(round(3.14159, 2), abs(-5), min(3, 1, 2), max([3, 1, 2]))
print(int("42"), float("2.5"), int(3.99), round(2.5), round(3.5))
print(math.sqrt(2), math.floor(-2.5), math.ceil(-2.5), math.gcd(24, 36))
print(math.factorial(6), math.comb(5, 2), divmod(17, 5))
print(f"{math.pi:.4f}")
print(1 / 3, 0.1 + 0.2)
print(2 ** 0.5, math.log(math.e), math.degrees(math.pi))
print(10 ** 20, -10 ** 20)
