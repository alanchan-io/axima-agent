# RFC-002: Skill 自创建机制

## 摘要 / Summary
Agent 遇到重复场景时，自动把成功工作流沉淀为 SKILL.md，下次复用。

## 动机 / Motivation
避免每次重新摸索相同场景。Skill 格式与 Claude Code 兼容，跨语言互通。

## 设计 / Design
- 沉淀：distill(scenario, steps, tools) → SKILL.md
- 复用：match(scenario) 用 bigram Jaccard 相似度匹配
- 追踪：record_outcome(success/fail)
- 淘汰：失败率 >70% 且 >=3 次则 prune

## 状态 / Status
已采纳 / Accepted (v1.0)
