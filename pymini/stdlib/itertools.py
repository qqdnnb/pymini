"""itertools 的最小实现：用 pymini 自己的语法写。"""


def count(start=0, step=1):
    n = start
    while True:
        yield n
        n += step


def cycle(iterable):
    saved = []
    for item in iterable:
        yield item
        saved.append(item)
    while saved:
        for item in saved:
            yield item


def repeat(value, times=None):
    if times is None:
        while True:
            yield value
    else:
        i = 0
        while i < times:
            yield value
            i += 1


def chain(*iterables):
    for it in iterables:
        for item in it:
            yield item


def islice(iterable, start, stop=None, step=1):
    if stop is None:
        start, stop = 0, start
    index = 0
    for item in iterable:
        if index >= stop:
            break
        if index >= start and (index - start) % step == 0:
            yield item
        index += 1


def takewhile(predicate, iterable):
    for item in iterable:
        if not predicate(item):
            break
        yield item


def dropwhile(predicate, iterable):
    dropping = True
    for item in iterable:
        if dropping and predicate(item):
            continue
        dropping = False
        yield item


def product(*iterables):
    pools = [list(it) for it in iterables]
    if not pools:
        yield ()
        return
    indexes = [0] * len(pools)
    while True:
        values = []
        for i in range(len(pools)):
            values.append(pools[i][indexes[i]])
        yield tuple(values)
        j = len(pools) - 1
        while j >= 0:
            indexes[j] += 1
            if indexes[j] < len(pools[j]):
                break
            indexes[j] = 0
            j -= 1
        if j < 0:
            return
