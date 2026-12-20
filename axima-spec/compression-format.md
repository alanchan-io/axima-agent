# 上下文压缩格式 v1.0 / Context Compression Format v1.0

定义 Axima-Flux 压缩结果的标准输出格式，确保跨语言实现互通。

## 输入 / Input

```json
{
  "messages": [
    {"role": "system|user|assistant", "content": "文本", "turn": 1}
  ],
  "max_sentences": 20
}
```

## 输出 / Output

```json
{
  "summary": "压缩后摘要文本",
  "facts": ["事实句"],
  "decisions": ["决定句"],
  "todos": ["待办句"],
  "dropped_count": 5,
  "original_chars": 1000,
  "compressed_chars": 200,
  "compression_ratio": 5.0,
  "engine": "python|rust"
}
```

## 分类规则 / Classification

| 类型 | 标记 | 保留策略 |
|---|---|---|
| 决定 / Decision | `[决定]` | 强制保留，受 max_sentences 限制 |
| 待办 / Todo | `[待办]` | 强制保留，受 max_sentences 限制 |
| 结构化细节 / Detail | 并入 facts | 强制保留（路径/SHA/IP） |
| 事实 / Fact | `[事实]` | 评分竞争 |
| 撤销 / Revoked | — | 永不保留 |

## 切句规则 / Sentence splitting

- 中文：`。！？；` 切分
- 英文：`.` 后跟空白 + 大写字母才切（保护 IP/URL/小数）
- 大小写不敏感匹配关键词

## 核验 / Verification

- `verify(must_keep)`：字面包含
- `verify_semantic(must_keep, threshold)`：bigram Jaccard 相似度
