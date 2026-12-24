<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-redact · 确定性脱敏

Agent 把日志、代码、配置送给 LLM 前，先脱敏密钥 / token / PII——确定性、可验证、真正能被 Agent 调用。

## 这是什么 / What is it

**中文**：`axima-agent-redact` 是 roadmap 中「安全治理 REDACT」方向的落地。Agent 送数据给 LLM 前，用正则规则脱敏：OpenAI/AWS/GitHub 密钥、Bearer token、私钥、邮箱、手机号、IPv4。完全确定性（同输入同输出），可选可逆模式（带序号占位符 + `restore()`），报告只给统计不给原始值。纯标准库、零依赖。

**English**: Deterministic redaction of secrets/tokens/PII before an Agent sends data to an LLM. Regex rules for OpenAI/AWS/GitHub keys, Bearer tokens, private keys, email, phone, IPv4. Deterministic, optional reversible mode, stats-only report. Standard library only.

## 如何使用 / How to use

**中文**：

```python
from redact import redact, restore

text = "key sk-abcdefghijklmnopqrstuvwxyz123456 email a@b.com"
cleaned, report = redact(text)
print(cleaned)        # [REDACTED_OPENAI_KEY] email [REDACTED_EMAIL]
print(report.to_dict())  # {'counts': {'OPENAI_KEY':1,'EMAIL':1}, 'total': 2}

# 可逆：带序号占位符，可还原
c2, _ = redact("a@b.com", reversible=True)  # [REDACTED_EMAIL#1]
restore(c2, "a@b.com")  # a@b.com
```

**English**: `redact(text)` → (cleaned, report); `reversible=True` for numbered placeholders; `restore(cleaned, original)` to reverse.

## 真正能在 Agent 上使用 / Callable by real Agents

**中文**：不只是算法测试，已接入两个真实宿主（集成测试实测通过）：

- **axima-cli**：`cli.py` 定义 `register(cli)`，`discover()` 自动加载。命令 `redact`（脱敏）、`redact-check`（仅统计）。
- **axima-mcp**：`mcp_tool.py` 注册 `redact_text` / `redact_report` 两个 MCP 工具，Agent 可通过标准 `tools/call` 在送数据给 LLM 前脱敏。

集成测试 `test_integration.py` 实测 CLI 注册/发现/调用、MCP 工具注册/调用/可逆模式，全部通过。

**English**: Integrated with real hosts — `axima-cli` discoverable plugin (2 commands) and `axima-mcp` tools (`redact_text` / `redact_report`) callable via `tools/call`. Verified by `test_integration.py`.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。`corpus.txt` 是真实场景日志样例（格式正确的测试凭据，非真实密钥）。运行 `python test_redact.py` 与 `python test_integration.py` 验证。

**English**: Clone and use with zero dependencies. Run both test files.

## 与其他 Axima 技术的关系 / Relation

属 roadmap「安全治理 REDACT」方向，与 `axima-agent-guard`（沙箱/权限）互补——GUARD 管执行安全，REDACT 管数据外发安全。系列总览见 https://github.com/alanchan-io/Axima

## 免费 / Free

Axima 全系列完全免费 / The entire Axima series is free. 纯标准库、零依赖。

## 许可 / License

MIT © 2026 alanchan-io
