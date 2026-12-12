"""埃拉托色尼筛法：列表、循环与列表推导式。"""


def primes(limit):
    sieve = [True] * (limit + 1)
    sieve[0] = False
    sieve[1] = False
    i = 2
    while i * i <= limit:
        if sieve[i]:
            j = i * i
            while j <= limit:
                sieve[j] = False
                j += i
        i += 1
    return [n for n in range(limit + 1) if sieve[n]]


print(primes(50))
print(sum(primes(100)), len(primes(100)))
print([p for p in primes(100) if p % 10 == 3])
