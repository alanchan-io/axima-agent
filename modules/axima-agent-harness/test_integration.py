"""真实集成测试：axima-agent-harness 能被 Agent 通过 CLI/MCP 调用。"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
PARENT = os.path.dirname(HERE)
sys.path.insert(0, HERE)


def _load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


axima_cli = _load_module("axima_cli_host", os.path.join(PARENT, "axima-cli", "cli.py"))
axima_mcp = _load_module("axima_mcp_host", os.path.join(PARENT, "axima-mcp", "mcp.py"))
sys.modules["mcp"] = axima_mcp
harness_cli = _load_module("harness_cli", os.path.join(HERE, "cli.py"))
harness_mcp = _load_module("harness_mcp", os.path.join(HERE, "mcp_tool.py"))


def test_cli_registered_and_discoverable() -> None:
    app = axima_cli.CLI()
    harness_cli.register(app)
    assert {"harness-tokens", "harness-eval"} <= {c.name for c in app.commands}
    discovered = axima_cli.CLI()
    assert "harness-tokens" in discovered.discover(PARENT)


def test_cli_tokens_and_eval() -> None:
    import contextlib
    import io
    app = axima_cli.CLI()
    harness_cli.register(app)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = app.run(["axima", "harness-tokens", "Axima", "可验证压缩"])
    assert code == 0
    data = json.loads(buf.getvalue())
    assert data["cjk_tokens"] > 0
    buf2 = io.StringIO()
    with contextlib.redirect_stdout(buf2):
        app.run(["axima", "harness-eval"])
    result = json.loads(buf2.getvalue())
    assert result["verified"] is True


def test_mcp_tools_callable() -> None:
    server = axima_mcp.MCPServer(name="axima-harness-test")
    harness_mcp.register(server)
    assert {"harness_tokens", "harness_eval"} <= {t.name for t in server.tools}
    tokens = server.handle({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "harness_tokens", "arguments": {"text": "中文分词 hello world"}},
    })
    data = json.loads(tokens["result"]["content"][0]["text"])
    assert data["cjk_tokens"] == 6  # 4 中文 + 2 英文词
    evaluation = server.handle({
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "harness_eval", "arguments": {"corpus_fingerprint": "fp-1"}},
    })
    result = json.loads(evaluation["result"]["content"][0]["text"])
    assert result["verified"] is True


def main() -> int:
    tests = [test_cli_registered_and_discoverable, test_cli_tokens_and_eval, test_mcp_tools_callable]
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
        print(f"[FAIL] axima-agent-harness integration: {failures} failed")
        return 1
    print("[PASS] axima-agent-harness integration all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
