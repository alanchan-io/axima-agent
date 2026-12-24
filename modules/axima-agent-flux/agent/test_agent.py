# -*- coding: utf-8 -*-
"""离线智能体核心功能自动化测试 / Automated tests for offline agent core functions

运行 / Run: py agent/test_agent.py
不依赖交互式输入与模型调用 / No interactive input or model calls required
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from offline_agent import (compress_history, history_chars, parse_tool_call,
                           run_tool, save_session, load_session, SYSTEM)
from py_compress import compress as py_compress


def test_parse_tool_call():
    """测试工具调用解析 / Test tool-call parsing"""
    cases = [
        ('{"tool":"run_cmd","args":{"cmd":"echo hi"}}', True),
        ('```json\n{"tool":"read_file","args":{"path":"a.txt"}}\n```', True),
        ('普通回复文本 / normal reply text', False),
        ('{"tool":}', False),
    ]
    for text, expected in cases:
        got = parse_tool_call(text) is not None
        assert got == expected, "parse_tool_call failed for %r" % text
    print("[PASS] 工具调用解析 / tool-call parsing")


def test_run_tool():
    """测试工具执行 / Test tool execution"""
    # list_dir
    result = run_tool("list_dir", {"path": "."})
    assert isinstance(result, str) and len(result) > 0
    # run_cmd
    result = run_tool("run_cmd", {"cmd": "echo hello"})
    assert "hello" in result, "run_cmd failed: %r" % result
    # 未知工具 / unknown tool
    result = run_tool("unknown_xyz", {})
    assert "unknown" in result
    print("[PASS] 工具执行 / tool execution")


def test_python_fallback():
    """测试 Python 压缩后备方案 / Test Python compression fallback"""
    messages = [
        {"role": "user", "content": "我决定用 Rust。", "turn": 1},
        {"role": "user", "content": "记得写文档。", "turn": 2},
        {"role": "user", "content": "我们决定先看看方案，但改主意了。", "turn": 3},
    ]
    result = py_compress(messages)
    assert "决定用 Rust" in result["summary"]
    assert "写文档" in result["summary"]
    assert result["engine"] == "python"
    print("[PASS] Python 压缩后备方案 / Python compression fallback")


def test_compress_history():
    """测试历史压缩与 system 消息保留 / Test history compression and system retention"""
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "我决定用 Rust。", "turn": 1},
        {"role": "assistant", "content": "好的。", "turn": 1},
        {"role": "user", "content": "记得写文档。", "turn": 2},
        {"role": "assistant", "content": "收到。", "turn": 2},
        {"role": "user", "content": "决定用 B+ 树。", "turn": 3},
        {"role": "assistant", "content": "明白。", "turn": 3},
        {"role": "user", "content": "当前问题？", "turn": 4},
    ]
    compressed, result = compress_history(messages)
    assert compressed[0]["role"] == "system", "system message must be first"
    assert any("压缩历史" in m.get("content", "") for m in compressed), "compressed block missing"
    print("[PASS] 历史压缩 / history compression")


def test_repeated_compression_stable():
    """测试多次压缩不会导致 system 消息无限累积。
    Test that repeated compression does not cause unbounded system-message growth.
    """
    messages = [{"role": "system", "content": SYSTEM}]
    for i in range(1, 21):
        messages.append({"role": "user", "content": "第%d轮：我决定用方案%d。" % (i, i), "turn": i})
        messages.append({"role": "assistant", "content": "好的，记录。", "turn": i})
        if i % 4 == 0:
            messages, _ = compress_history(messages)
    system_count = sum(1 for m in messages if m["role"] == "system")
    assert system_count <= 2, "system messages accumulated: %d" % system_count
    print("[PASS] 多次压缩稳定性 / repeated compression stability")


def test_session_save_load():
    """测试会话保存与恢复 / Test session save and load"""
    messages = [{"role": "user", "content": "测试内容", "turn": 1}]
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "session.json")
        save_session(messages, path)
        loaded = load_session(path)
        assert loaded == messages, "session round-trip failed"
    print("[PASS] 会话保存与恢复 / session save and load")


def test_scenarios():
    """测试三种场景配置与工具限制。
    Test the three scenario configurations and tool restrictions.
    """
    from scenarios import get_scenario, list_scenarios

    scenarios = list_scenarios()
    assert len(scenarios) == 3, "expected 3 scenarios"
    keys = [s[0] for s in scenarios]
    assert keys == ["daily", "coding", "office"], keys

    # coding 允许 run_cmd，daily 不允许
    coding_tools = get_scenario("coding")["tools"]
    daily_tools = get_scenario("daily")["tools"]
    assert "run_cmd" in coding_tools
    assert "run_cmd" not in daily_tools
    assert "web_note" in daily_tools
    print("[PASS] 三种场景配置 / three scenario configurations")


def test_gui_init():
    """测试 GUI 可初始化与场景切换（不显示窗口）。
    Test GUI initialization and scenario switching without showing a window.
    """
    try:
        import tkinter as tk
        from agent_gui import AgentGUI
    except ImportError:
        print("[SKIP] GUI 测试 / GUI test (tkinter unavailable)")
        return
    root = tk.Tk()
    root.withdraw()
    app = AgentGUI(root, scenario="coding")
    assert app.scenario_key == "coding"
    app.scenario_var.set("daily")
    app.on_scenario_change(None)
    assert app.scenario_key == "daily"
    assert "run_cmd" not in app.allowed_tools
    root.destroy()
    print("[PASS] GUI 初始化与场景切换 / GUI init and scenario switching")


def test_config_and_providers():
    """测试配置加载与模型提供者 / Test config loading and model provider"""
    from config import load_config, get_model
    from model_provider import chat as provider_chat

    cfg = load_config()
    assert cfg["backend"] in ("ollama", "api")
    assert get_model(cfg)
    # 验证 provider 接口存在且能调用（本地 Ollama）
    if cfg["backend"] == "ollama":
        reply = provider_chat(cfg, [{"role": "user", "content": "Reply OK"}], num_predict=10)
        assert isinstance(reply, str)
    print("[PASS] 配置与模型提供者 / config and model provider")


def test_mcp_client():
    """测试 MCP 客户端连接自有服务器 / Test MCP client against our own server"""
    import os
    from mcp_client import MCPClient

    cli = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "target", "release", "mcp.exe")
    if not os.path.exists(cli):
        print("[SKIP] MCP 客户端 / MCP client (server not built)")
        return
    c = MCPClient("self", cli, [])
    c.start()
    tools = c.list_tools()
    assert any(t.get("name") == "compress_context" for t in tools)
    result = c.call_tool("compress_context", {"messages": [{"role": "user", "content": "我决定用Rust。"}]})
    assert "Rust" in result
    c.stop()
    print("[PASS] MCP 客户端 / MCP client")


def test_history_chars():
    """测试字符统计 / Test character counting"""
    messages = [{"role": "user", "content": "abcd", "turn": 1}]
    assert history_chars(messages) == 4
    print("[PASS] 字符统计 / character counting")


def main():
    print("=== 离线智能体核心功能测试 / Offline Agent Core Tests ===\n")
    test_parse_tool_call()
    test_run_tool()
    test_python_fallback()
    test_compress_history()
    test_repeated_compression_stable()
    test_session_save_load()
    test_scenarios()
    test_gui_init()
    test_config_and_providers()
    test_mcp_client()
    test_history_chars()
    print("\n全部测试通过 / All tests passed")


if __name__ == "__main__":
    main()
