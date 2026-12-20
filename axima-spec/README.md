# Axima Spec

跨语言规格书 / Cross-language specifications — 纯文档，零代码。
Docs only, zero code.

## 目的 / Purpose

把 Axima 系列发明的格式独立写成标准规格。只要规格定死，同一套新术
不管用 Python、JavaScript 还是 C# 实现，都能完全互通。

Define formats as standards so any implementation (Python/JS/C#) interoperates.

## 规格清单 / Specifications

| 规格 | 文件 | 状态 |
|---|---|---|
| 上下文压缩格式 | [compression-format.md](compression-format.md) | v1.0 |
| 工具调用 JSON 格式 | [tool-call-format.md](tool-call-format.md) | v1.0 |
| Skill 格式（SKILL.md） | [skill-format.md](skill-format.md) | v1.0 |
| 任务状态卡 | [task-state-card.md](task-state-card.md) | v1.0 |
| 记忆记录格式 | [memory-record.md](memory-record.md) | v1.0 |

## 版本规则 / Versioning

- 主版本：不兼容变更 / major: breaking changes
- 次版本：向后兼容新增 / minor: backward-compatible additions
- 修订：文档澄清 / patch: clarifications

## 相关 / Related

- Axima-Agent（全部技术整合）: https://github.com/alanchan-io/Axima-Agent
