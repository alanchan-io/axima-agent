"""axima-agent-redact 的 MCP 工具 / MCP tools for axima-agent-redact.

handler 返回 JSON 字符串（axima-mcp 用 str(result) 包装）。
Agent 送礼数据给 LLM 前可通过 tools/call 调 redact_text / redact_report。
"""

from __future__ import annotations

import json
import os
from typing import Any

from redact import redact


def _corpus_path() -> str:
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        here = os.path.join(os.path.dirname(os.getcwd()), "axima-agent-redact")
    return os.path.join(here, "corpus.txt")


def _default_text() -> str:
    with open(_corpus_path(), "r", encoding="utf-8") as handle:
        return handle.read()


def _redact_text(args: dict) -> str:
    text = args.get("text", _default_text())
    reversible = bool(args.get("reversible", False))
    cleaned, report = redact(text, reversible=reversible)
    return json.dumps({"cleaned": cleaned, "report": report.to_dict()}, ensure_ascii=False)


def _redact_report(args: dict) -> str:
    text = args.get("text", _default_text())
    _, report = redact(text)
    return json.dumps(report.to_dict(), ensure_ascii=False)


def register(server: Any) -> None:
    from mcp import Tool

    server.register(Tool(
        "redact_text",
        "脱敏文本中的密钥/token/PII，返回脱敏后文本与统计（默认不可逆）",
        {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "reversible": {"type": "boolean"},
            },
        },
        _redact_text,
    ))
    server.register(Tool(
        "redact_report",
        "仅统计文本中各类敏感信息数量，不返回脱敏后文本",
        {"type": "object", "properties": {"text": {"type": "string"}}},
        _redact_report,
    ))
