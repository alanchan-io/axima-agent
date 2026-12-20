# Axima-Agent

Axima 系列主仓库 — 整合全部技术于同一仓库。

## 模块 / Modules

### AI 底座 / AI base layer
| 模块 | 展示名 | 关键技术 |
|---|---|---|
| `axima-wire` | Axima Wire | 模型 API 统一、重试退避、尖离峰排程、串流解析 |
| `axima-mem` | Axima Mem | 跨项目长期记忆库（SQLite） |
| `axima-kit` | Axima Kit | 标准化工具积木 + MCP 插槽 |
| `axima-evolve` | Axima Evolve | AI 自动进化、Skill 自创建与复用 |

### 核心能力 / Core capabilities
| 模块 | 展示名 | 关键技术 |
|---|---|---|
| `axima-flux` | Axima Flux | 上下文压缩、工具输出蒸馏、前缀缓存对齐、分层记忆 |
| `axima-map` | Axima Map | AST 语法树、Repo Map 权重、混合检索、LSP 桥接 |
| `axima-guard` | Axima Guard | Shadow Git 检查点、权限分级、沙盒、Fuzzy Patch |
| `axima-bench` | Axima Bench | Trace Replay、Token/正确率评测、TDD 闭环 |
| `axima-agent` | Axima Agent | Plan-Act、子分身、模型路由、Hook；整合上述模块 |

### 规格与孵化 / Specs & incubator
| 模块 | 展示名 | 说明 |
|---|---|---|
| `axima-spec` | Axima Spec | 跨语言规格书（5 份，纯文档） |
| `axima-term` / `axima-sim` / `axima-lab` / `axima-docs` | — | 界面/模拟/实验/文档（scaffolding） |

## 相关仓库 / Related repos

- **Axima-Flux**（Rust 压缩引擎原仓库）: https://github.com/alanchan-io/Axima-Flux
- **Axima-RT**（WebGPU 渲染）: https://github.com/alanchan-io/Axima-RT
- **axirma-rt-\***（RT 技术模块）: https://github.com/alanchan-io?tab=repositories&q=axirma-rt

## 测试 / Tests

```bash
py test_all.py    # 全模块测试（52 项）
```

## 设计原则 / Principles

1. 零重依赖：核心用标准库，可选依赖按需加载
2. 可验证：每个技术都有测试与评测支撑
3. 本地优先：支持本地 Ollama 与付费 API
4. 模块化：各模块独立可用，agent 层整合
