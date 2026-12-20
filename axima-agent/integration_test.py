# -*- coding: utf-8 -*-
"""全模块集成测试：验证 Agent 能真正调用各模块
Integration test: verify the Agent can actually USE all modules.

不只是各模块单独测试，而是模拟 Agent 工作流，实际调用各模块能力。
Not just unit tests — simulate an agent workflow calling each module's API.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for mod in ["axima-wire", "axima-mem", "axima-kit", "axima-evolve",
            "axima-flux", "axima-map", "axima-guard", "axima-bench"]:
    sys.path.insert(0, os.path.join(ROOT, mod))


def test_wire_in_agent():
    """Agent 用 wire 统一封装调用模型（注入 transport 模拟）"""
    from provider import WireClient
    # 模拟 Ollama 响应 / simulate Ollama response
    def fake_transport(request, timeout):
        return b'{"message":{"content":"hello from wire"}}'
    client = WireClient(backend="ollama", transport=fake_transport)
    reply = client.chat([{"role": "user", "content": "hi"}])
    assert "wire" in reply, reply
    print("  [OK] wire: 统一模型调用")


def test_mem_in_agent():
    """Agent 用 mem 存跨项目经验并检索"""
    from memory import MemoryStore
    from retriever import MemoryRetriever
    with tempfile.TemporaryDirectory() as d:
        with MemoryStore(os.path.join(d, "m.db")) as store:
            store.add("pitfall", "Windows 上 select 不支持管道，改用线程读",
                      project="Axima-Flux", tags=["windows", "python"])
            r = MemoryRetriever(store)
            text = r.retrieve_for_task("Windows 管道 select 报错")
            assert "线程" in text, text
        print("  [OK] mem: 跨项目经验检索")


def test_kit_in_agent():
    """Agent 用 kit 的安全工具读写文件"""
    from tools import read_file, write_file
    with tempfile.TemporaryDirectory() as d:
        w = write_file("a.txt", "hello", d)
        assert w["ok"], w
        r = read_file("a.txt", d)
        assert r["data"] == "hello", r
        # 路径穿越被拦截 / traversal blocked
        bad = read_file("../../etc/passwd", d)
        assert not bad["ok"], bad
        print("  [OK] kit: 沙箱工具读写")


def test_evolve_in_agent():
    """Agent 用 evolve 沉淀并复用 Skill"""
    from engine import EvolutionEngine
    with tempfile.TemporaryDirectory() as d:
        e = EvolutionEngine(d)
        e.distill("修复 import 错误", ["读报错", "搜索", "改路径"], ["read_file"])
        skill = e.match("Python ModuleNotFoundError")
        assert skill is not None, "应匹配到沉淀的 skill"
        assert len(skill.steps) == 3
        print("  [OK] evolve: Skill 沉淀与复用")


def test_flux_in_agent():
    """Agent 用 flux 蒸馏工具输出"""
    from tool_pruning import prune_tool_output
    lines = ["OK line %d" % i for i in range(200)] + ["ERROR: something failed"]
    text = "\n".join(lines)
    pruned = prune_tool_output(text, max_lines=30)
    assert "ERROR" in pruned, "报错行应保留"
    assert len(pruned.split("\n")) < 50
    print("  [OK] flux: 工具输出蒸馏")


def test_map_in_agent():
    """Agent 用 map 解析代码结构"""
    from ast_index import ASTIndex
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.py")
        with open(p, "w", encoding="utf-8") as f:
            f.write("def foo():\n    return 1\n\ndef bar():\n    return foo()\n")
        idx = ASTIndex()
        idx.index_file(p)
        callers = idx.get_callers("foo")
        assert "bar" in str(callers), callers
        print("  [OK] map: AST 调用关系")


def test_guard_in_agent():
    """Agent 用 guard 做权限确认（永远允许）"""
    from permissions import PermissionGuard, HIGH_RISK
    from confirm import ConfirmManager, ALWAYS
    with tempfile.TemporaryDirectory() as d:
        cm = ConfirmManager(os.path.join(d, "allow.json"), prompter=lambda a, x: ALWAYS)
        g = PermissionGuard(d, interactive_confirm=True, confirm_manager=cm)
        ok, reason = g.check("rm", {"cmd": "rm file.txt"})
        assert ok, reason
        print("  [OK] guard: 风险操作确认")


def test_bench_in_agent():
    """Agent 用 bench 记录轨迹"""
    from trace import TraceRecorder
    with tempfile.TemporaryDirectory() as d:
        t = TraceRecorder()
        t.start()
        t.record_call("qwen3.5:4b", [{"role": "user", "content": "hi"}],
                      "hello", 0.5, tokens_in=5, tokens_out=2)
        t.end()
        p = os.path.join(d, "trace.json")
        t.save(p)
        summary = t.replay_summary()
        assert "1" in str(summary), summary
        print("  [OK] bench: 轨迹记录")


def main():
    print("=" * 60)
    print("Axima 全模块集成测试 / integration test")
    print("=" * 60)
    tests = [
        test_wire_in_agent, test_mem_in_agent, test_kit_in_agent,
        test_evolve_in_agent, test_flux_in_agent, test_map_in_agent,
        test_guard_in_agent, test_bench_in_agent,
    ]
    failed = []
    for fn in tests:
        try:
            fn()
        except Exception as e:
            failed.append(fn.__name__)
            print("  [FAIL] %s: %s" % (fn.__name__, e))
    print("=" * 60)
    if failed:
        print("失败 / FAILED:", ", ".join(failed))
        sys.exit(1)
    print("[PASS] Agent 可实际调用全部 8 个模块 / agent can use all 8 modules")


if __name__ == "__main__":
    main()
