"""智能提示：把"找不到名字/属性"变成"你是不是想用 xxx"。"""

from __future__ import annotations

import difflib


def suggest(name, candidates, cutoff=0.6):
    """从候选里挑一个最像的名字；没有就返回 None。"""
    cleaned = [item for item in candidates if isinstance(item, str) and item]
    matches = difflib.get_close_matches(name, cleaned, n=1, cutoff=cutoff)
    return matches[0] if matches else None


def with_hint(message, name, candidates):
    """拼一句 "… Did you mean: 'print'?"。"""
    hint = suggest(name, candidates)
    if not hint:
        return message
    return f"{message}. Did you mean: {hint!r}?"
