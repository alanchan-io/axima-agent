<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent · Axima Agent 主仓库

Main Agent repo — 三独立场景 daily/coding/office、工具循环、MCP、可验证压缩、WebUI。

## 这是什么 / What is it

**中文**：Main Agent repo — 三独立场景 daily/coding/office、工具循环、MCP、可验证压缩、WebUI。 这是 Axima 系列中的技术模块，可单独使用，也可与其他 Axima 模块组合。

**English**: Clone and run `Axima-GUI.exe` (GUI) or `axima <agent>` (CLI). Configure API in AGENT_GUIDE.md. This is a technology module in the Axima series. It can be used standalone or composed with other Axima modules.

## 如何使用 / How to use

**中文**：Cloning: `git clone https://github.com/alanchan-io/axima-agent`. 双击 `Axima-GUI.exe` 开界面，或 `axima <agent>` 命令行。配置 API 见 AGENT_GUIDE.md。

**English**: Clone and run `Axima-GUI.exe` (GUI) or `axima <agent>` (CLI). Configure API in AGENT_GUIDE.md.

## 单独使用 / Standalone use

**中文**：克隆本仓库，按上面「如何使用」安装依赖即可，不依赖其他 Axima 模块。

**English**: Clone this repo and install dependencies per "How to use" above; no other Axima modules required.

## 接入 MCP / MCP integration

**中文**：支持 MCP：把 `compress_mcp_server.py` 加入 MCP 配置即可让 Claude/DSH 共用 Axima 压缩。

**English**: Supports MCP: add `compress_mcp_server.py` to share Axima compression with Claude/DSH.

## 与其他 Axima 技术的关系 / Relation

本模块属于 Axima Agent 技术栈。系列总览见 https://github.com/alanchan-io/Axima
Part of the Axima Agent stack. Overview: https://github.com/alanchan-io/Axima

## License

见仓库 LICENSE / See repo LICENSE.
