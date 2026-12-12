"""Tab 补全：给交互界面（以及编辑器集成）用的名字/属性候选。

补全只是"猜"，不保证一定能用；取候选时不会执行任何用户代码。
"""

from __future__ import annotations

from . import values
from .tokens import KEYWORDS

SOFT_KEYWORDS = {"match", "case", "type", "async", "await"}


def _public(names):
    return sorted({name for name in names if name and not name.startswith("__")})


def available_names(vm):
    names = set(KEYWORDS) | SOFT_KEYWORDS
    names |= set(vm.globals)
    names |= set(vm.builtins)
    names.add("_")
    return _public(names)


def complete_name(vm, prefix):
    return [name for name in available_names(vm) if name.startswith(prefix)]


def object_attribute_names(vm, obj):
    """列出一个值的可访问属性（不触发 __getattr__ 里的用户代码）。"""
    names = set()
    if isinstance(obj, values.PyInstance):
        names |= set(obj.dict)
        for cls in obj.cls.mro:
            names |= set(cls.attrs)
    elif isinstance(obj, values.PyClass):
        for cls in obj.mro:
            names |= set(cls.attrs)
    elif isinstance(obj, values.PyModule):
        names |= set(obj.dict)
    else:
        try:
            names |= set(dir(obj))
        except Exception:
            pass
    return _public(names)


def complete_attribute(vm, obj, prefix):
    return [name for name in object_attribute_names(vm, obj)
            if name.startswith(prefix)]


def resolve_dotted(vm, text):
    """把 `a.b.c` 这样的前缀解析成一个值；解析不了就返回 None。"""
    parts = text.split(".")
    if not parts or not parts[0].isidentifier():
        return None
    name = parts[0]
    if name in vm.globals:
        current = vm.globals[name]
    elif name in vm.builtins:
        current = vm.builtins[name]
    else:
        return None
    for part in parts[1:]:
        try:
            current = values.get_attr(vm, current, part)
        except Exception:
            return None
    return current


def complete(vm, text, cursor=None):
    """返回补全候选（不含重复），按字典序。支持 `name`、`name.attr`、`name.attr.` 形式。"""
    if cursor is not None:
        text = text[:cursor]
    head = text.rsplit(None, 1)[-1] if text.strip() else ""
    if head.endswith("."):
        base_text = head[:-1]
        obj = resolve_dotted(vm, base_text)
        if obj is None:
            return []
        return complete_attribute(vm, obj, "")
    if "." in head:
        base_text, prefix = head.rsplit(".", 1)
        obj = resolve_dotted(vm, base_text)
        if obj is None:
            return []
        return complete_attribute(vm, obj, prefix)
    return complete_name(vm, head)
