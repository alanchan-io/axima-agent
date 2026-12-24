"""真实集成测试 / Real integration tests.

证明 axima-agent-redact 真正能被 Agent 通过 axima-cli / axima-mcp 调用。
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(PARENT, "axima-cli"))
sys.path.insert(0, os.path.join(PARENT, "axima-mcp"))


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


redact_cli = _load_module("redact_cli", os.path.join(HERE, "cli.py"))
redact_mcp = _load_module("redact_mcp", os.path.join(HERE, "mcp_tool.py"))


def test_cli_registered_and_dispatchable() -> None:
    from cli import CLI
    app = CLI()
    redact_cli.register(app)
    names = {c.name for c in app.commands}
    assert {"redact", "redact-check"} <= names


def test_cli_discover_finds_plugin() -> None:
    from cli import CLI
    app = CLI()
    registered = app.discover(PARENT)
    assert "redact" in registered, f"discover 未加载，注册到：{registered}"


def test_cli_redact_roundtrip() -> None:
    import contextlib
    import io
    from cli import CLI
    app = CLI()
    redact_cli.register(app)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = app.run(["axima", "redact"])
    assert code == 0
    data = json.loads(buf.getvalue())
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in data["cleaned"]
    assert data["report"]["total"] >= 8


def test_mcp_tools_registered_and_callable() -> None:
    from mcp import MCPServer
    server = MCPServer(name="axima-redact-test")
    redact_mcp.register(server)
    names = {tool.name for tool in server.tools}
    assert {"redact_text", "redact_report"} <= names

    result = server.handle({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "redact_text", "arguments": {"text": "key sk-abcdefghijklmnopqrstuvwxyz123456 and a@b.com"}},
    })
    data = json.loads(result["result"]["content"][0]["text"])
    assert "sk-abcdefghijklmnopqrstuvwxyz123456" not in data["cleaned"]
    assert "a@b.com" not in data["cleaned"]
    assert data["report"]["total"] == 2


def test_mcp_reversible_via_tool() -> None:
    from mcp import MCPServer
    server = MCPServer(name="axima-redact-test")
    redact_mcp.register(server)
    result = server.handle({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "redact_text", "arguments": {"text": "a@b.com", "reversible": True}},
    })
    data = json.loads(result["result"]["content"][0]["text"])
    assert "[REDACTED_EMAIL#1]" in data["cleaned"]


def main() -> int:
    tests = [
        test_cli_registered_and_dispatchable,
        test_cli_discover_finds_plugin,
        test_cli_redact_roundtrip,
        test_mcp_tools_registered_and_callable,
        test_mcp_reversible_via_tool,
    ]
    failures = 0
    for fn in tests:
        try:
            fn()
            print(f"[PASS] {fn.__name__}")
        except Exception:
            failures += 1
            print(f"[FAIL] {fn.__name__}")
            traceback.print_exc()
    if failures:
        print(f"[FAIL] axima-agent-redact integration: {failures} test(s) failed")
        return 1
    print("[PASS] axima-agent-redact integration all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
