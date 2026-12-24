# Skill 格式 v1.0 / Skill Format v1.0

SKILL.md — 可复用工作流，兼容 Claude Code skill 风格。

## 格式 / Format

```markdown
---
name: fix-import-error
description: 修复 Python import 错误
tags: python, debug
success_count: 3
source: auto
---

# fix-import-error

## 触发场景 / Scenario
代码报 ModuleNotFoundError

## 步骤 / Steps
1. 读报错定位缺失模块
2. 搜索项目中该模块位置
3. 修正 import 路径
4. 运行测试验证

## 工具 / Tools
read_file, search_files, run_command
```

## 字段 / Fields

| 字段 | 必填 | 说明 |
|---|---|---|
| name | 是 | 唯一标识 |
| description | 是 | 简述 |
| tags | 否 | 检索标签 |
| success_count | 否 | 成功次数 |
| source | 否 | auto / manual |

## 生命周期 / Lifecycle

沉淀 → 匹配复用 → 追踪成败 → 淘汰（失败率 >70% 且 ≥3 次）
