# RFC-001: 可验证压缩格式

## 摘要 / Summary
定义跨语言互通的上下文压缩格式，详见 axima-spec/compression-format.md。

## 动机 / Motivation
LLM 摘要式压缩无法验证丢了什么。可验证压缩保留决定/待办/结构化细节，
并提供 verify() 与 verify_semantic() 核验。

## 设计 / Design
- 双通道：强制保留（决定/待办/细节，受 max_sentences 限制）+ 评分竞争
- 切句：中文标点 + 英文启发式（保护 IP/URL）
- 输出：summary + facts/decisions/todos + 统计

## 状态 / Status
已采纳 / Accepted (v1.0)
