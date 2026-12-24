# -*- coding: utf-8 -*-
"""P1 缺口自动化测试 / Automated tests for the P1 gaps

覆盖 / Covers:
  - SessionManager: 保存/加载/列表/自动保存/崩溃恢复 / save, load, list, auto-save, recovery
  - TokenBudget: 中英混合 token 估算与预算判断 / mixed-language estimation and budgets
  - MCP 加载逻辑: 工具名包装与 run_tool 转发 / tool wrapping and run_tool forwarding
  - chat_api: 429 重试与 thinking:disabled 保留 / 429 retries and thinking flag

全部使用临时目录或注入对象，不污染真实 ~/.axima，不发起真实网络请求。
All tests use temporary directories or injected objects; no real ~/.axima
writes and no real network calls.

运行 / Run: py agent/test_p1.py
"""
import io
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from session_manager import SessionManager
from token_counter import TokenBudget, estimate_tokens, count_message_tokens
from offline_agent import build_mcp_manager, mcp_tool_names, run_tool
import model_provider


def test_session_save_load_list():
    """测试会话保存、加载与列表 / Test session save, load and listing."""
    with tempfile.TemporaryDirectory() as d:
        mgr = SessionManager(base_dir=d)
        messages = [
            {"role": "system", "content": "sys"},
            {"role": "user", "content": "你好", "turn": 1},
        ]
        meta = {"scenario": "coding", "model": "m1", "tools": ["read_file"]}
        mgr.save("demo", messages, meta)

        loaded = mgr.load("demo")
        assert loaded["messages"] == messages
        assert loaded["meta"] == meta

        items = mgr.list_sessions()
        assert len(items) == 1
        assert items[0]["name"] == "demo"
        assert items[0]["message_count"] == 2
        assert items[0]["interrupted"] is False
        assert mgr.load("missing") is None
    print("[PASS] 会话保存/加载/列表 / session save, load and list")


def test_session_autosave_recover():
    """测试自动保存与崩溃恢复 / Test auto-save and crash recovery."""
    with tempfile.TemporaryDirectory() as d:
        mgr = SessionManager(base_dir=d)
        mgr.auto_save([{"role": "user", "content": "半截对话"}],
                      {"interrupted": True, "scenario": "coding"})

        recovered = mgr.recover_latest()
        assert recovered is not None
        assert recovered["messages"][0]["content"] == "半截对话"
        assert recovered["meta"]["interrupted"] is True

        # 正常退出后标记完成，recover_latest 应返回 None
        # After a clean exit, recovery should find nothing
        mgr.finish()
        assert mgr.recover_latest() is None
    print("[PASS] 自动保存与崩溃恢复 / auto-save and crash recovery")


def test_session_name_sanitized():
    """测试会话名清理防止路径穿越 / Test session-name sanitization."""
    with tempfile.TemporaryDirectory() as d:
        mgr = SessionManager(base_dir=d)
        mgr.save("../evil", [{"role": "user", "content": "x"}], {})
        assert len(os.listdir(d)) == 1
        assert mgr.load("../evil") is not None
    print("[PASS] 会话名清理 / session-name sanitization")


def test_estimate_tokens():
    """测试中英混合 token 估算 / Test mixed-language token estimation."""
    assert estimate_tokens("") == 0
    assert estimate_tokens("abcd") == 1            # 4 chars -> 1 token
    assert estimate_tokens("你好世界") == 6        # 4 CJK -> 6 tokens
    assert count_message_tokens([
        {"content": "你好"},
        {"content": "abcd"},
    ]) == 4                                        # 3 + 1
    print("[PASS] token 估算 / token estimation")


def test_token_budget():
    """测试预算检查、压缩判断与报告 / Test budget check, compression and report."""
    messages = [{"role": "user", "content": "你好世界"}]
    budget = TokenBudget()
    assert budget.check(messages, 6) is True
    assert budget.check(messages, 5) is False
    assert budget.should_compress(messages, 10) is False
    assert budget.should_compress(messages, 5) is True
    report = budget.report(messages)
    assert report["tokens"] == 6
    assert report["messages"] == 1
    assert report["by_role"]["user"] == 6
    print("[PASS] token 预算 / token budget")


def test_mcp_tool_names():
    """测试 MCP 工具名包装 / Test MCP tool-name wrapping."""
    class FakeClient:
        name = "fake"

    class FakeManager:
        def all_tools(self):
            return [(FakeClient(), {"name": "compress_context"}),
                    (FakeClient(), {"name": "compress_context"}),  # 去重 / duplicate
                    (FakeClient(), {"name": "ping"})]

    names = mcp_tool_names(FakeManager())
    assert names == ["mcp__compress_context", "mcp__ping"], names
    assert mcp_tool_names(None) == []
    print("[PASS] MCP 工具名包装 / MCP tool-name wrapping")


def test_build_mcp_manager_empty():
    """测试空配置不启动 MCP 进程 / Test that empty config starts no MCP process."""
    assert build_mcp_manager({"mcp_servers": []}) is None
    assert build_mcp_manager({}) is None
    print("[PASS] 空 MCP 配置 / empty MCP config")


def test_run_tool_mcp():
    """测试 run_tool 转发 mcp__ 工具 / Test run_tool forwarding to MCP."""
    class FakeManager:
        def __init__(self):
            self.calls = []

        def call_tool(self, name, args):
            self.calls.append((name, args))
            return "mcp result: " + name

    mgr = FakeManager()
    result = run_tool("mcp__ping", {"x": 1},
                      allowed_tools=["mcp__ping"], mcp_manager=mgr)
    assert result == "mcp result: ping"
    assert mgr.calls == [("ping", {"x": 1})]

    # 不在允许列表 / not in allowed list
    result = run_tool("mcp__ping", {}, allowed_tools=["read_file"], mcp_manager=mgr)
    assert "not allowed" in result
    # 无 MCP 管理器 / no MCP manager attached
    result = run_tool("mcp__ping", {}, allowed_tools=["mcp__ping"], mcp_manager=None)
    assert "MCP not available" in result
    print("[PASS] MCP 工具转发 / MCP tool forwarding")


def test_chat_api_retry_and_thinking():
    """测试 429 重试与 thinking:disabled 保留 / Test 429 retry and thinking flag."""
    calls = []

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode("utf-8")

    def fake_urlopen(req, timeout=None):
        calls.append(req)
        if len(calls) < 3:
            raise urllib.error.HTTPError(
                req.full_url, 429, "Too Many Requests", {}, io.BytesIO(b""))
        return FakeResponse()

    cfg = {
        "backend": "api",
        "api_base_url": "https://example.invalid/v1",
        "api_key": "k",
        "api_model": "m",
        "disable_thinking": True,
    }
    with mock.patch.object(urllib.request, "urlopen", fake_urlopen), \
            mock.patch("time.sleep", lambda _s: None):
        result = model_provider.chat_api(cfg, [{"role": "user", "content": "hi"}], retries=2)

    assert result == "ok"
    assert len(calls) == 3, len(calls)  # 首次 + 2 次重试 / initial + 2 retries
    payload = json.loads(calls[-1].data.decode("utf-8"))
    assert payload["thinking"] == {"type": "disabled"}
    print("[PASS] API 重试与思考开关 / API retry and thinking flag")


def main():
    print("=== P1 缺口测试 / P1 Gap Tests ===\n")
    test_session_save_load_list()
    test_session_autosave_recover()
    test_session_name_sanitized()
    test_estimate_tokens()
    test_token_budget()
    test_mcp_tool_names()
    test_build_mcp_manager_empty()
    test_run_tool_mcp()
    test_chat_api_retry_and_thinking()
    print("\n全部测试通过 / All tests passed")


if __name__ == "__main__":
    main()
