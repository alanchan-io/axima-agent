<div align="center"><img src="https://raw.githubusercontent.com/axima-io/.github/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-probe · 规则探针与子任务边界压缩

参照 SelfCompact：不按固定步数硬压，而是用规则评审探针判断「子任务是否收束」，只在闭合边界压缩，保留原始任务与最近若干步原文。

## 这是什么 / What is it

**中文**：参照论文 *Self-Compacting Language Model Agents*（arXiv:2606.23525，NeurIPS 2026，代码 `tianjianl/selfcompact`）：固定间隔或固定长度触发的粗暴压缩，会在推理尚未闭合时砍掉关键线索。SelfCompact 在保留的 KV cache 上用 rubric 探针自评子任务是否完结，再触发压缩。本模块在纯标准库、零 LLM 的设定下实现对应的**规则探针**：检查必需关键词、必需正则、最近窗口是否无报错、最小步数，全部满足（或达到 `pass_threshold`）才允许压缩；压缩后保留 `Task:` 原文、`# Subtask Summary` 摘要要点与最近 `keep_last_steps` 步原文。

**English**: Pure-stdlib, rule-based counterpart of SelfCompact's rubric-probe boundary compaction. Only compresses when the rubric converges AND context exceeds budget, keeping the original task string, extracted summary bullets, and verbatim recent steps. Never compacts prematurely even over budget.

## 如何使用 / How to use

**中文**：

```python
from probe import selfcompact, evaluate_rubric

rubric = {
    "required_keywords": ["config_prod.yaml", "timeout_ms"],
    "forbid_recent_error": True,
    "recent_window": 2,
    "min_steps": 3,
}
res = selfcompact(task, steps, rubric, budget_chars=500, keep_last_steps=2)
if res["compacted"]:
    context = res["text"]
```

**English**: `evaluate_rubric(steps, rubric)` scores probes in `[0, 1]`; `selfcompact(task, steps, rubric, ...)` returns `compacted`, `reason`, `rubric`, and `text`.

## 能力与边界 / Scope and limits

**中文**：探针是调用方给出的**显式规则**（关键词/正则/错误标记），不是 SelfCompact 原论文中利用模型 KV cache 做的自评，因此只能识别规则写明的收束条件；规则写得不对时模块会如实按规则执行（宁可不压也不乱压）。摘要要点抽取为原句截取，不做改写。

**English**: Probes are explicit caller-supplied rules, not KV-cache self-evaluation. Extraction is verbatim, not abstractive summarization.

## 单独使用 / Standalone use

**中文**：克隆即可用，零第三方依赖。运行 `python test_probe.py`。

**English**: Clone and use with zero dependencies. Run `python test_probe.py`.

## 与其他 Axima 技术的关系 / Relation

与 `axima-agent-flow`（流程状态）和 `axima-agent-harness`（运行时脚手架）配合，提供「何时可安全压缩」的显式判定层。系列总览见 https://github.com/alanchan-io/Axima

## 免费 / Free

Axima 全系列完全免费 / The entire Axima series is free. 纯标准库、零依赖。

## 许可 / License

MIT © 2026 alanchan-io
