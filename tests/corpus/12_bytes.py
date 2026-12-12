"""bytes 与编码。"""
raw = b"pymini"
print(raw, len(raw), raw[0], raw[::-1])
print(raw.upper(), b"a" + b"b", b"x" * 3)
print(raw.decode("utf-8"), "hi".encode("utf-8"))
print(bytes([65, 66, 67]), bytearray(b"ab"))
print(b"a,b".split(b","), raw.startswith(b"py"))
