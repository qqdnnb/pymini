"""字符串处理。"""
text = "  PyMini IDE  "
print(text.strip().lower(), text.strip().upper())
words = "alpha beta gamma".split()
print("-".join(words), len(words))
print(f"{'x':>6}|{'y':<6}|")
print("abc".startswith("ab"), "abc".endswith("bc"), "abc".find("c"))
print("a,b,,c".split(","), "a b".replace(" ", "_"))
print(f"{3.14159:.3f}", f"{42:04d}", f"{'hi':^7}")
