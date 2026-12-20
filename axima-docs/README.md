# Axima Docs

系列总文件与技术志 / Suite docs and tech journal.

整个 Axima 家族的导览首页、架构设计讨论纪录（RFC）和每一代新术的实测报告。

Navigation home, architecture RFCs, and benchmark reports for every generation
of new techniques.

## 内容 / Contents

| 目录 | 说明 |
|---|---|
| `overview.md` | 家族导览 / suite overview |
| `rfc/` | 架构设计讨论 / architecture RFCs |
| `reports/` | 实测报告 / benchmark reports |

## 模块地图 / Module map

```
                Axima-Agent（整合层）
                     |
        +------------+------------+
        |            |            |
   AI 底座      核心能力      规格/孵化
   wire/mem     flux/map      spec/lab
   kit/evolve   guard/bench   docs
```

## 实测报告 / Reports

- [压缩技术对比 / Compression comparison](../axima-flux/README.md)
- [同 API 对比：Axima Agent vs Claude Code](reports/agent-vs-claude.md)

## RFC

- [RFC-001: 可验证压缩格式](rfc/rfc-001-compression.md)
- [RFC-002: Skill 自创建机制](rfc/rfc-002-skill-evolution.md)
