<div align="center"><img src="https://raw.githubusercontent.com/axima-io/.github/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-guide · 对比轨迹压缩指南优化

参照 ACON 用「全上下文成功 vs 压缩失败」的对比样本找出压缩漏掉了什么关键状态；本模块用纯标准库、零 LLM 的对比 log-odds 特征学习实现确定性版本。

## 这是什么 / What is it

**中文**：参照论文 *ACON: Optimizing Context Compression for Long-horizon LLM Agents*（arXiv:2510.00615，代码 `microsoft/acon`）的核心思想：普通压缩会丢掉文件路径、参数值、错误码等关键状态；ACON 通过对比「完整上下文成功、压缩后失败」的轨迹来更新保留指南。本模块在离线对比样本上迭代：用当前指南压缩后，收集仍漏掉的 needle 所在关键行，对比非 needle 背景行计算平滑 **Naive-Bayes log-odds 特征权重**（token 或中文二元组），叠加到权重指南中，直至关键状态被保住或不再提升。`compress_with_guide` 严格按 token 预算贪心选行并按原顺序拼接。实测在 6 组自带合成对比样本上平均召回率由 **0.0 提升至 1.0**（测试实时打印）。

**English**: A pure-stdlib, LLM-free counterpart of ACON's contrastive guide optimization. Learns token/bigram keep-weights via smoothed Naive-Bayes log-odds from contrastive failure trajectories and greedily selects lines within a strict token budget. On bundled contrastive samples, measured recall improves from 0.0 to 1.0 (printed live by tests).

## 如何使用 / How to use

**中文**：

```python
from guide import optimize_guide, compress_with_guide

pairs = [
    {
        "lines": ["关键参数 timeout_ms=4500", "普通闲聊 filler words ...", "更多杂记 ..."],
        "needles": ["timeout_ms=4500"],
    }
]
opt = optimize_guide(pairs, budget_tokens=8, epochs=8)
res = compress_with_guide(pairs[0]["lines"], budget_tokens=8, guide=opt["guide"])
```

**English**: `optimize_guide(pairs, budget_tokens)` returns learned `guide` plus `before` / `after` recall; `compress_with_guide(lines, budget_tokens, guide)` returns compressed text within budget.

## 能力与边界 / Scope and limits

**中文**：优化的是离线**特征 token 权重指南**，**不是** ACON 原论文中用 LLM 改写自然语言压缩提示的方法，也不做 LoRA 蒸馏小模型；`needles` 标签需由调用方提供，样本分布与测试分布差异大时泛化会下降（`guide` 权重只对见过的 token 有效）。分数是确定性 token 代理计数，不是模型 tokenizer 数。

**English**: Learns feature token weights, not LLM natural-language prompts, and does not distill neural models. Generalization depends on shared tokens between training contrastive pairs and test lines.

## 单独使用 / Standalone use

**中文**：克隆即可用，零第三方依赖。运行 `python test_guide.py`。

**English**: Clone and use with zero dependencies. Run `python test_guide.py`.

## 与其他 Axima 技术的关系 / Relation

与 `axima-compress-quality`（保真度评估）和 `axima-agent-prompt`（提示模板）互补，提供「对比失败轨迹驱动的特征保留权重」层。系列总览见 https://github.com/alanchan-io/Axima

## 免费 / Free

Axima 全系列完全免费 / The entire Axima series is free. 纯标准库、零依赖。

## 许可 / License

MIT © 2026 alanchan-io
