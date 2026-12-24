<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-flux · Axima Flux 压缩引擎

可验证零模型上下文压缩引擎。评分竞争+双通道保留+去重+撤销检测，Compact-Bench 官方数据默认配置下 63.1% 细节保留（实测 5888/9330，可复现）。

## 这是什么 / What is it

**中文**：可验证零模型上下文压缩引擎。评分竞争+双通道保留+去重+撤销检测，Compact-Bench 官方数据默认配置下 63.1% 细节保留（实测 5888/9330，可复现）。 这是 Axima 系列中的技术模块，可单独使用，也可与其他 Axima 模块组合。

**English**: Rust: `cargo build --release`. CLI: `axima-flux compress <file>`. Python: `from py_compress import compress`. This is a technology module in the Axima series. It can be used standalone or composed with other Axima modules.

## 如何使用 / How to use

**中文**：Rust: `cargo build --release`. CLI: `axima-flux compress <file>`. Python: `from py_compress import compress`.

**English**: Rust: `cargo build --release`. CLI: `axima-flux compress <file>`. Python: `from py_compress import compress`.

## 单独使用 / Standalone use

**中文**：克隆本仓库，按上面「如何使用」安装依赖即可，不依赖其他 Axima 模块。

**English**: Clone this repo and install dependencies per "How to use" above; no other Axima modules required.

## 接入 MCP / MCP integration

**中文**：作为 MCP server：`axima-flux mcp`，暴露 `compress` 工具。

**English**: As MCP server: `axima-flux mcp`, exposes `compress` tool.

## 与其他 Axima 技术的关系 / Relation

本模块属于 Axima Agent 技术栈。系列总览见 https://github.com/alanchan-io/Axima
Part of the Axima Agent stack. Overview: https://github.com/alanchan-io/Axima

## License

见仓库 LICENSE / See repo LICENSE.
