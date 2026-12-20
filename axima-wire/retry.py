# -*- coding: utf-8 -*-
"""逾时重试与尖离峰退避 / Timeout retry and off-peak backoff

提供 RetryPolicy：指数退避 + 抖动，并识别限流错误自动加长退避。
Provides RetryPolicy: exponential backoff with jitter, automatically
lengthening the delay for rate-limit errors.

只依赖标准库，休眠与随机函数均可注入以便测试。
Depends only on the standard library; sleep and random functions are injectable for tests.
"""

import random
import time


class RateLimitError(Exception):
    """限流错误（HTTP 429 或等价）/ Rate-limit error (HTTP 429 or equivalent)."""

    def __init__(self, message="rate limited", retry_after=None):
        super().__init__(message)
        self.retry_after = retry_after


class RetryPolicy:
    """重试策略 / Retry policy.

    max_retries: 额外重试次数 / number of extra retries
    base_delay: 初始退避秒数 / initial backoff in seconds
    max_delay: 退避上限秒数 / backoff cap in seconds
    jitter: 是否加入随机抖动 / whether to apply random jitter
    rate_limit_factor: 限流时退避倍率 / backoff multiplier for rate limits
    sleep_func: 可注入的休眠函数，便于测试 / injectable sleep function for tests
    random_func: 可注入的随机函数，便于测试 / injectable random function for tests
    """

    def __init__(self, max_retries=3, base_delay=0.5, max_delay=30.0,
                 jitter=True, rate_limit_factor=5.0, sleep_func=None,
                 random_func=None):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.jitter = jitter
        self.rate_limit_factor = rate_limit_factor
        self._sleep = sleep_func or time.sleep
        self._random = random_func or random.random

    @staticmethod
    def _is_rate_limit(exc):
        """判断异常是否为限流错误 / Tell whether an exception is a rate-limit error."""
        if isinstance(exc, RateLimitError):
            return True
        code = getattr(exc, "status_code", None)
        if code is None:
            code = getattr(exc, "code", None)
        if code == 429:
            return True
        msg = str(exc).lower()
        return ("429" in msg) or ("rate limit" in msg) or ("ratelimit" in msg)

    def _delay_for(self, attempt, exc):
        """计算第 attempt 次失败后的退避秒数 / Compute backoff after attempt-th failure."""
        delay = min(self.base_delay * (2 ** attempt), self.max_delay)
        if self._is_rate_limit(exc):
            delay = min(delay * self.rate_limit_factor, self.max_delay)
            retry_after = getattr(exc, "retry_after", None)
            if isinstance(retry_after, (int, float)) and retry_after > 0:
                delay = max(delay, min(retry_after, self.max_delay))
        if self.jitter:
            # 半抖动：延迟落在 [0.5x, 1.0x] 区间 / half jitter: delay in [0.5x, 1.0x]
            delay *= (0.5 + 0.5 * self._random())
        return delay

    def execute(self, fn):
        """执行 fn，失败时按策略退避重试 / Run fn, retrying with backoff on failure.

        fn 为无参可调用对象；成功时返回其结果，重试耗尽后抛出最后的异常。
        fn is a zero-argument callable; returns its result on success and
        re-raises the last exception once retries are exhausted.
        """
        last_exc = None
        for attempt in range(self.max_retries + 1):
            try:
                return fn()
            except Exception as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    raise
                self._sleep(self._delay_for(attempt, exc))
        raise last_exc
