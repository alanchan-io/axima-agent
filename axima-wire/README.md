# axima-wire · 模型通讯与动态路由层 / Model Communication & Dynamic Routing Layer

统一封装不同模型 API 的格式差异、串流解析、逾时重试与尖离峰排程。
Unifies model API format differences, stream parsing, timeout retries and peak/off-peak scheduling.

纯 Python 3 标准库，零重依赖；所有网络交互均可注入模拟，测试不依赖真实 API。
Pure Python 3 standard library, zero heavy dependencies; all network interaction is injectable so tests never touch real APIs.

## 模块 / Modules

| 文件 / File | 说明 / Description |
| --- | --- |
| `provider.py` | `WireClient`：统一调用 Ollama（`/api/chat`）与 OpenAI 兼容 API（`/v1/chat/completions`），`chat()` 返回统一文本；支持超时与可注入 `transport`。 |
| `retry.py` | `RetryPolicy.execute(fn)`：指数退避 + 抖动，识别 429 / rate limit 自动加长退避，可配置 `max_retries` / `base_delay` / `max_delay`。 |
| `scheduler.py` | `PeakScheduler`：滑动窗口统计请求频率，结合可选高峰时段判断 `should_defer()`，`route(task)` 在尖峰时把简单任务切到 `fast` 层。 |
| `stream.py` | `parse_sse_stream(lines)`：解析 SSE `data:` 与 Ollama 原生逐行 JSON，提取文本增量。 |
| `test_wire.py` | 统一测试入口，全部通过打印 `[PASS] axima-wire all tests passed`。 |

## 快速开始 / Quick start

```python
from provider import WireClient
from retry import RetryPolicy
from scheduler import PeakScheduler

# 本地 Ollama / local Ollama
client = WireClient(backend="ollama", model="llama3")
text = client.chat([{"role": "user", "content": "你好"}])

# OpenAI 兼容 API（带重试）/ OpenAI-compatible API with retries
policy = RetryPolicy(max_retries=3, base_delay=0.5, max_delay=30)
api = WireClient(backend="openai-compatible",
                 api_base_url="https://api.example.com/v1",
                 api_key="sk-...", retry_policy=policy)
text = api.chat([{"role": "user", "content": "hi"}], stream=True)

# 尖离峰路由 / peak/off-peak routing
sched = PeakScheduler(window_seconds=60, threshold=10, peak_hours=[9, 10, 14])
tier = sched.route({"complexity": 1})   # 尖峰时返回 "fast" / returns "fast" during peaks
```

## 测试 / Tests

```bash
py test_wire.py
```

全部通过时输出 / On full success it prints:

```
[PASS] axima-wire all tests passed
```
