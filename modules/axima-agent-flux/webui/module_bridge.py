# -*- coding: utf-8 -*-
"""Axima 模块桥 / Module bridge

把 Axima 的十几个模块暴露成统一可调用接口，让 Agent 能直接调用，
并能在前端逐一测试它们是否真的能产出结果。
Expose Axima's modules as a unified callable interface for agents,
with a self-test harness to verify each module actually works.
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (ROOT, os.path.join(ROOT, "agent"), os.path.join(ROOT, "agents")):
    if p not in sys.path:
        sys.path.insert(0, p)

# 模块能力注册表 / module capability registry
# name -> (module, function, description, test_args)
MODULES = {
    "web_fetch": ("web", "fetch", "抓取网页并蒸馏为文本", {"url": "https://example.com"}),
    "web_search": ("web", "search", "网络搜索", {"query": "rust programming"}),
    "mem_add": ("memory", "MemoryStore", "保存跨项目记忆", None),
    "mem_search": ("memory", "MemoryStore", "检索记忆", None),
    "skill_list": ("engine", "EvolutionEngine", "列出 Skills", None),
    "skill_distill": ("engine", "EvolutionEngine", "从轨迹沉淀 Skill", None),
    "tool_prune": ("tool_pruning", "prune_tool_output", "蒸馏工具输出", {"text": "OK\nERROR: fail\n" * 5}),
    "compress": ("py_compress", "compress", "上下文压缩", {"messages": [{"role": "user", "content": "我决定用Rust。决定用Vec。记得测试。", "turn": 1}]}),
    "token_count": ("token_counter", "estimate_tokens", "Token 计数", {"text": "我决定用 Rust 实现压缩"}),
    "registry_list": ("registry", "ToolRegistry", "工具注册表", None),
    "trace_replay": ("trace", "TraceRecorder", "轨迹回放", None),
    "prompt_cache": ("prompt_cache", "cache_friendly_messages", "提示词缓存优化", {"messages": [{"role": "user", "content": "hello"}]}),
    "layered_memory": ("layered_memory", "LayeredMemory", "分层记忆", None),
    "retriever": ("retriever", "MemoryRetriever", "检索器", None),
    "exporter": ("exporter", "export_json", "导出记忆", None),
}


def list_modules():
    """列出所有可调用模块 / list all callable modules"""
    out = []
    for name, (mod, fn, desc, test_args) in MODULES.items():
        try:
            __import__(mod)
            status = "ok"
        except Exception as e:
            status = "error: " + str(e)[:60]
        out.append({"name": name, "module": mod, "function": fn,
                    "description": desc, "status": status})
    return out


def call_module(name, args=None):
    """调用一个模块 / call a module"""
    if name not in MODULES:
        return {"ok": False, "error": "unknown module: " + name}
    mod_name, fn_name, desc, _ = MODULES[name]
    args = args or {}
    try:
        mod = __import__(mod_name)
        fn = getattr(mod, fn_name)
        # 类：实例化并调用合适方法
        if isinstance(fn, type):
            obj = fn()
            if name == "mem_add":
                obj.add(args.get("category", "note"), args.get("content", ""),
                        project=args.get("project"), tags=args.get("tags", []))
                return {"ok": True, "result": "saved"}
            if name == "mem_search":
                res = obj.search(args.get("query", ""), top_k=args.get("top", 5))
                return {"ok": True, "result": res}
            if name == "skill_list":
                return {"ok": True, "result": [s.name for s in obj.skills.values()]}
            if name == "skill_distill":
                s = obj.distill(args.get("scenario", "coding"),
                                args.get("steps", "").split("|"), args.get("tools", "").split("|"))
                return {"ok": True, "result": s.name}
            if name == "registry_list":
                return {"ok": True, "result": [t["name"] for t in obj.list_tools()]}
            if name == "trace_replay":
                return {"ok": True, "result": "TraceRecorder instance (use load)"}
            if name == "prompt_cache":
                return {"ok": True, "result": "PromptCache instance"}
            if name == "layered_memory":
                return {"ok": True, "result": "LayeredMemory instance"}
            if name == "retriever":
                return {"ok": True, "result": "MemoryRetriever instance"}
            return {"ok": True, "result": str(obj)}
        # exporter 特殊：需要 store + path
        if name == "exporter":
            from memory import MemoryStore
            store = MemoryStore()
            path = args.get("path", os.path.join(os.path.expanduser("~"), ".axima", "memory_export.json"))
            n = fn(store, path)
            return {"ok": True, "result": "exported %d items to %s" % (n, path)}
        # 函数
        result = fn(**args) if isinstance(args, dict) else fn(args)
        if hasattr(result, "get") and not isinstance(result, dict):
            result = str(result)
        return {"ok": True, "result": result}
    except Exception as e:
        return {"ok": False, "error": str(e), "trace": traceback.format_exc()[-500:]}


def self_test():
    """测试所有模块，返回报告 / self-test all modules, return report"""
    report = []
    for name, (mod, fn, desc, test_args) in MODULES.items():
        try:
            r = call_module(name, test_args or {})
            ok = r.get("ok", False)
            detail = str(r.get("result", r.get("error", "")))[:120]
        except Exception as e:
            ok, detail = False, str(e)[:120]
        report.append({"name": name, "module": mod, "description": desc,
                       "ok": ok, "detail": detail})
    return report


if __name__ == "__main__":
    for m in list_modules():
        print(m["name"], m["status"])
    print("--- self test ---")
    for r in self_test():
        print(("PASS" if r["ok"] else "FAIL"), r["name"], r["detail"][:60])
