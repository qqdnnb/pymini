"""异常层次与 finally。"""
def parse(text):
    try:
        value = int(text)
    except ValueError:
        return None, "not int"
    else:
        return value, None
    finally:
        print("checked", text)


for item in ["12", "abc", "-3"]:
    print(parse(item))

try:
    try:
        raise KeyError("inner")
    except KeyError as err:
        raise RuntimeError("outer") from err
except RuntimeError as err:
    print("cause:", err.__cause__)
