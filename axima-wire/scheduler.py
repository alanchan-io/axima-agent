# -*- coding: utf-8 -*-
"""尖离峰排程与简单任务路由 / Peak/off-peak scheduling and simple task routing

用滑动窗口统计请求频率，结合可选的高峰时段判断当前是否尖峰，
并在尖峰时把简单任务路由到便宜快速的模型层。
Uses a sliding window to count request frequency, optionally combined with
peak hours, and routes simple tasks to a cheap/fast model tier during peaks.

时钟可注入以便测试 / The clock is injectable for testing.
"""

import datetime
from collections import deque


class PeakScheduler:
    """尖离峰排程器 / Peak/off-peak scheduler.

    window_seconds: 滑动窗口长度（秒）/ sliding window length in seconds
    threshold: 窗口内请求数达到该值即视为尖峰 / request count that marks a peak
    peak_hours: 视为尖峰的小时列表（0-23），可选 / list of peak hours (0-23), optional
    clock: 返回 datetime 的可注入函数，便于测试 / injectable clock returning datetime
    """

    def __init__(self, window_seconds=60, threshold=10, peak_hours=None, clock=None):
        self.window_seconds = window_seconds
        self.threshold = threshold
        self.peak_hours = set(peak_hours or [])
        self._clock = clock or datetime.datetime.now
        self._requests = deque()

    def _prune(self, now):
        """丢弃窗口外的请求记录 / Drop request records outside the window."""
        cutoff = now - datetime.timedelta(seconds=self.window_seconds)
        while self._requests and self._requests[0] < cutoff:
            self._requests.popleft()

    def record(self):
        """记录一次请求 / Record one request."""
        now = self._clock()
        self._requests.append(now)
        self._prune(now)

    def should_defer(self):
        """当前是否处于尖峰（应延后/降级）/ Whether currently in a peak (should defer)."""
        now = self._clock()
        self._prune(now)
        if self.peak_hours and now.hour in self.peak_hours:
            return True
        return len(self._requests) >= self.threshold

    @staticmethod
    def _is_simple(task):
        """判断任务是否简单 / Tell whether a task is simple.

        支持 dict（simple / complexity / tokens 键）或短字符串。
        Accepts a dict (simple / complexity / tokens keys) or a short string.
        """
        if isinstance(task, dict):
            if "simple" in task:
                return bool(task["simple"])
            complexity = task.get("complexity")
            if isinstance(complexity, (int, float)):
                return complexity <= 2
            tokens = task.get("tokens")
            if isinstance(tokens, (int, float)):
                return tokens < 256
            return False
        if isinstance(task, str):
            return len(task) < 160
        return False

    def route(self, task):
        """为任务选择模型层 / Choose a model tier for a task.

        尖峰时简单任务返回 "fast"（便宜快模型），否则返回 "standard"。
        During peaks, simple tasks get "fast" (cheap/fast model); otherwise
        "standard" is returned.
        """
        self.record()
        if self.should_defer() and self._is_simple(task):
            return "fast"
        return "standard"
