"""最小 asyncio：同步驱动协程（没有真正的事件循环与并发）。"""


def run(coro):
    try:
        while True:
            next(coro)
    except StopIteration as stop:
        return stop.value


async def sleep(delay=0):
    return None


async def gather(*coros):
    results = []
    for coro in coros:
        results.append(await coro)
    return results


async def wait_for(awaitable, timeout=None):
    return await awaitable
