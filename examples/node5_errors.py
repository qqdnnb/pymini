"""节点 5 示例：异常处理、finally 清理、assert、with 的异常路径。"""


def parse_int(text):
    try:
        return int(text)
    except ValueError:
        print("不是数字：", text)
        return None


print(parse_int("42"))
print(parse_int("abc"))


def safe_divide(a, b):
    try:
        return a / b
    except ZeroDivisionError as err:
        print("除零：", err)
        return 0


print(safe_divide(6, 3), safe_divide(1, 0))


def read_numbers(items):
    total = 0
    for item in items:
        try:
            total += int(item)
        except ValueError:
            print("跳过", item)
    return total


print("合计", read_numbers(["1", "x", "3"]))


def cleanup_demo():
    try:
        print("开始干活")
        return "结果"
    finally:
        print("一定要执行的清理")


print(cleanup_demo())


assert 1 + 1 == 2
try:
    assert "".join(["a"]) == "b", "字符串不相等"
except AssertionError as err:
    print("断言失败：", err)


class Window:
    def __enter__(self):
        print("打开窗口")
        return self

    def __exit__(self, exc_type, exc, tb):
        print("关闭窗口，异常类型：", exc_type)
        return True


with Window():
    raise ValueError("窗口里出错，但被 __exit__ 吞掉了")

print("程序继续跑")
