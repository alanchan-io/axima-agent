# -*- coding: utf-8 -*-
"""Axima 统一 CLI / Axima unified CLI

把所有 Axima 模块串成一个入口：
  axima agent     启动 Agent（daily/coding/office）
  axima web       上网（fetch/search）
  axima skill     Skill 自创建与复用
  axima mem       跨项目记忆
  axima compress  上下文压缩
  axima bench     评测
  axima tool      工具注册表/MCP
  axima gui       图形界面

One entry point for all Axima modules.
"""
import argparse
import functools
import os
import sys

AXIMA = os.path.dirname(os.path.abspath(__file__))       # <repo>/axima
ROOT = os.path.dirname(AXIMA)                             # <repo>
# 合并后原 context-compress 运行时保留在旧模块快照中
FLUX = os.path.join(ROOT, "modules", "axima-agent-flux")

# 各模块路径 / module paths
for mod in ["axima-wire", "axima-mem", "axima-kit", "axima-evolve",
            "axima-flux", "axima-map", "axima-guard", "axima-bench",
            "axima-agent", "axima-sim", "axima-term"]:
    path = os.path.join(ROOT, mod)
    if os.path.isdir(path):
        sys.path.insert(0, path)


def cmd_agent(args):
    """启动 Agent / Launch an agent"""
    sys.path.insert(0, os.path.join(FLUX, "agents"))
    sys.path.insert(0, os.path.join(FLUX, "agent"))
    from loader import list_agents
    name = args.agent or "coding"
    if name not in list_agents():
        print("可用 Agent / available:", ", ".join(list_agents()))
        return
    os.chdir(FLUX)
    from run import run_cli
    from loader import load_agent
    run_cli(load_agent(name), model=args.model)


def cmd_web(args):
    """上网 / Web access"""
    from web import fetch, search
    if args.web_action == "search":
        r = search(args.query)
    else:
        r = fetch(args.url, max_chars=args.max_chars)
    print(r["data"] if r["ok"] else "error: " + str(r["error"]))


def cmd_skill(args):
    """Skill 管理 / Skill management"""
    from engine import EvolutionEngine
    e = EvolutionEngine()
    if args.skill_action == "list":
        for s in e.skills.values():
            print("  %s (成功 %d/失败 %d)" % (s.name, s.success_count, s.fail_count))
    elif args.skill_action == "add":
        s = e.distill(args.scenario, args.steps.split("|"),
                      args.tools.split("|") if args.tools else [])
        print("已创建 skill / created:", s.name)
    elif args.skill_action == "match":
        s = e.match(args.query)
        print(("匹配 / matched: " + s.name + "\n" + "\n".join("%d. %s" % (i, x)
              for i, x in enumerate(s.steps, 1))) if s else "无匹配 / no match")
    elif args.skill_action == "stats":
        print(e.stats())


def cmd_mem(args):
    """记忆库 / Memory store"""
    from memory import MemoryStore
    with MemoryStore() as store:
        if args.mem_action == "add":
            store.add(args.category, args.content, project=args.project,
                      tags=args.tags.split(",") if args.tags else [])
            print("已保存 / saved")
        elif args.mem_action == "search":
            for m in store.search(args.query, top_k=args.top):
                print("  [%s] %s" % (m["category"], m["content"][:120]))
        elif args.mem_action == "list":
            for m in store.list_all(project=args.project):
                print("  #%d [%s] %s" % (m["id"], m["category"], m["content"][:100]))
        elif args.mem_action == "stats":
            print(store.stats())


def cmd_compress(args):
    """上下文压缩 / Context compression"""
    from tool_pruning import prune_tool_output
    if args.text:
        text = args.text
    elif args.file:
        with open(args.file, "r", encoding="utf-8") as f:
            text = f.read()
    else:
        text = sys.stdin.read()
    if args.prune:
        out = prune_tool_output(text, max_lines=args.max_lines)
    else:
        sys.path.insert(0, os.path.join(FLUX, "agent"))
        from py_compress import compress
        msgs = [{"role": "user", "content": text, "turn": 1}]
        out = compress(msgs, max_sentences=args.max_sentences)["summary"]
    print(out)


def cmd_bench(args):
    """评测 / Evaluation"""
    from trace import TraceRecorder
    if args.bench_action == "replay":
        if not args.file:
            print("用法 / usage: axima bench replay --file <trace.json>")
            return
        t = TraceRecorder.load(args.file)
        print(t.replay_summary())
    else:
        print("用法 / usage: axima bench replay --file <trace.json>")


def cmd_tool(args):
    """工具/MCP / Tools & MCP"""
    from registry import ToolRegistry
    from tools import read_file, write_file, list_dir, search_files, run_command
    reg = ToolRegistry()
    root = os.getcwd()
    for name, fn in [("read_file", read_file), ("write_file", write_file),
                     ("list_dir", list_dir), ("search_files", search_files),
                     ("run_command", run_command)]:
        reg.register(name, functools.partial(fn, root=root),
                     {"name": name, "description": name})
    if args.tool_action == "list":
        for t in reg.list_tools():
            print("  " + t["name"])


def cmd_gui(args):
    """图形界面 / GUI

    GUI 需要 Windows Python（tkinter）。WSL 的 Python 通常没有 tkinter，
    此时提示改用 Windows 的 axima.cmd gui。
    GUI needs Windows Python (tkinter). Under WSL, hint to use axima.cmd gui.
    """
    try:
        import tkinter  # noqa: F401
    except ImportError:
        print("GUI 需要 Windows Python（tkinter）。")
        print("请在 CMD/PowerShell 使用: axima gui")
        print("GUI requires Windows Python (tkinter). Run 'axima gui' in CMD/PowerShell.")
        return
    sys.path.insert(0, os.path.join(FLUX, "agent"))
    from agent_gui import launch_gui
    launch_gui(model=args.model, scenario=args.scenario)


def build_parser():
    p = argparse.ArgumentParser(prog="axima", description="Axima 统一 CLI / unified CLI")
    sub = p.add_subparsers(dest="command")

    a = sub.add_parser("agent", help="启动 Agent / launch agent")
    a.add_argument("agent", nargs="?", help="daily/coding/office")
    a.add_argument("--model")
    a.set_defaults(fn=cmd_agent)

    w = sub.add_parser("web", help="上网 / web access")
    w.add_argument("web_action", choices=["fetch", "search"])
    w.add_argument("target", help="URL 或搜索词 / URL or query")
    w.add_argument("--max-chars", type=int, default=4000)
    w.set_defaults(fn=cmd_web)

    s = sub.add_parser("skill", help="Skill 管理 / skill management")
    s.add_argument("skill_action", choices=["list", "add", "match", "stats"])
    s.add_argument("--scenario")
    s.add_argument("--steps", help="用 | 分隔 / separated by |")
    s.add_argument("--tools")
    s.add_argument("--query")
    s.set_defaults(fn=cmd_skill)

    m = sub.add_parser("mem", help="记忆库 / memory")
    m.add_argument("mem_action", choices=["add", "search", "list", "stats"])
    m.add_argument("--content")
    m.add_argument("--category", default="note")
    m.add_argument("--project")
    m.add_argument("--tags")
    m.add_argument("--query")
    m.add_argument("--top", type=int, default=5)
    m.set_defaults(fn=cmd_mem)

    c = sub.add_parser("compress", help="上下文压缩 / compression")
    c.add_argument("--text")
    c.add_argument("--file")
    c.add_argument("--prune", action="store_true", help="工具输出蒸馏")
    c.add_argument("--max-chars", type=int, default=4000)
    c.add_argument("--max-lines", type=int, default=50)
    c.add_argument("--max-sentences", type=int, default=30)
    c.set_defaults(fn=cmd_compress)

    b = sub.add_parser("bench", help="评测 / evaluation")
    b.add_argument("bench_action", nargs="?", default="replay")
    b.add_argument("--file")
    b.set_defaults(fn=cmd_bench)

    t = sub.add_parser("tool", help="工具列表 / list tools")
    t.add_argument("tool_action", nargs="?", default="list")
    t.set_defaults(fn=cmd_tool)

    g = sub.add_parser("gui", help="图形界面 / GUI")
    g.add_argument("--model")
    g.add_argument("--scenario", default="coding")
    g.set_defaults(fn=cmd_gui)

    return p


def main():
    p = build_parser()
    args = p.parse_args()
    if not hasattr(args, "fn"):
        p.print_help()
        return
    # web 的 target 映射到 query/url
    if args.command == "web":
        if args.web_action == "search":
            args.query = args.target
        else:
            args.url = args.target
    args.fn(args)


if __name__ == "__main__":
    main()
