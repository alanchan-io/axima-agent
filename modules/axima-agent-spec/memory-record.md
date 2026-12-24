# 记忆记录格式 v1.0 / Memory Record Format v1.0

跨项目长期记忆的标准记录格式（axima-mem）。

## 格式 / Format

```json
{
  "id": 1,
  "category": "pitfall|decision|habit|note",
  "project": "Axima-Flux",
  "content": "Windows 上 select 不支持管道，改用线程读",
  "tags": ["windows", "python"],
  "created_at": 1730000000,
  "accessed_at": 1730000100,
  "access_count": 3
}
```

## 分类 / Categories

| 分类 | 用途 |
|---|---|
| pitfall | 踩坑经验 |
| decision | 架构决策 |
| habit | 个人写代码习惯 |
| note | 一般笔记 |

## 检索 / Retrieval

按 content + tags + project 关键词匹配，结合 access_count 和 accessed_at 排序。
