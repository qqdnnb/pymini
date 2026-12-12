"""字符串常用操作与格式化。"""

text = "Hello, PyMini World"
print(text.lower(), "|", text.upper())
print(text.replace("PyMini", "pymini"))
print(text.split(", "))
print("-".join(["a", "b", "c"]))
print(text.strip(), text.startswith("Hello"), text.endswith("World"))
print(text.find("PyMini"), text.count("l"))
print(text[0], text[-1], text[:5], text[::-1])
print(len(text), text.isalpha())

name = "pymini"
print(f"{name!r} 长度 {len(name)}，补空格 {name:>10}|")
print("abc".center(9, "*"), "x".zfill(4))
