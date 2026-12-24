<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-eval · 在线评估与质量门禁

对 Agent 输出做运行时质量检查。

## 这是什么 / What is it

**中文**：`axima-agent-eval` 是 Axima 系列的运行时质量门禁。`axima-agent-bench` 做的是离线评测（证明压缩有效），而本模块在 Agent 运行时对每次输出做即时检查——长度、必含/禁含词、JSON 合法性、非空等。规则是纯函数，不执行代码、无副作用，返回结构化的 `EvalResult`（通过与否、问题列表、分数）。

**English**: `axima-agent-eval` is the runtime quality gate of the Axima series. While `axima-agent-bench` evaluates offline, this module checks each output at runtime — length, required/forbidden terms, valid JSON, non-empty. Rules are pure functions (no code execution) returning a structured `EvalResult`.

## 如何使用 / How to use

**中文**：

```python
from eval import QualityGate, min_length, non_empty, valid_json

gate = QualityGate("json-output")
gate.add(non_empty()).add(min_length(2)).add(valid_json())

result = gate.evaluate('{"ok": true}')
print(result.passed, result.score, result.issues)
```

**English**: Build a `QualityGate`, `add()` rules, call `evaluate(text)` to get `passed` / `score` / `issues`.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_eval.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_eval.py` to verify.

## 内置规则 / Built-in rules

**中文**：`min_length`、`max_length`、`must_contain`、`must_not_contain`、`valid_json`、`non_empty`。也可 `gate.add(my_rule)` 添加自定义规则（返回 `None` 通过，返回字符串表示失败原因）。

**English**: Built-in rules listed above; custom rules are callables returning `None` (pass) or an error string (fail).

## 许可 / License

MIT © 2026 alanchan-io
