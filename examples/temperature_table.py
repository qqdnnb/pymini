"""格式化输出：温度换算表与字符串对齐。"""


def to_fahrenheit(celsius):
    return celsius * 9 / 5 + 32


print(f"{'摄氏':>6} | {'华氏':>6}")
print("-" * 17)
for celsius in [-40, 0, 37, 100]:
    print(f"{celsius:>6} | {to_fahrenheit(celsius):>6.1f}")

rows = [("毛衣", 129), ("外套", 499), ("袜子", 29)]
for name, price in rows:
    print(f"{name}{'.' * (12 - len(name))}{price:>6}")

print("总价", sum(price for _, price in rows))
print("最贵", max(rows, key=lambda row: row[1]))
