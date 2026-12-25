<div align="center"><img src="https://raw.githubusercontent.com/axima-io/.github/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-replay · 离线回放触发策略优化

针对「何时压缩」决策做离线轨迹回放与网格策略搜索，诚实区分训练集与留出验证集表现；不伪造 GRPO/强化学习训练。

## 这是什么 / What is it

**中文**：参照论文 *AutoCompact: Learning When to Compact Context in Long-Horizon Coding Agents*（arXiv:2610.02163）提出的「何时压缩（When）／保留什么（What）／如何续作（How）」三决策框架，本模块聚焦纯规则离线回放能验证的「何时」：在记录好的任务轨迹上回放不同触发阈值 `threshold_tokens`、保留尾长 `tail_steps` 与阶段收尾压缩开关 `compact_on_phase_done`，以「任务成功率优先、累计输入 token 成本次之、压缩次数再次之」的字典序选优。`validation_tasks` 单独报告留出集指标，防止拿训练集数字虚报泛化能力。

**English**: Deterministic offline replay search over compaction trigger policies (threshold, tail length, phase-done trigger). Selects on training task success rate with tie-breaks on cumulative token cost and compaction count, and reports held-out validation metrics separately. Pure stdlib, no RL training.

## 如何使用 / How to use

**中文**：

```python
from replay import simulate_policy, fit_policy

tasks = [
    {"name": "t1", "steps": [{"tokens": 30, "phase_done": False, "text": "..."}], "gold_needles": ["..."]}
]
res = fit_policy(tasks, candidate_thresholds=[80, 150], candidate_tails=[1, 2], validation_tasks=val_tasks)
print(res["best_policy"], res["train"], res["validation"])
```

**English**: `simulate_policy(task, threshold_tokens, tail_steps, compact_on_phase_done=False)` returns a single trace replay result.

## 能力与边界 / Scope and limits

**中文**：这是确定性策略参数网格搜索，**不是** AutoCompact 的 SFT+GRPO 训练；「任务成功」定义为最终上下文仍含全部 `gold_needles`，模拟的是「历史被丢弃后模型拿不到关键信息」这一因果机制，不等于真实 LLM 推理结果。网格大小线性于参数组合数，候选集过大时运行时间会增加。

**English**: Grid search over heuristic policies, not RL fine-tuning. Task success is defined by needle retention after replay compaction.

## 单独使用 / Standalone use

**中文**：克隆即可用，零第三方依赖。运行 `python test_replay.py`。

**English**: Clone and use with zero dependencies. Run `python test_replay.py`.

## 与其他 Axima 技术的关系 / Relation

与 `axima-benchmark`（压缩保真度测量）、`axima-agent-bench`（Agent 基准）和 `axima-agent-eval` 协同，提供「策略参数离线选优」能力。系列总览见 https://github.com/alanchan-io/Axima

## 免费 / Free

Axima 全系列完全免费 / The entire Axima series is free. 纯标准库、零依赖。

## 许可 / License

MIT © 2026 alanchan-io
