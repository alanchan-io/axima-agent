# -*- coding: utf-8 -*-
"""axima-wire 统一测试入口 / Unified test entry for axima-wire

所有测试均使用模拟/注入，不依赖真实网络或 API。
All tests use mocks/injection and never touch real networks or APIs.

运行 / Run: py test_wire.py
"""

import datetime
import json
import sys
import unittest

from provider import WireClient, WireError
from retry import RetryPolicy, RateLimitError
from scheduler import PeakScheduler
from stream import parse_sse_stream


def _raise(exc):
    """抛出给定异常（便于在 lambda 中使用）/ Raise the given exception."""
    raise exc


class FakeTransport:
    """可注入的假传输 / Injectable fake transport."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, request, timeout):
        self.calls.append({"request": request, "timeout": timeout})
        index = len(self.calls) - 1
        if index >= len(self.responses):
            raise AssertionError("unexpected extra transport call")
        return self.responses[index]


class ProviderTests(unittest.TestCase):
    """WireClient 统一调用测试 / WireClient unified call tests."""

    def test_ollama_chat(self):
        transport = FakeTransport([
            b'{"message":{"role":"assistant","content":"hello ollama"}}',
        ])
        client = WireClient(backend="ollama", model="llama3", transport=transport)
        out = client.chat([{"role": "user", "content": "hi"}])
        self.assertEqual(out, "hello ollama")
        req = transport.calls[0]["request"]
        self.assertTrue(req.full_url.endswith("/api/chat"))
        payload = json.loads(req.data.decode("utf-8"))
        self.assertEqual(payload["model"], "llama3")
        self.assertEqual(payload["options"]["num_predict"], 1024)
        self.assertAlmostEqual(payload["options"]["temperature"], 0.3)

    def test_openai_compatible_chat(self):
        transport = FakeTransport([
            b'{"choices":[{"message":{"role":"assistant","content":"hello openai"}}]}',
        ])
        client = WireClient(
            backend="openai-compatible", model="gpt-x",
            api_base_url="https://api.example.com/v1", api_key="k",
            transport=transport,
        )
        out = client.chat([{"role": "user", "content": "hi"}],
                          temperature=0.7, max_tokens=50)
        self.assertEqual(out, "hello openai")
        req = transport.calls[0]["request"]
        self.assertTrue(req.full_url.endswith("/v1/chat/completions"))
        payload = json.loads(req.data.decode("utf-8"))
        self.assertEqual(payload["max_tokens"], 50)
        self.assertEqual(payload["temperature"], 0.7)
        self.assertEqual(req.get_header("Authorization"), "Bearer k")

    def test_openai_base_without_v1(self):
        transport = FakeTransport([b'{"choices":[{"message":{"content":"ok"}}]}'])
        client = WireClient(backend="openai-compatible",
                            api_base_url="https://api.example.com", transport=transport)
        self.assertEqual(client.chat([]), "ok")
        self.assertTrue(transport.calls[0]["request"].full_url.endswith("/v1/chat/completions"))

    def test_model_override(self):
        transport = FakeTransport([b'{"message":{"content":"ok"}}'])
        client = WireClient(backend="ollama", model="default", transport=transport)
        client.chat([], model="override")
        payload = json.loads(transport.calls[0]["request"].data.decode("utf-8"))
        self.assertEqual(payload["model"], "override")

    def test_stream_chat(self):
        body = (
            b'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n'
            b'data: {"choices":[{"delta":{"content":"lo"}}]}\n\n'
            b'data: [DONE]\n\n'
        )
        transport = FakeTransport([body])
        client = WireClient(backend="openai-compatible",
                            api_base_url="https://api.example.com/v1", transport=transport)
        self.assertEqual(client.chat([], stream=True), "Hello")
        payload = json.loads(transport.calls[0]["request"].data.decode("utf-8"))
        self.assertTrue(payload["stream"])

    def test_retry_policy_integration(self):
        transport = FakeTransport([
            b'{"message":{"content":"first"}}',
            b'{"message":{"content":"second"}}',
        ])
        sleeps = []
        policy = RetryPolicy(max_retries=1, base_delay=0.1, jitter=False,
                             sleep_func=sleeps.append)
        client = WireClient(backend="ollama", transport=transport, retry_policy=policy)
        self.assertEqual(client.chat([]), "first")
        self.assertEqual(client.chat([]), "second")
        self.assertEqual(len(transport.calls), 2)

    def test_invalid_backend(self):
        with self.assertRaises(ValueError):
            WireClient(backend="unknown")

    def test_transport_error_wrapped(self):
        def boom(request, timeout):
            raise OSError("network down")
        client = WireClient(backend="ollama", transport=boom)
        with self.assertRaises(WireError):
            client.chat([])


class StreamTests(unittest.TestCase):
    """串流解析测试 / Stream parsing tests."""

    def test_openai_sse(self):
        lines = [
            'data: {"choices":[{"delta":{"content":"Hi"}}]}\n',
            "",
            "data: [DONE]\n",
        ]
        self.assertEqual(parse_sse_stream(lines), ["Hi"])

    def test_ollama_native(self):
        lines = [
            '{"message":{"content":"Hel"}}',
            '{"message":{"content":"lo"}}',
        ]
        self.assertEqual(parse_sse_stream(lines), ["Hel", "lo"])

    def test_ignores_malformed(self):
        lines = [
            "not json",
            "data: {\"bad\": 1}",
            "data: {\"choices\":[{\"delta\":{\"content\":\"x\"}}]}",
        ]
        self.assertEqual(parse_sse_stream(lines), ["x"])


class RetryTests(unittest.TestCase):
    """重试策略测试 / Retry policy tests."""

    def test_retry_then_success(self):
        delays = []
        policy = RetryPolicy(max_retries=3, base_delay=0.1, max_delay=5.0,
                             jitter=False, sleep_func=delays.append)
        state = {"n": 0}

        def flaky():
            state["n"] += 1
            if state["n"] < 3:
                raise RuntimeError("fail")
            return "ok"

        self.assertEqual(policy.execute(flaky), "ok")
        self.assertEqual(state["n"], 3)
        self.assertEqual(delays, [0.1, 0.2])

    def test_exhausts_retries(self):
        delays = []
        policy = RetryPolicy(max_retries=2, base_delay=0.1, max_delay=5.0,
                             jitter=False, sleep_func=delays.append)
        state = {"n": 0}

        def always():
            state["n"] += 1
            raise RuntimeError("fail")

        with self.assertRaises(RuntimeError):
            policy.execute(always)
        self.assertEqual(state["n"], 3)
        self.assertEqual(len(delays), 2)

    def test_rate_limit_longer_backoff(self):
        normal = []
        limited = []
        p1 = RetryPolicy(max_retries=1, base_delay=1.0, max_delay=100.0,
                         jitter=False, sleep_func=normal.append)
        p2 = RetryPolicy(max_retries=1, base_delay=1.0, max_delay=100.0,
                         jitter=False, sleep_func=limited.append)
        with self.assertRaises(RuntimeError):
            p1.execute(lambda: _raise(RuntimeError("fail")))
        with self.assertRaises(RateLimitError):
            p2.execute(lambda: _raise(RateLimitError("429")))
        self.assertEqual(normal, [1.0])
        self.assertEqual(limited, [5.0])

    def test_max_delay_cap(self):
        delays = []
        policy = RetryPolicy(max_retries=3, base_delay=1.0, max_delay=2.5,
                             jitter=False, sleep_func=delays.append)
        with self.assertRaises(RuntimeError):
            policy.execute(lambda: _raise(RuntimeError("fail")))
        self.assertEqual(delays, [1.0, 2.0, 2.5])

    def test_jitter_bounds(self):
        delays = []
        policy = RetryPolicy(max_retries=1, base_delay=1.0, max_delay=10.0,
                             jitter=True, random_func=lambda: 1.0,
                             sleep_func=delays.append)
        with self.assertRaises(RuntimeError):
            policy.execute(lambda: _raise(RuntimeError("fail")))
        self.assertEqual(delays, [1.0])


class SchedulerTests(unittest.TestCase):
    """尖离峰排程测试 / Peak/off-peak scheduler tests."""

    def test_should_defer_by_frequency(self):
        now = datetime.datetime(2026, 1, 1, 3, 0, 0)  # 非高峰小时 / off-peak hour
        scheduler = PeakScheduler(window_seconds=60, threshold=3,
                                  peak_hours=[9, 10], clock=lambda: now)
        self.assertFalse(scheduler.should_defer())
        scheduler.record()
        scheduler.record()
        self.assertFalse(scheduler.should_defer())
        scheduler.record()
        self.assertTrue(scheduler.should_defer())

    def test_should_defer_by_peak_hour(self):
        now = datetime.datetime(2026, 1, 1, 9, 0, 0)
        scheduler = PeakScheduler(window_seconds=60, threshold=100,
                                  peak_hours=[9, 10], clock=lambda: now)
        self.assertTrue(scheduler.should_defer())

    def test_sliding_window_prunes(self):
        times = iter([
            datetime.datetime(2026, 1, 1, 3, 0, 0),
            datetime.datetime(2026, 1, 1, 3, 0, 1),
            datetime.datetime(2026, 1, 1, 3, 0, 2),
            datetime.datetime(2026, 1, 1, 3, 0, 3),
            datetime.datetime(2026, 1, 1, 3, 2, 0),
        ])
        scheduler = PeakScheduler(window_seconds=30, threshold=2,
                                  clock=lambda: next(times))
        scheduler.record()
        scheduler.record()
        scheduler.record()
        self.assertTrue(scheduler.should_defer())
        self.assertFalse(scheduler.should_defer())

    def test_route_simple_task_during_peak(self):
        now = datetime.datetime(2026, 1, 1, 9, 0, 0)
        scheduler = PeakScheduler(window_seconds=60, threshold=100,
                                  peak_hours=[9], clock=lambda: now)
        self.assertEqual(scheduler.route({"complexity": 1}), "fast")
        self.assertEqual(scheduler.route({"complexity": 5}), "standard")

    def test_route_off_peak(self):
        now = datetime.datetime(2026, 1, 1, 3, 0, 0)
        scheduler = PeakScheduler(window_seconds=60, threshold=100,
                                  peak_hours=[9], clock=lambda: now)
        self.assertEqual(scheduler.route({"complexity": 1}), "standard")


if __name__ == "__main__":
    suite = unittest.TestLoader().loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        print("[PASS] axima-wire all tests passed")
    else:
        sys.exit(1)
