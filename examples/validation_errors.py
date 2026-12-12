"""异常处理：校验函数、自定义异常、finally。"""


def parse_age(text):
    try:
        age = int(text)
    except ValueError:
        return None, "不是整数"
    if age < 0:
        return None, "不能是负数"
    return age, None


for text in ["18", "abc", "-3", "0"]:
    age, error = parse_age(text)
    if error is None:
        print(f"{text} -> {age}")
    else:
        print(f"{text} -> 错误：{error}")

try:
    result = 10 / 0
except ZeroDivisionError as err:
    print("除零：", err)
finally:
    print("验证结束")


class TooSmallError(ValueError):
    pass


try:
    raise TooSmallError("值太小了")
except ValueError as err:
    print("按基类捕获：", err)
    print("错误类型", type(err))
