"""文本统计：字典计数与排序。"""

text = """the quick brown fox jumps over the lazy dog
the dog barks and the fox runs away"""

words = text.split()
counts = {}
for word in words:
    counts[word] = counts.get(word, 0) + 1

ranked = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
for word, count in ranked[:5]:
    print(word, count)

print("不同单词", len(counts), "总词数", len(words))
print(max(counts, key=lambda word: counts[word]))
print(sorted(counts)[:4])
