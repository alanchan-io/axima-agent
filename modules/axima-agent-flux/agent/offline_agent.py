# -*- coding: utf-8 -*-
"""完全离线智能体 v2 / Fully Offline Agent v2 —— 零 API 成本 / Zero API Cost

本地 Ollama 模型 + Axima-Flux 压缩，完全离线且无需付费。
Local Ollama model plus Axima-Flux compression; fully offline and free of charge.

v2 优化 / Improvements:
  - think:false 关闭思考模式以提升速度 / disable thinking mode for speed
  - 流式输出，即时显示 / streaming output for immediate display
  - 循环工具调用，支持连续多个工具 / iterative tool calls for consecutive tools
  - 按 token 数触发压缩，而非固定轮数 / compress by token count, not fixed turns
  - 会话自动保存与崩溃恢复 / session auto-save and crash recovery
  - MCP 工具接入 / MCP tool integration
  - token 与字符统计 / token and character statistics
  - 新工具：list_dir / search_files / append_file / new tools
  - Python 压缩后备方案，无需 Rust CLI 即可独立运行 / Python compression fallback for standalone use

用法 / Usage:
  py offline_agent.py
  py offline_agent.py --model qwen3.5:9b
  py offline_agent.py --no-compress
  py offline_agent.py --load session.json
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

# 确保同目录模块可从任意工作目录导入 / Ensure sibling modules import from any cwd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import ollama

from py_compress import compress as py_compress
from scenarios import get_scenario, list_scenarios
from session_manager import SessionManager
from token_counter import TokenBudget
from mcp_client import MCPManager

MCP_PREFIX = "mcp__"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(ROOT, "target", "release", "cli.exe")
if not os.path.exists(CLI):
    CLI = os.path.join(ROOT, "target", "release", "cli")

SYSTEM = """你是一个离线编程助手。你能用以下工具：
- read_file(path): 读文件
- write_file(path, content): 写文件
- append_file(path, content): 追加文件
- list_dir(path): 列出目录
- search_files(path, pattern): 搜索文件内容
- run_cmd(cmd): 执行命令
当你需要工具时，只输出一行 JSON：{"tool":"工具名","args":{...}}
否则正常回复。保持简洁。"""

COMPRESS_THRESHOLD = 8000  # 历史超过 8000 token 就压缩 / compress above 8000 tokens


def compress_history(messages, max_sentences=30):
    """压缩历史 / Compress history.

    优先使用 Rust CLI，不可用时退回 Python 实现。
    Prefer the Rust CLI; fall back to the Python implementation when unavailable.

    为避免多次压缩导致 system 消息无限累积，仅保留原始 system 消息，
    旧的压缩摘要并入 middle 重新压缩，其关键信息由新摘要继承。
    To prevent unbounded accumulation of system messages across repeated
    compressions, only the original system message is kept. Older compressed
    summaries are folded into the middle section so their key information is
    inherited by the new summary.
    """
    original_system = [m for m in messages
                       if m["role"] == "system" and "[压缩历史]" not in m.get("content", "")]
    recent = messages[-2:]
    # 旧压缩摘要必须并入 middle 一起重压缩，否则其关键信息会永久丢失。
    # Older compressed summaries MUST be folded into middle for re-compression,
    # otherwise their key information is permanently lost.
    middle = []
    for m in messages[1:-2]:
        if m["role"] == "system" and "[压缩历史]" in m.get("content", ""):
            middle.append({"role": "user", "content": "[旧摘要] " + m["content"]})
        else:
            middle.append(m)
    if len(middle) < 3:
        return messages, None

    payload = {"messages": [
        {"role": m["role"], "content": m["content"], "turn": i}
        for i, m in enumerate(middle)
    ], "max_sentences": max_sentences}

    result = None
    if os.path.exists(CLI):
        try:
            proc = subprocess.run(
                [CLI], input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30,
            )
            if proc.returncode == 0:
                result = json.loads(proc.stdout.decode("utf-8"))
                # 统一引擎标识，便于统计与调试 / unify engine label for stats and debugging
                result["engine"] = "rust"
        except Exception:
            pass

    if result is None:
        result = py_compress(middle, max_sentences)

    summary = result.get("summary", "")
    compressed = (original_system
                  + [{"role": "system", "content": "[压缩历史]\n" + summary}]
                  + recent)
    return compressed, result


def history_chars(messages):
    return sum(len(m.get("content", "")) for m in messages)


def build_mcp_manager(cfg):
    """根据配置创建 MCPManager；无服务器配置时返回 None。
    Create an MCPManager from config; return None when no servers are configured.
    """
    servers = cfg.get("mcp_servers") or []
    if not servers:
        return None
    try:
        return MCPManager(servers)
    except Exception as e:
        print("[MCP 启动失败 / MCP startup failed]", e)
        return None


def mcp_tool_names(mcp_manager):
    """把 MCP 工具包装成 mcp__<tool> 形式并去重。
    Wrap MCP tools as mcp__<tool> names, de-duplicated.
    """
    if not mcp_manager:
        return []
    try:
        tools = mcp_manager.all_tools()
    except Exception:
        tools = []
    names = []
    for client, tool in tools:
        raw = tool.get("name") if isinstance(tool, dict) else str(tool)
        if not raw:
            continue
        name = MCP_PREFIX + raw
        if name not in names:
            names.append(name)
    return names


def run_tool(name, args, allowed_tools=None, mcp_manager=None):
    """执行工具，返回结果字符串。
    Execute a tool and return the result string.

    allowed_tools 不为 None 时，仅允许执行列表内的工具。
    When allowed_tools is not None, only tools in the list may run.

    mcp_manager 不为 None 时，mcp__ 前缀的工具转发给 MCP 服务器。
    When mcp_manager is given, mcp__-prefixed tools are forwarded to MCP servers.
    """
    if allowed_tools is not None and name not in allowed_tools:
        return "tool not allowed in this scenario: " + name

    # MCP 工具 / MCP tools: mcp__<tool> -> MCPManager.call_tool
    if name.startswith(MCP_PREFIX):
        if mcp_manager is None:
            return "MCP not available: " + name
        raw = name[len(MCP_PREFIX):]
        try:
            result = mcp_manager.call_tool(raw, args)
        except Exception as e:
            return "MCP error: " + str(e)
        if isinstance(result, str):
            return result
        try:
            return json.dumps(result, ensure_ascii=False)
        except Exception:
            return str(result)

    # 参数校验：未知参数提示模型纠正，避免幻觉参数导致工具循环空转。
    # Validate parameters: warn about unknown args so the model can self-correct.
    TOOL_PARAMS = {
        "read_file": {"path"},
        "write_file": {"path", "content"},
        "append_file": {"path", "content"},
        "list_dir": {"path"},
        "search_files": {"path", "pattern"},
        "run_cmd": {"cmd"},
        "web_note": {"title", "content"},
        "web_fetch": {"url", "max_chars"},
        "web_search": {"query"},
        "web_api": {"url", "method", "headers", "body"},
    }
    if name in TOOL_PARAMS:
        unknown = set(args.keys()) - TOOL_PARAMS[name]
        if unknown:
            return ("unknown parameters for %s: %s. Valid parameters: %s" %
                    (name, ", ".join(sorted(unknown)), ", ".join(sorted(TOOL_PARAMS[name]))))

    import security
    from security import safe_path, safe_command

    # 需要路径的工具统一做沙箱校验 / sandbox check for all path-based tools
    path_tools = ("read_file", "write_file", "append_file", "list_dir", "search_files")
    if name in path_tools:
        ok, resolved, err = safe_path(args.get("path", "."))
        if not ok:
            return "blocked: " + err
        args = dict(args)
        args["path"] = resolved

    try:
        if name == "read_file":
            with open(args["path"], "r", encoding="utf-8") as f:
                return f.read()[:8000]
        elif name == "write_file":
            content = args.get("content", "")
            os.makedirs(os.path.dirname(args["path"]), exist_ok=True)
            with open(args["path"], "w", encoding="utf-8") as f:
                f.write(content)
            return "written: " + args["path"]
        elif name == "append_file":
            content = args.get("content", "")
            os.makedirs(os.path.dirname(args["path"]), exist_ok=True)
            with open(args["path"], "a", encoding="utf-8") as f:
                f.write(content)
            return "appended: " + args["path"]
        elif name == "list_dir":
            entries = os.listdir(args["path"])
            return "\n".join(entries[:100])
        elif name == "search_files":
            pattern = args.get("pattern", "")
            hits = []
            for root, dirs, files in os.walk(args["path"]):
                dirs[:] = [d for d in dirs if d not in (".git", "target", "__pycache__")]
                for fn in files:
                    fp = os.path.join(root, fn)
                    try:
                        with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                            for i, line in enumerate(f, 1):
                                if pattern in line:
                                    hits.append("%s:%d: %s" % (fp, i, line.strip()[:120]))
                                    if len(hits) >= 30:
                                        return "\n".join(hits)
                    except Exception:
                        pass
            return "\n".join(hits) if hits else "no matches"
        elif name == "run_cmd":
            cmd = args.get("cmd", "")
            ok, err = safe_command(cmd)
            if not ok:
                return "blocked: " + err
            # 命令在沙箱目录执行 / run inside the sandbox directory
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                               timeout=30, cwd=security.SANDBOX)
            return (r.stdout + r.stderr)[:4000]
        elif name in ("web_fetch", "web_search", "web_api"):
            # 上网能力（来自 axima-kit，带 SSRF 防护）/ web access via axima-kit
            kit_dir = os.path.join(os.path.dirname(ROOT), "axima", "axima-kit")
            if kit_dir not in sys.path:
                sys.path.insert(0, kit_dir)
            import web as web_tools
            if name == "web_fetch":
                r = web_tools.fetch(args.get("url", ""), max_chars=args.get("max_chars", 4000))
            elif name == "web_search":
                r = web_tools.search(args.get("query", ""))
            else:
                r = web_tools.api_call(args.get("url", ""), args.get("method", "GET"),
                                       args.get("headers"), args.get("body"))
            return (r["data"] if r["ok"] else "web error: " + str(r["error"]))[:6000]
        elif name == "web_note":
            # 本地笔记，不联网 / local note, no network access
            title = args.get("title", "note")
            content = args.get("content", "")
            # 清理标题，防止路径穿越（/ 与 \ 都替换）/ sanitize title against traversal
            safe_title = re.sub(r'[\\/:*?"<>|]', "_", title)[:50] or "note"
            path = os.path.join(security.SANDBOX, "agent", "notes", safe_title + ".md")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write("\n\n## " + title + "\n" + content)
            return "note saved: " + path
        else:
            return "unknown tool: " + name
    except Exception as e:
        return "error: " + str(e)


def parse_tool_call(reply):
    """从回复中解析工具调用。

    支持：纯 JSON、```json 代码块、以及「解释文字 + JSON」混合输出。
    Supports plain JSON, fenced code blocks, and JSON embedded in prose.
    """
    import re as _re

    # 1) 纯 JSON / plain JSON
    text = reply.strip()
    if text.startswith("{") and text.endswith("}"):
        try:
            data = json.loads(text)
            if "tool" in data:
                return data
        except Exception:
            pass

    # 2) ```json 代码块 / fenced code block
    for m in _re.finditer(r'```(?:json)?\s*(\{.*?\})\s*```', reply, _re.DOTALL):
        try:
            data = json.loads(m.group(1))
            if "tool" in data:
                return data
        except Exception:
            pass

    # 3) 嵌在文字中的 JSON：用括号平衡找完整对象（支持嵌套）
    #    JSON embedded in prose: find balanced {...} spans (supports nesting)
    for start, ch in enumerate(reply):
        if ch != "{":
            continue
        depth = 0
        in_string = False
        escaped = False
        for end in range(start, len(reply)):
            c = reply[end]
            if escaped:
                escaped = False
                continue
            if c == "\\" and in_string:
                escaped = True
                continue
            if c == '"':
                in_string = not in_string
                continue
            if in_string:
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(reply[start:end + 1])
                        if "tool" in data:
                            return data
                    except Exception:
                        pass
                    break
    return None


def re_sub_codeblock(text):
    import re
    m = re.search(r'```(?:json)?\s*(.*?)\s*```', text, re.DOTALL)
    return m.group(1).strip() if m else text


# 推理泄漏的开头模式：某些推理模型会把思考过程直接写进 content。
# 这些不是给用户的答案，必须从最终回复里剥离。
_REASONING_LEAK_PREFIXES = (
    "the user is asking", "the user wants", "the user said", "let me ",
    "we need to answer", "我们需要回答", "我们需要回答用户", "用户要求",
    "我需要", "让我", "回答用户", "i need to", "i should ",
)


def is_reasoning_leak(text):
    """检测回复是否以推理过程开头（而非真正答案）。"""
    if not text:
        return False
    head = text.strip()[:80].lower()
    return any(head.startswith(p) for p in _REASONING_LEAK_PREFIXES)


def strip_tool_json(text):
    """移除回复里残留的工具调用 JSON（纯 JSON 或 fenced 代码块）。"""
    import re as _re
    # 纯工具 JSON
    s = text.strip()
    if s.startswith("{") and s.endswith("}"):
        try:
            d = json.loads(s)
            if "tool" in d:
                return ""
        except Exception:
            pass
    # fenced json
    cleaned = _re.sub(r'```(?:json)?\s*\{.*?\}\s*```', '', text, flags=_re.DOTALL)
    # 工具 JSON 出现在开头、后面跟自然语言答案：剥离开头的 {...} 块
    stripped = cleaned.lstrip()
    if stripped.startswith("{"):
        depth = 0
        in_str = False
        esc = False
        for i, ch in enumerate(stripped):
            if esc:
                esc = False
                continue
            if ch == "\\" and in_str:
                esc = True
                continue
            if ch == '"':
                in_str = not in_str
                continue
            if in_str:
                continue
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    candidate = stripped[:i + 1]
                    try:
                        if "tool" in json.loads(candidate):
                            return stripped[i + 1:].strip()
                    except Exception:
                        pass
                    break
    return cleaned.strip()


def clean_final_reply(text, original_task=""):
    """清洗最终回复：去掉工具 JSON 与推理泄漏，返回可直接展示的答案。

    策略：
    1. 先剥离工具 JSON；
    2. 若以推理泄漏开头，尝试取第一个空行段之后的正文（真正的答案）；
    3. 若整段都是推理、找不到正文，返回空串，让调用方重新生成。
    """
    if not text:
        return ""
    text = strip_tool_json(text)
    if not text:
        return ""
    if not is_reasoning_leak(text):
        return text.strip()
    # 推理泄漏：按空行分段，丢掉推理段，保留看起来像答案的段落
    import re as _re
    parts = [p.strip() for p in _re.split(r'\n\s*\n', text) if p.strip()]
    answer_parts = [p for p in parts if not is_reasoning_leak(p)]
    if answer_parts:
        return "\n\n".join(answer_parts).strip()
    return ""


def call_model(model, messages, stream=True, think=False, cfg=None):
    """调用模型，返回完整文本 / Call a model and return the full text.

    支持本地 Ollama 流式输出与自定义 API 后端。
    Supports local Ollama streaming and custom API backends.
    """
    from config import load_config
    from model_provider import chat as provider_chat

    cfg = cfg or load_config()
    backend = cfg.get("backend", "ollama")

    # 本地 Ollama 且要求流式：逐块显示（带重试，避免连接失败直接崩溃）
    # Local Ollama streaming: display chunks, with retry on connection failure
    if backend == "ollama" and stream:
        import time
        kwargs = dict(
            model=model, messages=messages, think=think,
            options={"temperature": 0.3, "num_predict": 1024},
        )
        for attempt in range(2):
            full = ""
            try:
                for chunk in ollama.chat(**kwargs, stream=True):
                    piece = chunk["message"]["content"]
                    full += piece
                    sys.stdout.write(piece)
                    sys.stdout.flush()
                print()
                return full
            except Exception as e:
                if attempt == 0:
                    time.sleep(2)
                    continue
                return "[Ollama 错误 / Ollama error] " + str(e)

    # 其他情况：统一 provider（API 或 Ollama 非流式）
    # Other cases: unified provider (API or non-streaming Ollama)
    return provider_chat(cfg, messages, think=think, num_predict=1024)


def save_session(messages, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"messages": messages, "saved_at": time.time()}, f, ensure_ascii=False, indent=2)
    print("[会话已保存]", path)


def load_session(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("messages", [{"role": "system", "content": SYSTEM}])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="qwen3.5:4b")
    parser.add_argument("--scenario", default="coding",
                        choices=["daily", "coding", "office"],
                        help="使用场景 / scenario: daily, coding, office")
    parser.add_argument("--no-compress", action="store_true")
    parser.add_argument("--no-stream", action="store_true")
    parser.add_argument("--load", help="加载会话 JSON / load session JSON")
    parser.add_argument("--think", action="store_true", help="开启思考模式（慢）/ enable thinking (slow)")
    parser.add_argument("--gui", action="store_true", help="启动图形界面 / launch GUI")
    parser.add_argument("--api-setup", action="store_true", help="交互式配置 API / interactive API setup")
    args = parser.parse_args()

    from config import load_config, save_config, get_model
    cfg = load_config()

    if args.api_setup:
        print("=== API 配置 / API Configuration ===")
        backend = input("后端 / Backend (ollama/api) [%s]: " % cfg["backend"]).strip()
        if backend:
            cfg["backend"] = backend
        if cfg["backend"] == "api":
            base = input("API 地址 / API base URL [%s]: " % cfg["api_base_url"]).strip()
            if base:
                cfg["api_base_url"] = base
            import getpass
            key = getpass.getpass("API Key (输入不回显 / input hidden): ").strip()
            if key:
                cfg["api_key"] = key
            model = input("模型名 / Model [%s]: " % cfg["api_model"]).strip()
            if model:
                cfg["api_model"] = model
        else:
            model = input("Ollama 模型 / Ollama model [%s]: " % cfg["ollama_model"]).strip()
            if model:
                cfg["ollama_model"] = model
        site = input("网站地址 / Website (可选 / optional) [%s]: " % cfg["website"]).strip()
        if site:
            cfg["website"] = site
        path = save_config(cfg)
        print("配置已保存 / Configuration saved:", path)
        return

    if args.gui:
        from agent_gui import launch_gui
        launch_gui(model=args.model, scenario=args.scenario)
        return

    # 命令行模型参数覆盖配置 / CLI model argument overrides config
    if args.model != "qwen3.5:4b":
        if cfg["backend"] == "api":
            cfg["api_model"] = args.model
        else:
            cfg["ollama_model"] = args.model
    model = get_model(cfg)

    scenario = get_scenario(args.scenario)
    scenario_key = args.scenario
    system_prompt = scenario["system"]
    allowed_tools = list(scenario["tools"])

    # MCP 接入：把已连接服务器的工具加入允许列表 / attach connected MCP tools
    mcp_manager = build_mcp_manager(cfg)
    mcp_tools = mcp_tool_names(mcp_manager)
    if mcp_tools:
        allowed_tools = allowed_tools + mcp_tools

    # 会话管理与崩溃恢复检测 / session manager and crash-recovery detection
    session_manager = SessionManager()
    interrupted = session_manager.recover_latest()
    meta = {
        "scenario": scenario_key,
        "model": model,
        "backend": cfg["backend"],
        "tools": list(allowed_tools),
        "interrupted": True,
    }

    messages = load_session(args.load) if args.load else [{"role": "system", "content": system_prompt}]
    total_orig = 0
    total_comp = 0
    compress_count = 0

    print("=== 离线智能体 v3 / Offline Agent v3 (场景 / scenario: %s, 模型 / model: %s, 后端 / backend: %s) ===" %
          (scenario["name"], model, cfg["backend"]))
    print("输入 quit 退出 / save 保存会话 / stats 查看统计 / scenario 切换场景。")
    print("Input quit to exit, save to save session, stats for statistics, scenario to switch.")
    print("场景 / Scenario: %s" % scenario["description"])
    print("工具 / Tools: %s" % ", ".join(allowed_tools))
    print("MCP 工具 / MCP tools: %s" % (", ".join(mcp_tools) or "无 / none"))
    print("压缩: %s | 流式: %s | think: %s\n" %
          ("关" if args.no_compress else "开",
           "关" if args.no_stream else "开",
           "开" if args.think else "关"))
    if interrupted:
        print("[检测到未正常结束的会话 / interrupted session detected] %s (%d 条消息)" %
              (interrupted.get("name", "?"), len(interrupted.get("messages", []))))
        print("  可通过 --load <session.json> 恢复 / restore with --load <session.json>\n")

    try:
        while True:
            try:
                user_input = input("你: ").strip()
            except EOFError:
                session_manager.auto_save(messages, dict(meta, interrupted=False))
                print("\nbye")
                break
            except KeyboardInterrupt:
                # 视作异常中断，保留 interrupted 标记以便崩溃恢复。
                # Treat as abnormal interruption; keep the flag for crash recovery.
                print("\nbye")
                break
            if not user_input:
                continue
            if user_input.lower() in ("quit", "exit"):
                # 正常退出：写入最终快照并标记完成 / clean exit: final snapshot, mark complete
                session_manager.auto_save(messages, dict(meta, interrupted=False))
                break
            if user_input.lower() == "save":
                save_session(messages, "session.json")
                continue
            if user_input.lower() == "stats":
                report = TokenBudget().report(messages)
                print("[统计] 历史 %d 字符 / ~%d token, 压缩 %d 次, 累计压缩 %d -> %d" %
                      (report["characters"], report["tokens"], compress_count,
                       total_orig, total_comp))
                continue
            if user_input.lower().startswith("scenario"):
                # 运行时切换场景 / switch scenario at runtime
                parts = user_input.split()
                if len(parts) == 2 and parts[1] in ("daily", "coding", "office"):
                    scenario_key = parts[1]
                    scenario = get_scenario(parts[1])
                    allowed_tools = list(scenario["tools"]) + mcp_tools
                    messages[0] = {"role": "system", "content": scenario["system"]}
                    meta["scenario"] = scenario_key
                    meta["tools"] = list(allowed_tools)
                    print("[场景已切换 / Scenario switched]", scenario["name"])
                    print("工具 / Tools:", ", ".join(allowed_tools))
                else:
                    print("用法 / Usage: scenario daily|coding|office")
                continue

            messages.append({"role": "user", "content": user_input, "turn": len(messages)})

            # 按 token 数触发压缩（阈值可配置 / threshold is configurable）
            threshold = cfg.get("compress_threshold", COMPRESS_THRESHOLD)
            if not args.no_compress and TokenBudget().should_compress(messages, threshold):
                messages, cresult = compress_history(messages)
                if cresult:
                    compress_count += 1
                    total_orig += cresult.get("original_chars", 0)
                    total_comp += cresult.get("compressed_chars", 0)
                    print("[压缩] %d -> %d 字符 (%s 引擎), 现在 ~%d token" %
                          (cresult.get("original_chars", 0),
                           cresult.get("compressed_chars", 0),
                           cresult.get("engine", "rust"),
                           TokenBudget().report(messages)["tokens"]))

            # 调用模型（循环处理工具调用）
            tool_rounds = 0
            while tool_rounds < 5:  # 最多 5 轮工具，防止死循环
                print("Agent: ", end="", flush=True)
                reply = call_model(model, messages, stream=not args.no_stream, think=args.think, cfg=cfg)
                # 错误串不当成模型回复，避免污染历史 / don't persist error strings as model replies
                from model_provider import is_error_reply
                if is_error_reply(reply):
                    print("\n[错误 / Error] " + reply)
                    messages.pop()  # 移除刚加入的失败用户消息
                    break
                tool = parse_tool_call(reply)
                if tool is None:
                    messages.append({"role": "assistant", "content": reply, "turn": len(messages)})
                    print()
                    break
                # 执行工具（受当前场景的工具集限制，含 MCP 工具）
                result = run_tool(tool["tool"], tool.get("args", {}), allowed_tools, mcp_manager)
                print("[工具 %s] %s" % (tool["tool"], result[:120]))
                messages.append({"role": "assistant", "content": reply, "turn": len(messages)})
                messages.append({"role": "user", "content": "[工具结果] " + result, "turn": len(messages)})
                tool_rounds += 1
            else:
                # 达到工具调用上限，强制模型总结，避免向用户显示原始 JSON。
                # Tool-call limit reached: force the model to summarize instead of
                # showing a raw JSON tool call to the user.
                messages.append({"role": "user", "content": "已达到工具调用上限，请用自然语言总结刚才的执行结果。"})
                try:
                    final = call_model(model, messages, stream=not args.no_stream, think=args.think, cfg=cfg)
                    messages.append({"role": "assistant", "content": final})
                except Exception as e:
                    print("[总结失败 / summary failed]", e)
            print()

            # 每轮对话后自动保存（标记进行中，正常退出时标记为完成）
            # Auto-save after every turn (in-progress; marked complete on clean exit)
            session_manager.auto_save(messages, meta)
    finally:
        if mcp_manager:
            mcp_manager.stop_all()


if __name__ == "__main__":
    main()
