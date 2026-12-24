<div align="center"><img src="https://raw.githubusercontent.com/axima-io/.github/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent · Axima Agent 主倉庫

Main Agent repo — 三獨立場景 daily/coding/office、工具循環、MCP、可驗證壓縮、WebUI。

## 這是什麼 / What is it

**中文**：Main Agent repo — 三獨立場景 daily/coding/office、工具循環、MCP、可驗證壓縮、WebUI。 這是 Axima 系列中的技術模塊，可單獨使用，也可與其他 Axima 模塊組合。

**English**: Clone and run `Axima-GUI.exe` (GUI) or `axima <agent>` (CLI). Configure API in AGENT_GUIDE.md. This is a technology module in the Axima series. It can be used standalone or composed with other Axima modules.

## 如何使用 / How to use

**中文**：Cloning: `git clone https://github.com/alanchan-io/axima-agent`. 雙擊 `Axima-GUI.exe` 開界面，或 `axima <agent>` 命令行。配置 API 見 AGENT_GUIDE.md。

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

本仓为 Axima 五大仓之一，已并入 18 个原独立模块到 `modules/`。每个测试测什么、真实数字代表什么、能/不能用来做什么，见 [TEST_DATA.md](TEST_DATA.md)。
