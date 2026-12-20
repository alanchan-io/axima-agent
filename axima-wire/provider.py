# -*- coding: utf-8 -*-
"""统一模型调用层 / Unified model provider layer

将 Ollama 与 OpenAI 兼容 API 的请求/响应格式差异封装在 WireClient 之后，
向调用方提供统一的 chat() 文本接口。
Wraps request/response differences between Ollama and OpenAI-compatible APIs
behind WireClient, exposing a unified chat() text interface.

仅使用 Python 标准库；网络传输可通过 transport 注入以便测试。
Uses only the Python standard library; the network transport is injectable for tests.
"""

import json
import urllib.request

from stream import parse_sse_stream


class WireError(Exception):
    """模型调用失败 / Model call failure."""


class WireClient:
    """统一模型客户端 / Unified model client.

    支持两种后端 / Supports two backends:
      - "ollama": 本地 HTTP 服务，默认 http://localhost:11434，端点 /api/chat
      - "openai-compatible": 任意 OpenAI 兼容 API，端点 /v1/chat/completions

    transport 为可调用对象 transport(request, timeout) -> bytes，
    注入后即可在不访问真实网络的情况下测试。
    transport is a callable transport(request, timeout) -> bytes; injecting it
    allows testing without touching the real network.
    """

    def __init__(self, backend="ollama", model=None, api_base_url=None,
                 api_key="", timeout=120, transport=None, retry_policy=None):
        if backend not in ("ollama", "openai-compatible"):
            raise ValueError("backend must be 'ollama' or 'openai-compatible'")
        self.backend = backend
        self.model = model or ("llama3" if backend == "ollama" else "gpt-3.5-turbo")
        self.api_key = api_key
        self.timeout = timeout
        self.retry_policy = retry_policy
        self._transport = transport or self._default_transport

        if backend == "ollama":
            self.base_url = (api_base_url or "http://localhost:11434").rstrip("/")
        else:
            self.base_url = (api_base_url or "").rstrip("/")

    # ---------- 内部工具 / internal helpers ----------

    @staticmethod
    def _default_transport(request, timeout):
        """使用 urllib 发送请求的默认传输实现。
        Default transport implementation using urllib."""
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            return resp.read()

    def _chat_url(self):
        """构造 chat 端点 URL / Build the chat endpoint URL."""
        if self.backend == "ollama":
            return self.base_url + "/api/chat"
        base = self.base_url
        if not base.endswith("/v1"):
            base = base + "/v1"
        return base + "/chat/completions"

    def _build_payload(self, messages, model, temperature, max_tokens, stream):
        """根据后端构造请求体 / Build the request body per backend."""
        model = model or self.model
        if self.backend == "ollama":
            return {
                "model": model,
                "messages": messages,
                "stream": stream,
                "options": {
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            }
        return {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": stream,
        }

    def _build_request(self, payload, stream):
        """构造 urllib Request / Build the urllib Request."""
        headers = {"Content-Type": "application/json"}
        if self.backend == "openai-compatible" and self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        if stream:
            headers["Accept"] = "text/event-stream"
        return urllib.request.Request(
            self._chat_url(),
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )

    def _parse_response(self, raw, stream):
        """把响应字节解析成统一文本 / Parse response bytes into unified text."""
        text = raw.decode("utf-8", errors="replace")
        if stream:
            deltas = parse_sse_stream(text.splitlines())
            return "".join(deltas)
        try:
            obj = json.loads(text)
        except (ValueError, TypeError) as exc:
            raise WireError("invalid JSON response") from exc
        if self.backend == "ollama":
            try:
                return obj["message"]["content"]
            except (KeyError, TypeError) as exc:
                raise WireError("unexpected Ollama response shape") from exc
        try:
            return obj["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise WireError("unexpected OpenAI response shape") from exc

    def _call(self, messages, model, temperature, max_tokens, stream):
        """执行一次请求并解析 / Perform one request and parse it."""
        payload = self._build_payload(messages, model, temperature, max_tokens, stream)
        request = self._build_request(payload, stream)
        try:
            raw = self._transport(request, self.timeout)
        except Exception as exc:
            raise WireError("transport failed: %s" % exc) from exc
        return self._parse_response(raw, stream)

    # ---------- 公共接口 / public API ----------

    def chat(self, messages, model=None, temperature=0.3, max_tokens=1024, stream=False):
        """发起对话并返回统一文本 / Send a chat request and return unified text.

        stream=True 时会请求流式响应并把增量拼接为完整文本返回；
        无论 stream 取值如何，返回值都是字符串。
        With stream=True the API is asked to stream and the deltas are joined
        into the full text; the return value is always a string.
        """
        def invoke():
            return self._call(messages, model, temperature, max_tokens, stream)

        if self.retry_policy is not None:
            return self.retry_policy.execute(invoke)
        return invoke()
