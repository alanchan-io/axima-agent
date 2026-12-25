<div align="center"><img src="https://raw.githubusercontent.com/axima-io/.github/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-livelock · 上下文压缩死循环外部监控器

复刻论文 pi harness「触发线小于工作集导致反复压缩重读」机制的诊断函数，并提供外部行为监控器：识别严格重复的「读 → 压 → 重读」活锁并熔断干预，只在环境验证的真实进展时重置。

## 这是什么 / What is it

**中文**：参照论文 *Self-Induced Livelock in LLM Agent Harnesses*（arXiv:2612.29384，CMU 与旧金山州立大学）。论文发现：harness 若把压缩触发线定为 `window - reserve` 且低于当前任务最小工作集，就会把模型必需的文件内容压成摘要，模型重读后再次触发压缩（实测某框架在 180 秒内压缩 2,731 次、重复读文件 2,730 次）。本模块提供 `working_set_diagnosis` 检查触发线与工作集的关系，以及 `LivelockMonitor` 外部监控器：检测严格重复的含压缩周期并给出 `intervene` 与具体处置建议；只有 `verified_progress=True`（环境验证到的进展）才重置熔断器。

**English**: Implements working-set vs. compaction-trigger diagnosis and an external livelock monitor for agent harnesses. Intervenes only on strictly repeating compaction/read cycles containing `compact`; only environment-verified progress resets the circuit breaker. High compaction counts without a repeating pattern emit warnings, not kills.

## 如何使用 / How to use

**中文**：

```python
from livelock import LivelockMonitor, working_set_diagnosis

diag = working_set_diagnosis(working_set_tokens=25303, window_tokens=40000, reserve_tokens=16384)
# diag["fits"] == False, diag["trigger_tokens"] == 23616

mon = LivelockMonitor(max_unit=4, min_repeats=3)
verdict = mon.record("compact")
# verdict["decision"] in ("continue", "intervene")
```

**English**: `working_set_diagnosis(...)` returns `trigger_tokens`, `fits`, `deficit_tokens`, `max_safe_reserve_tokens`; `mon.record(kind, target, verified_progress=...)` returns `decision` and intervention recommendations.

## 能力与边界 / Scope and limits

**中文**：监控器看到的是外部动作序列，看不到模型内部思考；若死锁周期长度超过 `max_unit`、或每轮参数稍微变化使字符串不同但语义相同，可能漏检。反之，若任务本身合法地周期性重读同一批文件做检查，可能误报，因此把 `min_repeats` 设大、并在真实写入成功时传 `verified_progress=True` 可降低误报。

**English**: Monitors exact (kind, target) action tuples. Very long or slightly varying cycles can evade exact matching. Tune `min_repeats` for workloads with legitimate periodic reads.

## 单独使用 / Standalone use

**中文**：克隆即可用，零第三方依赖。运行 `python test_livelock.py`。

**English**: Clone and use with zero dependencies. Run `python test_livelock.py`.

## 与其他 Axima 技术的关系 / Relation

与 `axima-agent-guard`（权限与动作守卫）和 `axima-ops`（retry/熔断模块）互补，专门针对**压缩触发器引发的活动循环**提供外部熔断。系列总览见 https://github.com/alanchan-io/Axima

## 免费 / Free

Axima 全系列完全免费 / The entire Axima series is free. 纯标准库、零依赖。

## 许可 / License

MIT © 2026 alanchan-io
