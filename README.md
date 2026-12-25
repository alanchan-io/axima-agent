<div align="center"><img src="https://raw.githubusercontent.com/axima-io/.github/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent · Axima Agent 主倉庫

Main Agent repo — 三獨立場景 daily/coding/office、工具循環、MCP、可驗證壓縮、WebUI。

## 這是什麼 / What is it

**中文**：Main Agent repo — 三獨立場景 daily/coding/office、工具循環、MCP、可驗證壓縮、WebUI。 這是 Axima 系列中的技術模塊，可單獨使用，也可與其他 Axima 模塊組合。

**English**: Clone and run `Axima-GUI.exe` (GUI) or `axima <agent>` (CLI). Configure API in AGENT_GUIDE.md. This is a technology module in the Axima series. It can be used standalone or composed with other Axima modules.

## 如何使用 / How to use

**中文**：Cloning: `git clone https://github.com/axima-io/axima-agent`. 雙擊 `Axima-GUI.exe` 開界面，或 `axima <agent>` 命令行。配置 API 見 AGENT_GUIDE.md。

**English**: Clone and run `Axima-GUI.exe` (GUI) or `axima <agent>` (CLI). Configure API in AGENT_GUIDE.md.

## 單獨使用 / Standalone use

**中文**：克隆本倉庫，按上面「如何使用」安裝依賴即可，不依賴其他 Axima 模塊。

**English**: Clone this repo and install dependencies per "How to use" above; no other Axima modules required.

## 接入 MCP / MCP integration

**中文**：支持 MCP：把 `compress_mcp_server.py` 加入 MCP 配置即可讓 Claude/DSH 共用 Axima 壓縮。

**English**: Supports MCP: add `compress_mcp_server.py` to share Axima compression with Claude/DSH.

## 與其他 Axima 技術的關係 / Relation

本模塊屬於 Axima Agent 技術棧。系列總覽見 https://github.com/alanchan-io/Axima
Part of the Axima Agent stack. Overview: https://github.com/alanchan-io/Axima

## License

見倉庫 LICENSE / See repo LICENSE.

---

## 合并子模块 / Consolidated modules

本仓为 Axima 五大仓之一，已并入 18 个原独立模块到 `modules/`，并新增 4 个纯标准库模块（`axima-agent-guide`、`axima-agent-probe`、`axima-agent-livelock`、`axima-agent-replay`），现共 **22** 个模块。以下测试数字为 2026-12-25 在 Python 3.12 下逐文件实际运行采集（不含 `all tests passed` 汇总行）。每个测试测什么、真实数字代表什么、能/不能用来做什么，见 [TEST_DATA.md](TEST_DATA.md)。

| 模块 | 测试文件 | 逐条 PASS |
|---|---:|---:|
| `axima-agent-bench` | 1 | 0 |
| `axima-agent-cache` | 1 | 8 |
| `axima-agent-cost` | 1 | 7 |
| `axima-agent-eval` | 1 | 7 |
| `axima-agent-evolve` | 1 | 0 |
| `axima-agent-flow` | 1 | 6 |
| `axima-agent-flux` | 0 | 0 |
| `axima-agent-guard` | 1 | 0 |
| `axima-agent-guide` | 1 | 5 |
| `axima-agent-harness` | 2 | 10 |
| `axima-agent-kit` | 2 | 4 |
| `axima-agent-livelock` | 1 | 6 |
| `axima-agent-map` | 1 | 0 |
| `axima-agent-mem` | 1 | 3 |
| `axima-agent-plan` | 1 | 8 |
| `axima-agent-probe` | 1 | 6 |
| `axima-agent-prompt` | 1 | 7 |
| `axima-agent-redact` | 2 | 7 |
| `axima-agent-replay` | 1 | 4 |
| `axima-agent-spec` | 0 | 0 |
| `axima-agent-trace` | 1 | 6 |
| `axima-agent-wire` | 1 | 0 |

> 注：`axima-agent-harness` 与 `axima-agent-redact` 的 `test_integration.py` 为仓库原有集成测试，依赖 `modules/axima-cli` 与 `modules/axima-mcp`（不在本仓 `modules/` 下），本次实测退出码非 0；本次新增 4 个模块全部为自包含测试且全部通过。
