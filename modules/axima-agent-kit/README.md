<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-kit · 通用工具与 MCP 插槽

工具注册表、SSRF 防护、并发调度，供 Agent 调用。

## 这是什么 / What is it

**中文**：工具注册表、SSRF 防护、并发调度，供 Agent 调用。 这是 Axima 系列中的技术模块，可单独使用，也可与其他 Axima 模块组合。

**English**: Import `ToolRegistry` from `registry.py`; register tools with `register(name, fn, schema)`. This is a technology module in the Axima series. It can be used standalone or composed with other Axima modules.

## 如何使用 / How to use

**中文**：Import `ToolRegistry` from `registry.py`; register tools with `register(name, fn, schema)`.

**English**: Import `ToolRegistry` from `registry.py`; register tools with `register(name, fn, schema)`.

## 单独使用 / Standalone use

**中文**：克隆本仓库，按上面「如何使用」安装依赖即可，不依赖其他 Axima 模块。

**English**: Clone this repo and install dependencies per "How to use" above; no other Axima modules required.

## 接入 MCP / MCP integration

**中文**：MCP slot: `mcp_adapter.py` exposes registry as stdio MCP server.

**English**: MCP slot: `mcp_adapter.py` exposes registry as stdio MCP server.

## 与其他 Axima 技术的关系 / Relation

本模块属于 Axima Agent 技术栈。系列总览见 https://github.com/alanchan-io/Axima
Part of the Axima Agent stack. Overview: https://github.com/alanchan-io/Axima

## License

见仓库 LICENSE / See repo LICENSE.
