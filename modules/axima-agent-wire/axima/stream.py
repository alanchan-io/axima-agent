# -*- coding: utf-8 -*-
"""串流解析 / Stream parsing

解析 SSE（data: {...}）与 Ollama 原生逐行 JSON 串流，提取文本增量。
Parses SSE (data: {...}) and Ollama native line-delimited JSON streams,
extracting text deltas.

只依赖标准库 / Depends only on the standard library.
"""

import json

_DONE = "[DONE]"


def _extract_delta(obj):
    """从单个 JSON 对象中取出文本增量 / Extract a text delta from one JSON object.

    兼容 OpenAI 的 choices[0].delta.content 与 Ollama 的 message.content。
    Compatible with OpenAI's choices[0].delta.content and Ollama's message.content.
    """
    if not isinstance(obj, dict):
        return ""
    # OpenAI 流式格式 / OpenAI streaming format
    choices = obj.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            delta = first.get("delta")
            if isinstance(delta, dict):
                content = delta.get("content")
                if content:
                    return content
    # Ollama 流式 / 非流式格式 / Ollama streaming / non-streaming format
    message = obj.get("message")
    if isinstance(message, dict):
        content = message.get("content")
        if content:
            return content
    return ""


def parse_sse_stream(lines):
    """解析串流行并返回文本增量列表 / Parse stream lines into a list of text deltas.

    lines 可为任意可迭代的字符串行（含或不含换行符）。
    支持 SSE 的 data: 前缀、[DONE] 结束标记，以及 Ollama 的裸 JSON 行；
    空行与无法解析的行会被忽略。
    lines can be any iterable of string lines (with or without trailing newline).
    Supports SSE data: prefixes, the [DONE] sentinel, and bare Ollama JSON lines;
    empty and malformed lines are ignored.
    """
    deltas = []
    for raw_line in lines:
        if not isinstance(raw_line, str):
            continue
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("data:"):
            line = line[5:].strip()
        if not line or line == _DONE:
            continue
        try:
            obj = json.loads(line)
        except (ValueError, TypeError):
            continue
        delta = _extract_delta(obj)
        if delta:
            deltas.append(delta)
    return deltas
