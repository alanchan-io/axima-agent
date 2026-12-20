# -*- coding: utf-8 -*-
"""统一测试入口 / Unified test entry

运行方式 / Run with: py test_bench.py
覆盖 trace / eval_harness / tdd_loop 三个模块，全部使用可注入模拟函数。
Covers trace / eval_harness / tdd_loop with injectable mock functions only.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from trace import TraceRecorder
from eval_harness import EvalHarness, estimate_tokens
from tdd_loop import TDDLoop


class TraceRecorderTests(unittest.TestCase):
    """可重放轨迹测试 / Trace replay tests."""

    def test_summary_stats(self):
        t = TraceRecorder("unit")
        t.start()
        t.record_call("m", ["hi"], "resp", 0.5, 100, 20, passed=True)
        t.record_call("m", ["hi2"], "", 0.3, 50, 0, passed=False)
        t.record_tool("search", {"q": "x"}, "ok")
        t.record_tool("noop", {}, None, passed=False)
        t.end()
        s = t.replay_summary()
        self.assertEqual(s["total_calls"], 2)
        self.assertEqual(s["total_tokens"], 170)
        self.assertEqual(s["tokens_in"], 150)
        self.assertEqual(s["tokens_out"], 20)
        self.assertEqual(s["tool_calls"], 2)
        self.assertEqual(s["passed_calls"], 1)
        self.assertEqual(s["failed_calls"], 1)
        self.assertAlmostEqual(s["avg_elapsed"], 0.4, places=6)
        self.assertGreaterEqual(s["duration"], 0.0)

    def test_inferred_passed(self):
        t = TraceRecorder()
        t.start()
        c1 = t.record_call("m", [], "nonempty", 0.1, 1, 1)
        c2 = t.record_call("m", [], "", 0.1, 1, 0)
        self.assertTrue(c1.passed)
        self.assertFalse(c2.passed)

    def test_empty_summary_no_division_by_zero(self):
        s = TraceRecorder().replay_summary()
        self.assertEqual(s["total_calls"], 0)
        self.assertEqual(s["avg_elapsed"], 0.0)

    def test_save_load_roundtrip(self):
        t = TraceRecorder("roundtrip")
        t.start()
        t.record_call("m", [{"role": "user", "content": "q"}], "a",
                      0.25, 12, 3)
        t.record_tool("calc", {"x": 1}, 2)
        t.end()
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            t.save(path)
            loaded = TraceRecorder.load(path)
            self.assertEqual(loaded.name, "roundtrip")
            self.assertEqual(len(loaded.calls), 1)
            self.assertEqual(len(loaded.tools), 1)
            self.assertEqual(loaded.calls[0].tokens_in, 12)
            self.assertEqual(loaded.tools[0].tool, "calc")
            self.assertEqual(loaded.replay_summary()["total_tokens"],
                             t.replay_summary()["total_tokens"])
        finally:
            os.remove(path)


class EvalHarnessTests(unittest.TestCase):
    """评测基准测试 / Evaluation harness tests."""

    def test_estimate_tokens(self):
        self.assertEqual(estimate_tokens("abcd"), 1)
        self.assertEqual(estimate_tokens(""), 1)

    def test_compare_output_shape(self):
        h = EvalHarness()
        baseline = lambda x: x
        def candidate(x):
            s = str(x)
            if "len('axima')" in s:
                return "5"
            if "search" in s:
                return "tool:search"
            return "Axima Flux 负责上下文压缩。"
        result = h.compare(baseline, candidate)
        self.assertEqual(result["num_cases"], 3)
        for key in ("baseline", "candidate"):
            for field in ("total_cases", "passed", "accuracy",
                          "total_tokens", "tokens_in", "tokens_out",
                          "total_elapsed", "avg_elapsed"):
                self.assertIn(field, result[key])
        for key in ("token_savings", "token_savings_pct",
                    "accuracy_delta", "elapsed_delta"):
            self.assertIn(key, result["summary"])
        self.assertEqual(result["baseline"]["accuracy"], 0.0)
        self.assertEqual(result["candidate"]["accuracy"], 1.0)
        self.assertEqual(result["summary"]["accuracy_delta"], 1.0)
        self.assertGreater(result["summary"]["token_savings"], 0)
        self.assertEqual(len(result["details"]["baseline"]), 3)

    def test_run_uses_injected_function(self):
        h = EvalHarness(with_defaults=False)
        h.add_case("always pass", "x", lambda out: out == "yes")
        results = h.run(lambda x: "yes")
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].passed)
        self.assertEqual(results[0].name, "always pass")

    def test_explicit_token_override(self):
        h = EvalHarness(with_defaults=False)
        h.add_case("c", "x", lambda out: True)
        result = h.run(lambda x: {
            "output": "short", "tokens_in": 100, "tokens_out": 2})
        self.assertEqual(result[0].tokens_in, 100)
        self.assertEqual(result[0].tokens_out, 2)


class TDDLoopTests(unittest.TestCase):
    """TDD 闭环测试 / TDD loop tests."""

    def test_default_runner(self):
        self.assertTrue(TDDLoop._default_test_runner("assert 1 + 1 == 2"))
        self.assertFalse(TDDLoop._default_test_runner("assert 1 + 1 == 3"))

    def test_red_green_state_machine(self):
        state = {"ok": False}
        loop = TDDLoop(test_runner=lambda code: state["ok"])
        loop.write_repro("assert add(1, 2) == 3")
        self.assertTrue(loop.run_red())
        self.assertEqual(loop._phase, "red")
        loop.apply_fix(lambda: state.__setitem__("ok", True))
        self.assertTrue(loop.run_green())
        rep = loop.report()
        self.assertEqual(rep["phase"], "green")
        self.assertTrue(rep["red_confirmed"])
        self.assertTrue(rep["green_confirmed"])
        self.assertTrue(rep["success"])
        self.assertEqual([s["action"] for s in rep["steps"]],
                         ["write_repro", "run_red", "apply_fix", "run_green"])

    def test_red_raises_when_unexpected_pass(self):
        loop = TDDLoop(test_runner=lambda code: True)
        loop.write_repro("assert True")
        with self.assertRaises(RuntimeError):
            loop.run_red()

    def test_green_raises_when_still_failing(self):
        loop = TDDLoop(test_runner=lambda code: False)
        loop.write_repro("assert False")
        self.assertTrue(loop.run_red())
        loop.apply_fix(lambda: None)
        with self.assertRaises(RuntimeError):
            loop.run_green()

    def test_run_red_requires_repro(self):
        loop = TDDLoop()
        with self.assertRaises(ValueError):
            loop.run_red()


def main():
    suite = unittest.TestSuite()
    loader = unittest.TestLoader()
    for cls in (TraceRecorderTests, EvalHarnessTests, TDDLoopTests):
        suite.addTests(loader.loadTestsFromTestCase(cls))
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
