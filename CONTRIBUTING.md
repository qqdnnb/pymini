# 参与 pymini

欢迎提 issue 和 PR。改动请尽量小步、可验证。

## 本地跑

```bash
./pm -c "print(1 + 2 * 3)"   # 冒烟
./pm test                    # 全部测试（含与 python3 的差分对比）
```

## 约定

- 新增语法/内建函数时，请在 `tests/` 里加一条"同一段代码 CPython 和 pymini 输出一致"的用例；
  做不到完全一致的能力，要写成 `UnsupportedFeature` 并在 `docs/SPEC.md` 的差异清单里登记。
- 标准库优先用 pymini 自己的语法实现（参考 `pymini/stdlib/`），确实需要宿主能力的再放进
  `pymini/importlib_.py` 并注明。
- 报错信息尽量和 CPython 一致（含 `Did you mean:` 提示），方便用户迁移。
- 提交前跑 `./pm test`，并确认 `examples/` 下所有脚本仍然和 `python3` 输出一致。
