<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-prompt · 提示词模板管理

版本化、变量插值、A/B 分流。

## 这是什么 / What is it

**中文**：`axima-agent-prompt` 是 Axima 系列的提示词管理模块。它把提示词模板按名字与版本注册，用安全的变量插值渲染（`string.Formatter`，不用 `eval`），并支持确定性 A/B 分流，保证同一 key 永远命中同一变体。模板可持久化到 JSON。

**English**: `axima-agent-prompt` is the prompt management module of the Axima series. It registers templates by name and version, renders them with safe variable interpolation (`string.Formatter`, no `eval`), and supports deterministic A/B assignment so the same key always maps to the same variant. Templates persist to JSON.

## 如何使用 / How to use

**中文**：

```python
from prompt import Prompt, PromptRegistry, ABTest

reg = PromptRegistry()
reg.register(Prompt(name="sys", template="你是 {role}，请用 {lang} 回答。", version="1"))
print(reg.render("sys", "1", role="助手", lang="中文"))

ab = ABTest("greeting", ["A", "B"])
variant = ab.assign("user-123")
```

**English**: Register `Prompt` templates in a `PromptRegistry`, `render()` with variables, and use `ABTest.assign(key)` for deterministic variant assignment.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_prompt.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_prompt.py` to verify.

## 安全 / Safety

**中文**：插值只做变量替换，不执行代码；未提供的变量会抛错，不会静默留空。

**English**: Interpolation only substitutes variables, never evaluates code; missing variables raise instead of silently rendering empty.

## 许可 / License

MIT © 2026 alanchan-io
