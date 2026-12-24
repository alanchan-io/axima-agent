"""axima-agent-harness 的 MCP 工具 / MCP tools. handler 返回 JSON 字符串。"""

from __future__ import annotations

import json
from typing import Any

from harness import count_tokens, legacy_estimate_tokens, run_eval, verify_result


def _tokens(args: dict) -> str:
    text = args.get("text", "")
    return json.dumps({
        "cjk_tokens": count_tokens(text),
        "legacy_tokens": legacy_estimate_tokens(text),
    }, ensure_ascii=False)


def _eval(args: dict) -> str:
    raw_cases = args.get("cases") or []
    cases = []
    for item in raw_cases:
        cases.append((item.get("name", "case"), item.get("input", ""), lambda o, kw=item: kw.get("expect", "") in str(o)))
    if not cases:
        cases = [
            ("压缩", "Axima 可验证压缩", lambda o: "压缩" in str(o)),
            ("检索", "Axima 使用 BM25 检索", lambda o: "BM25" in str(o)),
        ]
    candidate = lambda x: str(x)
    result = run_eval(cases, candidate, args.get("corpus_fingerprint", ""))
    return json.dumps({**result.to_dict(), "verified": verify_result(result)}, ensure_ascii=False)


def register(server: Any) -> None:
    from mcp import Tool

    server.register(Tool(
        "harness_tokens",
        "CJK 感知 token 计数（中文按字/英文按词）",
        {"type": "object", "properties": {"text": {"type": "string"}}},
        _tokens,
    ))
    server.register(Tool(
        "harness_eval",
        "跑评测并输出带凭证的可验证结果",
        {"type": "object", "properties": {
            "cases": {"type": "array", "items": {"type": "object"}},
            "corpus_fingerprint": {"type": "string"},
        }},
        _eval,
    ))
