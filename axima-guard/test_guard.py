# -*- coding: utf-8 -*-
"""Axima Guard 统一测试入口 / Unified test entry point.

所有测试在临时目录中进行，不污染真实项目。
All tests operate in temporary directories and never touch real projects.

运行 / Run:  python test_guard.py
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from shadow_git import ShadowGit
from permissions import PermissionGuard, READ_ONLY, SAFE_WRITE, HIGH_RISK
from fuzzy_patch import FuzzyPatcher
from confirm import ConfirmManager, ALLOW_ONCE, DENY, ALWAYS


class TestConfirmManager(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "allow.json")

    def tearDown(self):
        self.tmp.cleanup()

    def test_allow_once(self):
        cm = ConfirmManager(self.path, prompter=lambda a, d: ALLOW_ONCE)
        ok, decision = cm.confirm("delete_file", "/tmp/a.txt")
        self.assertTrue(ok)
        self.assertEqual(decision, ALLOW_ONCE)
        # 下次仍需确认 / must confirm again
        self.assertFalse(cm.is_always_allowed("delete_file", "/tmp/a.txt"))

    def test_always_allow_persists(self):
        cm = ConfirmManager(self.path, prompter=lambda a, d: ALWAYS)
        ok, decision = cm.confirm("delete_file", "/tmp/a.txt")
        self.assertTrue(ok)
        self.assertEqual(decision, ALWAYS)
        # 新实例从文件加载 / new instance loads from file
        cm2 = ConfirmManager(self.path)
        self.assertTrue(cm2.is_always_allowed("delete_file", "/tmp/a.txt"))
        ok2, d2 = cm2.confirm("delete_file", "/tmp/a.txt")
        self.assertTrue(ok2)
        self.assertEqual(d2, ALWAYS)

    def test_deny(self):
        cm = ConfirmManager(self.path, prompter=lambda a, d: DENY)
        ok, decision = cm.confirm("rm -rf", "/")
        self.assertFalse(ok)
        self.assertEqual(decision, DENY)

    def test_revoke(self):
        cm = ConfirmManager(self.path, prompter=lambda a, d: ALWAYS)
        cm.confirm("delete_file", "/tmp/a.txt")
        self.assertTrue(cm.revoke("delete_file", "/tmp/a.txt"))
        self.assertFalse(cm.is_always_allowed("delete_file", "/tmp/a.txt"))

    def test_guard_integration(self):
        """PermissionGuard 开启交互确认后，高风险操作会询问"""
        cm = ConfirmManager(self.path, prompter=lambda a, d: ALWAYS)
        guard = PermissionGuard(os.path.join(self.tmp.name, "sandbox"),
                                interactive_confirm=True, confirm_manager=cm)
        allowed, reason = guard.check("rm", {"cmd": "rm file.txt"})
        self.assertTrue(allowed)
        self.assertIn("确认", reason)


class TestShadowGit(unittest.TestCase):
    """影子 Git 检查点 / Shadow Git checkpoints"""

    def test_checkpoint_diff_restore(self):
        """建检查点→改文件→diff→还原 / checkpoint, edit, diff, restore"""
        with tempfile.TemporaryDirectory() as root:
            sg = ShadowGit()
            sg.init(root)
            path = os.path.join(root, "a.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("v1\n")

            cid = sg.checkpoint("版本1")
            checkpoints = sg.list_checkpoints()
            self.assertEqual(len(checkpoints), 1)
            self.assertEqual(checkpoints[0]["id"], cid)
            self.assertEqual(checkpoints[0]["label"], "版本1")

            # 修改文件 / modify
            with open(path, "w", encoding="utf-8") as f:
                f.write("v2\n")
            diff = sg.diff(cid)
            self.assertIn("-v1", diff)
            self.assertIn("+v2", diff)

            # 还原 / restore
            sg.restore(cid)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), "v1\n")

    def test_restore_removes_new_files_and_keeps_shadow(self):
        """还原会删除新增档案，但保留隐藏仓库 / restore removes new files, keeps shadow"""
        with tempfile.TemporaryDirectory() as root:
            sg = ShadowGit()
            sg.init(root)
            base = os.path.join(root, "base.txt")
            with open(base, "w", encoding="utf-8") as f:
                f.write("base\n")
            cid = sg.checkpoint("基线")

            added = os.path.join(root, "added.txt")
            with open(added, "w", encoding="utf-8") as f:
                f.write("new\n")
            self.assertTrue(os.path.exists(added))

            sg.restore(cid)
            self.assertFalse(os.path.exists(added), "新增档案应被清除")
            self.assertTrue(os.path.isdir(os.path.join(root, ".axima-shadow-git")),
                            "隐藏仓库不应被自身清除")

    def test_multiple_checkpoints(self):
        """多个检查点可逐一还原 / multiple checkpoints restorable"""
        with tempfile.TemporaryDirectory() as root:
            sg = ShadowGit()
            sg.init(root)
            path = os.path.join(root, "n.txt")
            cids = []
            for v in ("one", "two", "three"):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(v + "\n")
                cids.append(sg.checkpoint(v))
            self.assertEqual(len(sg.list_checkpoints()), 3)
            sg.restore(cids[0])
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), "one\n")


class TestPermissionGuard(unittest.TestCase):
    """权限分级与沙盒 / Permission tiers and sandbox"""

    def test_classify(self):
        """工具分类 / tool classification"""
        g = PermissionGuard()
        self.assertEqual(g.classify("read_file", {"path": "a.txt"}), READ_ONLY)
        self.assertEqual(g.classify("search", {"q": "foo"}), READ_ONLY)
        self.assertEqual(g.classify("write_file", {"path": "a.txt"}), SAFE_WRITE)
        self.assertEqual(g.classify("shell", {"command": "rm -rf /"}), HIGH_RISK)
        self.assertEqual(g.classify("pip", {"args": "install x"}), HIGH_RISK)

    def test_high_risk_blocked_by_default(self):
        """高风险指令默认拦截 / high-risk blocked by default"""
        g = PermissionGuard()
        ok, reason = g.check("shell", {"command": "rm -rf /"})
        self.assertFalse(ok)
        self.assertIn("权限不足", reason)

    def test_high_risk_requires_confirm_even_in_high_mode(self):
        """即使高风险模式，仍需显式确认 / explicit confirm required in HIGH_RISK mode"""
        g = PermissionGuard(mode=HIGH_RISK)
        ok, reason = g.check("shell", {"command": "rm -rf /"})
        self.assertFalse(ok)
        self.assertIn("确认", reason)
        ok2, _ = g.check("shell", {"command": "rm -rf /"}, confirm=True)
        self.assertTrue(ok2)

    def test_path_traversal_blocked(self):
        """路径穿越被拦截 / path traversal blocked"""
        g = PermissionGuard()
        ok, reason = g.check("read_file", {"path": "../../etc/passwd"})
        self.assertFalse(ok)
        self.assertIn("路径", reason)
        ok2, _ = g.check("read_file", {"path": "src/main.py"})
        self.assertTrue(ok2)

    def test_set_mode(self):
        """模式切换 / mode switching"""
        g = PermissionGuard()
        self.assertEqual(g.set_mode(READ_ONLY), READ_ONLY)
        ok, _ = g.check("write_file", {"path": "a.txt"})
        self.assertFalse(ok, "READ_ONLY 模式应拒绝写操作")
        with self.assertRaises(ValueError):
            g.set_mode("BOGUS")

    def test_execute_timeout(self):
        """沙盒执行超时强制中断 / sandboxed execution timeout"""
        g = PermissionGuard()
        cmd = '"%s" -c "import time; time.sleep(3)"' % sys.executable
        res = g.execute(cmd, timeout=1, mode=HIGH_RISK, confirm=True)
        self.assertTrue(res["timeout"])
        self.assertFalse(res["ok"])

    def test_execute_safe_command(self):
        """安全命令可执行 / safe command executes"""
        g = PermissionGuard()
        res = g.execute("echo hi")
        self.assertTrue(res["ok"])
        self.assertIn("hi", res["stdout"])

    def test_execute_blocks_dangerous_command(self):
        """沙盒执行拦截危险命令 / execution blocks dangerous commands"""
        g = PermissionGuard()
        res = g.execute("rm -rf /")
        self.assertFalse(res["ok"])
        self.assertFalse(res["timeout"])


class TestFuzzyPatcher(unittest.TestCase):
    """模糊容错匹配 / Fuzzy patch"""

    def test_fuzzy_replace(self):
        """缩进/空白不同仍可容错替换 / replace despite indentation/whitespace diff"""
        fp = FuzzyPatcher()
        original = "def foo():\n    x = 1\n    return x\n"
        search = "def foo():\n  x=1\n  return   x\n"     # 缩进与空白不同
        replace = "def foo():\n    x = 99\n    return x\n"
        new, info = fp.apply(original, search, replace)
        self.assertTrue(info["ok"])
        self.assertEqual(info["method"], "fuzzy")
        self.assertGreaterEqual(info["score"], 0.85)
        self.assertEqual(new, replace)

    def test_exact_replace(self):
        """精确匹配优先 / exact match preferred"""
        fp = FuzzyPatcher()
        original = "alpha\nbeta\ngamma\n"
        new, info = fp.apply(original, "beta", "BETA")
        self.assertTrue(info["ok"])
        self.assertEqual(info["method"], "exact")
        self.assertEqual(new, "alpha\nBETA\ngamma\n")

    def test_ambiguous_error(self):
        """歧义返回明确错误 / ambiguity returns explicit error"""
        fp = FuzzyPatcher()
        original = "item = 1\nitem = 1\n"
        new, info = fp.apply(original, "item = 1", "item = 2")
        self.assertFalse(info["ok"])
        self.assertEqual(info["error"], "ambiguous")
        self.assertIn("歧义", info["message"])
        self.assertEqual(new, original, "歧义时原文应保持不变")

    def test_not_found(self):
        """找不到匹配返回明确错误 / not-found returns explicit error"""
        fp = FuzzyPatcher()
        original = "hello world\n"
        new, info = fp.apply(original, "completely different text", "x")
        self.assertFalse(info["ok"])
        self.assertEqual(info["error"], "not_found")
        self.assertEqual(new, original)


if __name__ == "__main__":
    unittest.main(verbosity=2)
