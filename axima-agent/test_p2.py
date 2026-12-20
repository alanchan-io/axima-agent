# -*- coding: utf-8 -*-
"""P2 缺口测试 / Tests for the P2 gaps

覆盖对话回溯/分支、工具动态发现、多模态消息结构，以及 run.py 的 CLI 集成。
纯标准库 + 临时目录，不依赖真实模型或网络。

Covers conversation rewind/branching, dynamic tool discovery, multimodal
message structures and run.py CLI integration. Standard library only, using
temporary directories; no real model or network required.

运行 / Run: py agent/test_p2.py
"""
import base64
import importlib.util
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

_AGENT_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_AGENT_DIR)
if _AGENT_DIR not in sys.path:
    sys.path.insert(0, _AGENT_DIR)

from conversation import Conversation  # noqa: E402
from tool_registry import ToolRegistry  # noqa: E402
from multimodal import image_message, file_message, MessageBuilder  # noqa: E402

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFAAH/q842iQAAAABJRU5ErkJggg=="
)


class TestConversation(unittest.TestCase):
    """对话回溯与分支测试 / Conversation rewind and branching tests."""

    def test_append_and_get_messages(self):
        c = Conversation("sys")
        c.append({"role": "user", "content": "hi"})
        c.append({"role": "assistant", "content": "hello"})
        msgs = c.get_messages()
        self.assertEqual(len(msgs), 3)
        self.assertEqual([m["content"] for m in msgs], ["sys", "hi", "hello"])
        # get_messages 返回深拷贝 / deep copy
        msgs[1]["content"] = "tampered"
        self.assertEqual(c.get_messages()[1]["content"], "hi")

    def test_undo_last_turn(self):
        c = Conversation("sys")
        for q, a in (("q1", "a1"), ("q2", "a2")):
            c.append({"role": "user", "content": q})
            c.append({"role": "assistant", "content": a})
        self.assertEqual(c.turn_count(), 2)
        self.assertEqual(len(c.undo()), 2)
        self.assertEqual(c.turn_count(), 1)
        self.assertEqual(len(c.undo()), 2)
        self.assertEqual(c.turn_count(), 0)
        self.assertEqual(c.undo(), [])

    def test_undo_removes_tool_results_with_turn(self):
        c = Conversation("sys")
        c.append({"role": "user", "content": "q1"})
        c.append({"role": "assistant", "content": "tool call"})
        c.append({"role": "user", "content": "[工具结果 / Tool result] ok"})
        c.append({"role": "user", "content": "q2"})
        c.append({"role": "assistant", "content": "a2"})
        self.assertEqual(c.turn_count(), 2)
        self.assertEqual(len(c.undo()), 2)
        self.assertEqual(c.turn_count(), 1)
        self.assertEqual(len(c.undo()), 3)
        self.assertEqual(c.turn_count(), 0)

    def test_regenerate(self):
        c = Conversation("sys")
        c.append({"role": "user", "content": "q"})
        c.append({"role": "assistant", "content": "a"})
        self.assertEqual(c.regenerate(), 2)
        self.assertTrue(c.is_regenerate_pending())
        c.append({"role": "assistant", "content": "a2"})
        self.assertFalse(c.is_regenerate_pending())
        empty = Conversation("sys")
        self.assertIsNone(empty.regenerate())

    def test_branch(self):
        c = Conversation("sys")
        for q, a in (("q1", "a1"), ("q2", "a2")):
            c.append({"role": "user", "content": q})
            c.append({"role": "assistant", "content": a})
        b = c.branch(3)  # sys, q1, a1
        self.assertEqual([m["content"] for m in b.get_messages()], ["sys", "q1", "a1"])
        self.assertEqual(len(c), 5)  # 原对话不变 / original unchanged
        b2 = c.branch_turn(1)
        self.assertEqual([m["content"] for m in b2.get_messages()], ["sys", "q1", "a1"])

    def test_edit(self):
        c = Conversation("sys")
        c.append({"role": "user", "content": "old"})
        self.assertTrue(c.edit(1, "new"))
        self.assertEqual(c.get_messages()[1]["content"], "new")
        self.assertFalse(c.edit(99, "x"))


class TestToolRegistry(unittest.TestCase):
    """工具动态发现测试 / Dynamic tool discovery tests."""

    def test_register_call_unregister(self):
        r = ToolRegistry()
        r.register("add", lambda a, b: str(a + b), {"a": "num", "b": "num"})
        self.assertEqual(r.call("add", a=1, b=2), "3")
        self.assertTrue(r.unregister("add"))
        self.assertEqual(r.call("add", a=1, b=2), "unknown tool: add")
        self.assertFalse(r.unregister("add"))

    def test_discover_builtin(self):
        r = ToolRegistry(allowed_tools=["read_file", "list_dir"])
        found = r.discover(config={})
        self.assertIn("read_file", found)
        self.assertIn("list_dir", found)
        self.assertNotIn("write_file", r.names())
        self.assertEqual(r.discover_all()["read_file"]["source"], "builtin")

    def test_discover_mcp_failure_tolerated(self):
        cfg = {"mcp_servers": [{"name": "bad", "command": "__no_such_command__"}]}
        r = ToolRegistry(allowed_tools=["read_file"], config=cfg)
        self.assertIn("read_file", r.names())
        r.close()

    def test_whitelist_enforced_on_call(self):
        r = ToolRegistry(allowed_tools=["read_file"])
        r.register("write_file", lambda **kw: "ok", {}, source="builtin")
        self.assertIn("not allowed", r.call("write_file"))

    def test_describe(self):
        r = ToolRegistry()
        r.register("ping", lambda **kw: "pong", {"host": "host"}, description="ping 主机")
        text = r.describe()
        self.assertIn("ping(host)", text)
        self.assertIn('"tool"', text)
        self.assertEqual(r.system_prompt_section(), text)


class TestMultimodal(unittest.TestCase):
    """多模态消息结构测试 / Multimodal structure tests."""

    def test_image_message_base64(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "x.png")
            with open(path, "wb") as f:
                f.write(PNG_1X1)
            msg = image_message(path, "看这张图")
            self.assertEqual(msg["role"], "user")
            self.assertEqual(msg["content"][0], {"type": "text", "text": "看这张图"})
            url = msg["content"][1]["image_url"]["url"]
            self.assertTrue(url.startswith("data:image/png;base64,"))
            self.assertEqual(base64.b64decode(url.split(",", 1)[1]), PNG_1X1)

    def test_image_message_path_fallback(self):
        msg = image_message("/no/such/x.png", as_base64=False)
        self.assertEqual(msg["content"][0]["image_url"]["url"], "/no/such/x.png")

    def test_file_message(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "report.pdf")
            with open(path, "wb") as f:
                f.write(b"%PDF-1.4 test")
            msg = file_message(path, "附件")
            self.assertEqual(msg["content"][0]["text"], "附件")
            part = msg["content"][1]
            self.assertEqual(part["type"], "file")
            self.assertEqual(part["file"]["filename"], "report.pdf")
            self.assertTrue(part["file"]["data"].startswith("data:application/pdf;base64,"))

    def test_message_builder(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.png")
            with open(path, "wb") as f:
                f.write(PNG_1X1)
            builder = MessageBuilder(role="assistant")
            builder.add_text("hi").add_image(path, as_base64=False).add_file(path, as_base64=False)
            msg = builder.build()
            self.assertEqual(msg["role"], "assistant")
            self.assertEqual(len(msg["content"]), 3)
            self.assertEqual([x["type"] for x in msg["content"]],
                             ["text", "image_url", "file"])


class TestRunCLIIntegration(unittest.TestCase):
    """run.py CLI 集成测试 / run.py CLI integration test."""

    def test_cli_commands(self):
        agents_dir = os.path.join(_ROOT, "agents")
        if agents_dir not in sys.path:
            sys.path.insert(0, agents_dir)
        spec = importlib.util.spec_from_file_location(
            "p2_run", os.path.join(agents_dir, "run.py"))
        run_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(run_mod)

        cfg = {"backend": "ollama", "ollama_model": "qwen3.5:4b",
               "compress_threshold": 100000, "mcp_servers": []}
        agent_cfg = {"name": "测试 / Test", "system_prompt": "sys",
                     "tools": ["read_file"], "max_tokens": 64, "temperature": 0.1}
        buf = io.StringIO()
        with mock.patch("builtins.input",
                        side_effect=["你好", "undo", "tools", "quit"]), \
             mock.patch.object(run_mod, "provider_chat", return_value="hello world"), \
             mock.patch.object(run_mod, "load_config", return_value=cfg), \
             redirect_stdout(buf):
            run_mod.run_cli(agent_cfg, model="test")
        out = buf.getvalue()
        self.assertIn("Agent:", out)
        self.assertIn("[撤销 / Undo]", out)
        self.assertIn("可用工具", out)
        self.assertIn("read_file", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
