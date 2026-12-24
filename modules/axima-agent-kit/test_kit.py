"""统一测试入口 / Unified test entry point.

运行 axima-kit 全部模块的测试，全部通过则打印
``[PASS] axima-kit all tests passed``。

所有测试均使用临时目录，纯标准库（unittest 风格断言，零第三方依赖）。
All tests use temporary directories; pure standard library, zero third-party deps.

运行方式 / Run::

    py test_kit.py
    python test_kit.py
"""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import traceback

# 确保同目录模块可直接导入（目录名含连字符，不能作为包名）/ Ensure sibling imports.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tools import read_file, write_file, list_dir, search_files, run_command
from registry import ToolRegistry
from mcp_adapter import MCPAdapter


def _make_sandbox():
    """创建临时沙箱 root，返回 (临时根, 沙箱root)；由调用方清理。"""
    tmp = tempfile.mkdtemp(prefix="axima-kit-")
    root = os.path.join(tmp, "sandbox")
    os.makedirs(root, exist_ok=True)
    return tmp, root


def test_tools() -> None:
    """测试标准化工具积木 / Test tool building blocks."""
    tmp, root = _make_sandbox()
    try:
        # 写读 / write then read
        result = write_file("sub/hello.txt", "你好 axima", root)
        assert result["ok"] is True, f"write_file 失败: {result}"
        assert result["data"]["bytes"] == len("你好 axima".encode("utf-8")), result
        result = read_file("sub/hello.txt", root)
        assert result["ok"] is True and result["data"] == "你好 axima", result

        # 列目录 / list dir
        result = list_dir("sub", root)
        assert result["ok"] is True and "hello.txt" in result["data"], result

        # 搜索 / search
        write_file("sub/other.py", "print(1)", root)
        result = search_files(".", "*.py", root)
        assert result["ok"] is True and "sub/other.py" in result["data"], result

        # 路径穿越拦截（相对与绝对）/ traversal blocked (relative + absolute)
        with open(os.path.join(tmp, "outside.txt"), "w", encoding="utf-8") as handle:
            handle.write("secret")
        result = read_file("../outside.txt", root)
        assert result["ok"] is False, f"路径穿越未被拦截: {result}"
        result = write_file("../outside.txt", "hacked", root)
        assert result["ok"] is False, f"写入穿越未被拦截: {result}"
        result = read_file(os.path.join(tmp, "outside.txt"), root)
        assert result["ok"] is False, f"绝对路径逃逸未被拦截: {result}"

        # 符号链接逃逸拦截（若系统支持）/ symlink escape blocked if supported
        try:
            os.symlink(os.path.join(tmp, "outside.txt"), os.path.join(root, "link.txt"))
            result = read_file("link.txt", root)
            assert result["ok"] is False, f"符号链接逃逸未被拦截: {result}"
        except (OSError, NotImplementedError):
            pass  # 无符号链接权限时跳过 / skip when symlinks unavailable

        # 危险命令拦截 / dangerous command blocked
        for cmd in ("rm -rf /", "shutdown -s -t 0", "format C:", "mkfs.ext4 /dev/sda"):
            result = run_command(cmd, root)
            assert result["ok"] is False, f"危险命令未被拦截: {cmd} -> {result}"

        # 安全命令执行 / safe command runs
        result = run_command([sys.executable, "-c", "print('hello')"], root)
        assert result["ok"] is True, f"安全命令失败: {result}"
        assert "hello" in result["data"]["stdout"], result
        assert result["data"]["returncode"] == 0, result

        # 超时 / timeout
        result = run_command(
            [sys.executable, "-c", "import time; time.sleep(10)"], root, timeout=1
        )
        assert result["ok"] is False and "timed out" in result["error"], result
    finally:
        _cleanup(tmp)


def test_registry() -> None:
    """测试工具注册表 / Test tool registry."""
    registry = ToolRegistry()
    registry.register(
        "add",
        lambda a, b: a + b,
        {"description": "求和", "inputSchema": {
            "type": "object", "properties": {"a": {"type": "integer"}}
        }},
    )
    registry.register("noop", lambda: "ok")

    assert registry.call("add", a=2, b=3) == 5
    record = registry.get("add")
    assert record is not None and callable(record["fn"])
    assert record["schema"]["name"] == "add"
    assert record["schema"]["description"] == "求和"

    names = [tool["name"] for tool in registry.list_tools()]
    assert "add" in names and "noop" in names, names

    assert registry.unregister("noop") is True
    assert registry.unregister("noop") is False
    assert registry.get("noop") is None

    try:
        registry.call("missing")
        raise AssertionError("调用未注册工具应抛 KeyError")
    except KeyError:
        pass

    try:
        registry.register("bad", "not callable")
        raise AssertionError("注册非可调用对象应抛 TypeError")
    except TypeError:
        pass


def test_mcp_adapter() -> None:
    """测试 MCP 插槽 / Test MCP adapter."""
    registry = ToolRegistry()
    registry.register(
        "echo",
        lambda text: {"ok": True, "data": text, "error": None},
        {"description": "回显文本", "inputSchema": {
            "type": "object", "properties": {"text": {"type": "string"}}
        }},
    )
    adapter = MCPAdapter(registry)

    # initialize（字符串 id 必须保留 / string id must stay a string）
    response = json.loads(adapter.handle_line(
        '{"jsonrpc":"2.0","id":"init-1","method":"initialize"}'
    ))
    assert response["id"] == "init-1", response
    assert response["result"]["protocolVersion"] == "2024-11-05", response
    assert response["result"]["serverInfo"]["name"] == "axima-kit", response

    # tools/list（字符串 id 含 \uXXXX 需正确解码 / decode \\uXXXX in id）
    response = json.loads(adapter.handle_line(
        '{"jsonrpc":"2.0","id":"req-\\u0041","method":"tools/list"}'
    ))
    assert response["id"] == "req-A", response
    assert any(t["name"] == "echo" for t in response["result"]["tools"]), response

    # ping 必须返回 {} / ping must return {}
    response = json.loads(adapter.handle_line(
        '{"jsonrpc":"2.0","id":7,"method":"ping"}'
    ))
    assert response["result"] == {}, response
    assert response["id"] == 7, response

    # tools/call（含中文参数往返）/ tool call with unicode round-trip
    call_request = json.dumps(
        {
            "jsonrpc": "2.0",
            "id": "call-1",
            "method": "tools/call",
            "params": {"name": "echo", "arguments": {"text": "你好 MCP"}},
        },
        ensure_ascii=True,  # 故意转义为 \uXXXX，验证解码 / intentionally escaped
    )
    response = json.loads(adapter.handle_line(call_request))
    assert response["id"] == "call-1", response
    assert "content" in response["result"], response
    assert "你好 MCP" in response["result"]["content"][0]["text"], response

    # 未知工具与未知方法 / unknown tool and method
    response = json.loads(adapter.handle_line(
        '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"nope"}}'
    ))
    assert response["error"]["code"] == -32602, response
    response = json.loads(adapter.handle_line(
        '{"jsonrpc":"2.0","id":2,"method":"not/a/method"}'
    ))
    assert response["error"]["code"] == -32601, response

    # 通知无响应 / notification has no response
    assert adapter.handle_line(
        '{"jsonrpc":"2.0","method":"notifications/initialized"}'
    ) == ""

    # 非法 JSON / invalid JSON
    response = json.loads(adapter.handle_line("{not json}"))
    assert response["error"]["code"] == -32700, response

    # stdio 端到端循环 / end-to-end stdio loop
    feed = io.StringIO(
        '{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
        '{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
        '{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n'
    )
    out = io.StringIO()
    adapter.run(stdin=feed, stdout=out)
    lines = [line for line in out.getvalue().splitlines() if line.strip()]
    assert len(lines) == 2, lines
    assert json.loads(lines[0])["result"] == {}, lines[0]
    assert "tools" in json.loads(lines[1])["result"], lines[1]


def _cleanup(path: str) -> None:
    """尽力删除临时目录 / Best-effort temp directory cleanup."""
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def main() -> int:
    """运行所有测试 / Run all tests."""
    tests = [
        ("tools", test_tools),
        ("registry", test_registry),
        ("mcp_adapter", test_mcp_adapter),
    ]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"[PASS] {name}")
        except Exception:  # noqa: BLE001 - 测试入口需捕获全部异常以汇总
            failed += 1
            print(f"[FAIL] {name}")
            traceback.print_exc()

    if failed:
        print(f"[FAIL] axima-kit: {failed}/{len(tests)} tests failed")
        return 1

    print("[PASS] axima-kit all tests passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
