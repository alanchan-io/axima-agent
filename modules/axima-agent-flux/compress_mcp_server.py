# -*- coding: utf-8 -*-
"""Axima 压缩 MCP 服务器 / Axima Compression MCP Server

把 Axima 的确定性压缩暴露成 MCP 工具，让任何支持 MCP 的 Agent 调用：
- Claude Code、DSH、Axima Agent 都可以挂载。

工具 / Tools:
- axima_compress(text, ratio)    压缩文本，ratio 为保留比例（0.8/0.5/0.3）
- axima_compress_messages(json)  压缩消息列表（JSON 字符串）

用法 / Usage:
  py compress_mcp_server.py
  然后在 Agent 的 MCP 配置里加：
  {"mcpServers": {"axima-compress": {"command": "py", "args": ["<abs>/compress_mcp_server.py"]}}}
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "agent"))

from py_compress import compress as py_compress  # noqa: E402
from token_counter import estimate_tokens  # noqa: E402

SERVER_NAME = "axima-compress"
VERSION = "1.0.0"

TOOLS = [
    {
        "name": "axima_compress",
        "description": "用 Axima 确定性算法压缩文本。ratio=保留比例(0.8/0.5/0.3)，越小压缩越狠。返回压缩后文本和统计。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "要压缩的文本"},
                "ratio": {"type": "number", "description": "保留比例 0.8/0.5/0.3，默认 0.5", "default": 0.5},
            },
            "required": ["text"],
        },
    },
    {
        "name": "axima_compress_messages",
        "description": "压缩消息列表（JSON 字符串数组，每个含 role/content/turn）。返回摘要。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "messages_json": {"type": "string", "description": "消息列表的 JSON 字符串"},
            },
            "required": ["messages_json"],
        },
    },
]


def _compress_text(text, ratio):
    """压缩纯文本：转成单条消息，按 ratio 控制句数。"""
    msgs = [{"role": "user", "content": text, "turn": 1}]
    # 估算句子数：ratio 越小保留越少
    sent_count = max(1, sum(1 for c in text if c in "。！？;；"))
    max_sentences = max(1, int(sent_count * ratio))
    result = py_compress(msgs, max_sentences=max_sentences)
    before = estimate_tokens(text)
    after = estimate_tokens(result["summary"])
    return {
        "summary": result["summary"],
        "tokens_before": before,
        "tokens_after": after,
        "compression_ratio": round(after / before, 3) if before else 0,
    }


def _compress_messages(messages_json):
    try:
        msgs = json.loads(messages_json)
    except Exception as e:
        return {"error": "invalid JSON: " + str(e)}
    if not isinstance(msgs, list):
        return {"error": "messages_json must be a JSON array"}
    result = py_compress(msgs)
    return {"summary": result["summary"], "original_chars": result.get("original_chars", 0)}


def handle(request):
    """处理一个 JSON-RPC 请求，返回响应 dict。"""
    method = request.get("method")
    rid = request.get("id")
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "protocolVersion": "2024-11-05",
            "serverInfo": {"name": SERVER_NAME, "version": VERSION},
            "capabilities": {"tools": {}},
        }}
    if method == "notifications/initialized" or method == "initialized":
        return None  # 通知，无响应
    if method == "ping":
        return {"jsonrpc": "2.0", "id": rid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        params = request.get("params") or {}
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "axima_compress":
            out = _compress_text(args.get("text", ""), float(args.get("ratio", 0.5)))
        elif name == "axima_compress_messages":
            out = _compress_messages(args.get("messages_json", ""))
        else:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "unknown tool"}}
        return {"jsonrpc": "2.0", "id": rid, "result": {
            "content": [{"type": "text", "content": json.dumps(out, ensure_ascii=False)}],
        }}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "method not found"}}


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        resp = handle(req)
        if resp:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
