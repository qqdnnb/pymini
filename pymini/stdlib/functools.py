"""functools 的最小实现：用 pymini 自己的语法写。"""


def reduce(fn, iterable, initial=None):
    it = iter(iterable)
    if initial is None:
        try:
            value = next(it)
        except StopIteration:
            raise TypeError("reduce() of empty iterable with no initial value")
    else:
        value = initial
    for item in it:
        value = fn(value, item)
    return value


def partial(fn, *args, **kwargs):
    def call(*more_args, **more_kwargs):
        merged = dict(kwargs)
        merged.update(more_kwargs)
        return fn(*(args + more_args), **merged)
    return call


def lru_cache(maxsize=None):
    def decorator(fn):
        cache = {}

        def wrapper(*args):
            if args in cache:
                return cache[args]
            result = fn(*args)
            cache[args] = result
            return result

        return wrapper
    return decorator
