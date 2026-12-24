# -*- coding: utf-8 -*-
"""axima-evolve 测试 / Tests"""
import os
import tempfile
import unittest

from skill import Skill
from engine import EvolutionEngine, similarity


class TestSkill(unittest.TestCase):
    def test_markdown_roundtrip(self):
        s = Skill("test-skill", "测试技能", "测试场景", ["步骤1", "步骤2"],
                  ["read_file"], ["test"])
        md = s.to_markdown()
        s2 = Skill.from_markdown(md)
        self.assertEqual(s2.name, "test-skill")
        self.assertEqual(len(s2.steps), 2)
        self.assertEqual(s2.tools, ["read_file"])

    def test_confidence(self):
        s = Skill("x", "d", "s")
        s.success_count, s.fail_count = 3, 1
        self.assertAlmostEqual(s.confidence(), 0.75)


class TestEvolution(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.engine = EvolutionEngine(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_distill_and_match(self):
        self.engine.distill("修复 Python import 错误 ModuleNotFound",
                            ["读报错", "搜索模块", "改路径", "测试"],
                            ["read_file", "search_files", "run_command"])
        m = self.engine.match("Python 报 ModuleNotFoundError 如何修")
        self.assertIsNotNone(m, "should match the distilled skill")
        self.assertEqual(len(m.steps), 4)

    def test_outcome_tracking(self):
        self.engine.distill("场景A", ["步骤"])
        self.engine.record_outcome(self.engine._auto_name("场景A"), True)
        stats = self.engine.stats()
        self.assertEqual(stats["total_success"], 2)  # distill 1 + record 1

    def test_prune_failing(self):
        name = self.engine._auto_name("坏场景")
        self.engine.distill("坏场景", ["步骤"])
        for _ in range(5):
            self.engine.record_outcome(name, False)
        removed = self.engine.prune()
        self.assertIn(name, removed)

    def test_no_match_below_threshold(self):
        self.engine.distill("修复 import 错误", ["步骤"])
        m = self.engine.match("完全无关的天气查询", threshold=0.8)
        self.assertIsNone(m)

    def test_persistence(self):
        self.engine.distill("持久化测试", ["步骤"])
        e2 = EvolutionEngine(self.tmp.name)
        self.assertIn(self.engine._auto_name("持久化测试"), e2.skills)

    def test_similarity(self):
        self.assertGreater(similarity("hello world", "hello word"), 0.3)
        self.assertEqual(similarity("", "abc"), 0.0)


if __name__ == "__main__":
    import sys
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        print("\n[PASS] axima-evolve all tests passed")
    else:
        sys.exit(1)
