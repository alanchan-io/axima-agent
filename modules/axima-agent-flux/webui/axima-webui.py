# -*- coding: utf-8 -*-
"""Axima WebUI — 现代网页界面后端 / Modern web UI backend

用 Python 标准库 http.server 提供 REST API，前端是单文件 index.html。
仿 Claude 网页风格，100% 自研，零外部依赖。
Standard-library HTTP server + self-contained HTML frontend. No external deps.

新增能力 / New capabilities:
  - 主动提问：Agent/工具可主动向用户发问，前端长轮询取题并回答。
    Proactive ask: agent/tools raise questions; frontend long-polls and answers.
  - 多问题并发：并行调用 provider_chat（最多 5 并发），前端轮询任务进度。
    Parallel tasks: run provider_chat concurrently (max 5); frontend polls progress.
  - 桌面通知：任务完成/提问时弹 Windows 通知（非阻塞）。
    Desktop notification on task completion / new question (non-blocking).
"""
import json
import os
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEBUI_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "agent"))
sys.path.insert(0, os.path.join(ROOT, "agents"))
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "axima", "axima-kit"))

from config import load_config, save_config  # noqa: E402
from model_provider import chat as provider_chat, is_error_reply  # noqa: E402
import model_provider as _mp  # noqa: E402  用于读取 LAST_REASONING 供 UI 展示思考过程
from loader import list_agents, load_agent  # noqa: E402
from offline_agent import parse_tool_call, run_tool  # noqa: E402
from token_counter import TokenBudget, estimate_tokens  # noqa: E402
from py_compress import compress as py_compress  # noqa: E402
from agent_engine import (ToolPruner, OverflowGuard, RepeatGuard,  # noqa: E402
                          EventLog, TeamBoard, is_overflow)
from plugin_market import PluginMarket  # noqa: E402
import telemetry as TELEM  # noqa: E402
import workspace_store as WS  # noqa: E402

try:
    from session_manager import SessionManager
    SESSIONS = SessionManager()
except Exception:
    SESSIONS = None

# 全局会话状态（内存）/ global session state
STATE = {
    "agent": "coding",
    "workspace": "default",
    "messages": [],
    "session_id": None,
    "pending_confirm": None,
    "busy": False,
    # 待回答问题队列：{id, question, options, status, answer}
    # Pending question queue: {id, question, options, status, answer}
    # status: pending -> asked -> answered
    "pending_questions": [],
    # 并发任务表：id -> {id, question, status, reply, created}
    # Parallel task table: id -> {id, question, status, reply, created}
    # status: running -> done / error
    "tasks": {},
}

# 系统工程组件 / Systems-engineering components (singletons)
ENGINE = {
    "pruner": ToolPruner(),          # 工具结果预剪枝
    "repeat": RepeatGuard(),         # 循环卫生
    "event_log": EventLog(),         # 可逆日志（检查点/回放）
    "team": TeamBoard(),             # 多 Agent 共享任务板（owner/blockedBy/CAS）
    "plugins": PluginMarket(),       # 插件市场（发现/安装/热更）
    "telemetry": TELEM.Telemetry(log_path=os.path.join(WEBUI_DIR, ".telemetry.jsonl")),
}

# 保护 STATE["pending_questions"] / STATE["tasks"] 的锁（可重入）
# Lock protecting STATE["pending_questions"] and STATE["tasks"] (re-entrant).
STATE_LOCK = threading.RLock()

# 并发任务执行器：全局最多 5 个并发 / Global executor: at most 5 concurrent tasks.
MAX_PARALLEL = 5
TASK_EXECUTOR = ThreadPoolExecutor(max_workers=MAX_PARALLEL, thread_name_prefix="axima-parallel")

# 长轮询参数（测试时可改小以加速）/ Long-poll settings (tests may shrink these).
ASK_POLL_TIMEOUT = 2.0
ASK_POLL_INTERVAL = 0.1

# 桌面通知弹窗冷却时间（秒），避免连续提问骚扰用户。
# Desktop MessageBox cooldown (seconds) to avoid spamming the user.
NOTIFY_COOLDOWN = 3.0
_last_popup_ts = 0.0
_IS_WINDOWS = sys.platform == "win32"


def build_messages():
    """构造发给模型的消息（含 system）/ Build messages for the model"""
    agent = load_agent(STATE["agent"])
    msgs = [{"role": "system", "content": agent["system_prompt"]}]
    msgs.extend(STATE["messages"])
    return msgs, agent


def do_compress():
    """压缩历史 / Compress history"""
    if len(STATE["messages"]) < 4:
        return False
    msgs = STATE["messages"]
    result = py_compress(msgs, max_sentences=20)
    summary = "[压缩历史]\n" + result["summary"]
    STATE["messages"] = [
        {"role": "system", "content": summary},
        msgs[-1],
    ]
    return True


# ---------------------------------------------------------------------------
# 桌面通知 / Desktop notification
# ---------------------------------------------------------------------------
def notify(title, message):
    """发送桌面通知（非阻塞）/ Send a desktop notification (non-blocking).

    分级降级：winotify → BurntToast(PowerShell) → MessageBoxW(独立线程)。
    全部在后台线程执行，绝不阻塞 HTTP 请求处理。
    Tiered fallback: winotify → BurntToast (PowerShell) → MessageBoxW (own thread).
    Everything runs on a background thread; HTTP handlers are never blocked.
    """
    threading.Thread(
        target=_notify_worker,
        args=(str(title), str(message)),
        daemon=True,
        name="axima-notify",
    ).start()


def _notify_worker(title, message):
    """通知工作线程 / Notification worker.

    可按需把 MessageBox 方案替换为 toast（这里已预留 winotify 分支）。
    Swap the MessageBox tier for a toast here if desired (winotify tier is ready).
    """
    global _last_popup_ts

    # 方案 1：winotify（可选，未安装则跳过）/ Tier 1: winotify (optional).
    try:
        from winotify import Notification
        toast = Notification(app_id="Axima WebUI", title=title, msg=message)
        toast.show()
        return
    except Exception:
        pass

    # 方案 2：BurntToast（可能未安装）/ Tier 2: BurntToast (may be missing).
    try:
        esc = lambda s: s.replace("'", "''").replace("\r", " ").replace("\n", " ")
        ps = "New-BurntToastNotification -Text '%s','%s'" % (esc(title), esc(message))
        subprocess.Popen(
            ["powershell", "-NoProfile", "-Command", ps],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return
    except Exception:
        pass

    # 方案 3：MessageBoxW（最稳，独立线程不阻塞）/ Tier 3: MessageBoxW (reliable).
    if not _IS_WINDOWS:
        return
    now = time.monotonic()
    with STATE_LOCK:
        if now - _last_popup_ts < NOTIFY_COOLDOWN:
            return
        _last_popup_ts = now
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, message, title, 0x40)  # 0x40 = info icon
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 主动提问 / Proactive ask
# ---------------------------------------------------------------------------
def raise_question(question, options=None):
    """Agent/工具主动提出问题并入队 / Agent or tool proactively raises a question.

    返回入队的问题字典 / Return the queued question dict.
    """
    item = {
        "id": uuid.uuid4().hex,
        "question": str(question),
        "options": list(options or []),
        "status": "pending",
        "answer": None,
    }
    with STATE_LOCK:
        STATE["pending_questions"].append(item)
    notify("Axima 提问 / Axima asks", item["question"])
    return dict(item)


def poll_question(timeout=None):
    """长轮询取一个待回答问题 / Long-poll for one pending question.

    取到后把状态置为 asked，避免重复弹窗；超时返回 None。
    Marks the item as asked to avoid duplicate popups; returns None on timeout.
    """
    if timeout is None:
        timeout = ASK_POLL_TIMEOUT
    deadline = time.monotonic() + timeout
    while True:
        with STATE_LOCK:
            for q in STATE["pending_questions"]:
                if q["status"] == "pending":
                    q["status"] = "asked"
                    return {k: q[k] for k in ("id", "question", "options", "status", "answer")}
        if time.monotonic() >= deadline:
            return None
        time.sleep(ASK_POLL_INTERVAL)


def answer_question(qid, answer):
    """回答指定问题 / Answer a specific question by id."""
    with STATE_LOCK:
        for q in STATE["pending_questions"]:
            if q["id"] == qid:
                q["status"] = "answered"
                q["answer"] = answer
                return True
    return False


# ---------------------------------------------------------------------------
# 多问题并发 / Parallel tasks
# ---------------------------------------------------------------------------
def start_parallel_tasks(questions, cfg, agent_name):
    """并行发起多个问题 / Start multiple questions in parallel.

    每个问题用 agent 的 system_prompt + 单条 user 消息独立构造 messages。
    实际并发由 TASK_EXECUTOR(max_workers=5) 限制，超出部分排队。
    Each question builds its own messages from the agent system_prompt + one user
    message. Concurrency is capped at 5 by TASK_EXECUTOR; extras are queued.
    """
    out = []
    for raw in questions:
        question = str(raw)
        tid = uuid.uuid4().hex
        with STATE_LOCK:
            STATE["tasks"][tid] = {
                "id": tid,
                "question": question,
                "status": "running",
                "reply": None,
                "created": time.strftime("%H:%M:%S"),
            }
        TASK_EXECUTOR.submit(_run_parallel_task, tid, question, cfg, agent_name)
        out.append({"id": tid, "question": question, "status": "running"})
    return out


def _run_parallel_task(tid, question, cfg, agent_name):
    """后台处理单个并发问题 / Background worker for one parallel task."""
    try:
        agent = load_agent(agent_name)
        msgs = [
            {"role": "system", "content": agent.get("system_prompt", "")},
            {"role": "user", "content": question},
        ]
        reply = provider_chat(
            cfg, msgs,
            num_predict=agent.get("max_tokens", 1024),
            temperature=agent.get("temperature", 0.3),
        )
        with STATE_LOCK:
            STATE["tasks"][tid]["status"] = "done"
            STATE["tasks"][tid]["reply"] = reply
        notify("任务完成 / Task done", question[:80])
    except Exception as e:
        with STATE_LOCK:
            if tid in STATE["tasks"]:
                STATE["tasks"][tid]["status"] = "error"
                STATE["tasks"][tid]["reply"] = "[错误 / error] " + str(e)


def get_task_statuses():
    """返回所有并发任务状态的快照 / Return a snapshot of all task statuses."""
    with STATE_LOCK:
        return {k: dict(v) for k, v in STATE["tasks"].items()}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data, content_type="application/json"):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8") if not isinstance(data, bytes) else data
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length", 0))
        if not n:
            return {}
        return json.loads(self.rfile.read(n).decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/" or path == "/index.html":
            p = os.path.join(WEBUI_DIR, "index.html")
            if os.path.exists(p):
                with open(p, "rb") as f:
                    self._send(200, f.read(), "text/html; charset=utf-8")
            else:
                self._send(404, {"error": "index.html not found"})
            return

        if path in ("/logo.png", "/logo.ico", "/favicon.ico"):
            name = "logo.ico" if path == "/favicon.ico" else path.lstrip("/")
            p = os.path.join(WEBUI_DIR, name)
            if os.path.exists(p):
                ctype = "image/x-icon" if name.endswith(".ico") else "image/png"
                with open(p, "rb") as f:
                    self._send(200, f.read(), ctype)
            else:
                self._send(404, {"error": "not found"})
            return

        if path == "/api/status":
            cfg = load_config()
            tokens = sum(estimate_tokens(m.get("content", "")) for m in STATE["messages"])
            self._send(200, {
                "agent": STATE["agent"],
                "workspace": STATE.get("workspace", "default"),
                "model": cfg.get("api_model") if cfg.get("backend") == "api" else cfg.get("ollama_model"),
                "backend": cfg.get("backend"),
                "tokens": tokens,
                "limit": cfg.get("compress_threshold", 8000),
                "turns": sum(1 for m in STATE["messages"] if m.get("role") == "user"),
                "compressed": any("[压缩历史]" in str(m.get("content", "")) for m in STATE["messages"]),
                "agents": list_agents(),
            })
            return

        if path == "/api/sessions":
            agent_filter = qs.get("agent", [None])[0]
            ws_filter = qs.get("workspace", [None])[0]
            sessions = WS.list_sessions(project=ws_filter, agent=agent_filter)
            out = [{"id": x["path"], "name": x["name"], "time": x["time"],
                    "count": x["count"], "agent": x["agent"], "workspace": x.get("project", x.get("workspace", "default"))}
                   for x in sessions]
            self._send(200, out)
            return

        if path == "/api/session":
            sid = qs.get("id", [None])[0]
            data = WS.load_session(sid) if sid else None
            if data:
                STATE["messages"] = data.get("messages", [])
                STATE["session_id"] = data.get("name")
                STATE["agent"] = data.get("agent", STATE["agent"])
                STATE["workspace"] = data.get("workspace", STATE["workspace"])
                self._send(200, {"messages": STATE["messages"], "agent": STATE["agent"],
                                 "workspace": STATE["workspace"]})
                return
            self._send(200, {"messages": []})
            return

        if path == "/api/models":
            # 从 API 动态拉取真实模型列表 / fetch real model list from API
            models = []
            cfg = load_config()
            try:
                import urllib.request as _ur
                req = _ur.Request(cfg["api_base_url"].rstrip("/") + "/models",
                                  headers={"Authorization": "Bearer " + cfg.get("api_key", "")})
                data = json.loads(_ur.urlopen(req, timeout=8).read().decode("utf-8"))
                models = [m.get("id") for m in data.get("data", []) if m.get("id")]
            except Exception:
                models = [cfg.get("api_model", "deepseek-v4.1-flash")]
            self._send(200, {
                "models": models,
                "current": cfg.get("api_model", ""),
                "thinking_levels": ["minimal", "low", "medium", "high", "max"],
                "current_thinking": cfg.get("thinking_level", "medium"),
            })
            return

        if path == "/api/config":
            # 读取配置（前端 settings 用）/ read config for frontend settings
            cfg = load_config()
            cfg["api_key"] = "****" if cfg.get("api_key") else ""
            self._send(200, cfg)
            return

        if path == "/api/folders":
            # 注册的文件夹（真实 OS 路径）+ Git 信息 / registered folders + git info
            self._send(200, {"folders": WS.list_folders()})
            return

        if path == "/api/projects":
            self._send(200, {"projects": WS.list_projects()})
            return

        if path == "/api/modules":
            # 可调用模块列表 / callable module list
            try:
                import module_bridge as MB
                self._send(200, {"modules": MB.list_modules()})
            except Exception as e:
                self._send(200, {"modules": [], "error": str(e)})
            return

        if path == "/api/modules/selftest":
            # 测试所有模块是否真能产出 / test all modules actually work
            try:
                import module_bridge as MB
                self._send(200, {"report": MB.self_test()})
            except Exception as e:
                self._send(200, {"report": [], "error": str(e)})
            return

        if path == "/api/workspaces":
            self._send(200, {"workspaces": WS.list_projects()})
            return

        if path == "/api/plugins":
            # 插件列表（含热重载）/ plugin list (hot-reloaded)
            ENGINE["plugins"].reload()
            self._send(200, {"plugins": ENGINE["plugins"].list()})
            return

        if path == "/api/telemetry":
            # 遥测状态（脱敏后）/ telemetry status (redacted)
            self._send(200, ENGINE["telemetry"].status())
            return

        if path == "/api/parallel/status":
            # 所有并发任务状态列表 / List of all parallel task statuses
            self._send(200, list(get_task_statuses().values()))
            return

        if path == "/api/team":
            # 多 Agent 共享任务板快照 / shared multi-agent task board snapshot
            self._send(200, ENGINE["team"].snapshot())
            return

        self._send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path
        body = self._body()

        if path == "/api/chat":
            msg = body.get("message", "")
            if not msg:
                self._send(400, {"error": "empty message"})
                return
            # 新用户消息清零循环卫生计数（对标 DSH：new user message clears chains）
            ENGINE["repeat"].reset()
            STATE["messages"].append({"role": "user", "content": msg, "turn": len(STATE["messages"])})
            compressed = do_compress()
            msgs, agent = build_messages()
            cfg = load_config()
            # 真正的多轮工具循环 / real multi-round tool loop
            # 每轮：调模型 → 解析工具 → 执行 → 结果喂回 → 再调，直到无工具或到上限。
            try:
                max_rounds = int(cfg.get("max_tool_rounds", 8) or 8)
            except (TypeError, ValueError):
                max_rounds = 8
            max_rounds = max(1, min(max_rounds, 32))
            max_tokens = agent.get("max_tokens", 1024)
            temperature = agent.get("temperature", 0.3)
            steps = []  # Agent 执行时间线，前端可视化 / execution timeline for UI
            try:
                reply = ""
                tool = None
                # 系统工程③：溢出恢复闭环（检测 CONTEXT_WINDOW_EXCEEDED → 压缩 → 重试）
                def _call(messages):
                    return provider_chat(cfg, messages, num_predict=max_tokens,
                                         temperature=temperature)
                overflow_guard = OverflowGuard(
                    compress_fn=lambda m: (do_compress(), build_messages()[0])[1],
                    max_retries=1,
                )
                for round_i in range(max_rounds):
                    # 关键修复：每一轮都传 temperature（原第二轮漏传，导致配置不生效）
                    reply, retried = overflow_guard.recover(_call, msgs)
                    ENGINE["telemetry"].event("model.call", {
                        "model": cfg.get("api_model", ""), "backend": cfg.get("backend", ""),
                        "round": round_i + 1, "tokens": estimate_tokens(reply),
                        "overflow_retry": bool(retried),
                    })
                    if retried:
                        steps.append({"kind": "overflow", "round": round_i + 1,
                                      "tool": "", "result": "检测到上下文溢出，已自动压缩并重试",
                                      "ok": True, "ms": 0})
                    if is_error_reply(reply):
                        self._send(200, {"reply": reply, "error": True, "steps": steps})
                        return
                    tool = parse_tool_call(reply)
                    if not tool:
                        break
                    # 执行工具 + 记录步骤（失败也补结果，保证工具调用/结果配对）
                    t0 = time.time()
                    tool_name = tool.get("tool", "")
                    tool_args = tool.get("args", {})
                    try:
                        result = run_tool(tool_name, tool_args, agent.get("tools"))
                        ok = True
                    except Exception as ex:
                        result = "[工具执行异常] " + str(ex)
                        ok = False
                    # 系统工程①：工具结果预剪枝（超长结果 head/tail 保留，免掉压缩）
                    result, pruned = ENGINE["pruner"].prune(result)
                    # 系统工程②：循环卫生（重复工具提醒，只提醒不中断）
                    reminder = ENGINE["repeat"].note(tool_name, tool_args, ok)
                    # 无论成败都把结果喂回模型（保证工具调用/结果配对完整）
                    STATE["messages"].append({"role": "assistant", "content": reply})
                    STATE["messages"].append({"role": "user", "content": "[工具结果] " + result})
                    if reminder:
                        STATE["messages"].append({"role": "user", "content": reminder})
                        steps.append({"kind": "reminder", "round": round_i + 1,
                                      "tool": "", "result": reminder[:200],
                                      "ok": True, "ms": 0})
                    msgs, _ = build_messages()
                    steps.append({
                        "kind": "tool", "round": round_i + 1,
                        "tool": tool_name, "args": tool_args,
                        "result": result[:400], "ok": ok, "pruned": pruned,
                        "ms": int((time.time() - t0) * 1000),
                    })
                    ENGINE["telemetry"].event("tool.call", {
                        "tool": tool_name, "ok": ok, "pruned": pruned,
                        "ms": int((time.time() - t0) * 1000),
                    })
                else:
                    # 达到工具轮次上限：强制模型总结，避免把工具 JSON 当最终回复
                    if tool:
                        STATE["messages"].append({"role": "assistant", "content": reply})
                        STATE["messages"].append({
                            "role": "user",
                            "content": "[系统] 已达到工具调用上限，请直接给出最终答案，不要再调用工具。",
                        })
                        msgs, _ = build_messages()
                        reply = provider_chat(cfg, msgs, num_predict=max_tokens,
                                              temperature=temperature)
                        steps.append({"kind": "limit", "round": max_rounds + 1,
                                      "tool": "", "result": "达到工具调用上限，已请求模型总结",
                                      "ok": True, "ms": 0})
                STATE["messages"].append({"role": "assistant", "content": reply})
                if SESSIONS:
                    try:
                        import re as _re
                        # 会话名：用 session_id 或从第一条用户消息生成标题
                        sid = STATE.get("session_id")
                        if not sid:
                            first = next((m.get("content", "") for m in STATE["messages"] if m.get("role") == "user"), "新會話")
                            title = _re.sub(r'[\\/:*?"<>|]', '', str(first))[:24].strip() or "新會話"
                            sid = title
                            STATE["session_id"] = sid
                        # 存到 workspace/agent/日期/标题.json（对标 DSH workspace）
                        meta = {"agent": STATE["agent"], "model": cfg.get("api_model"),
                                "session_id": sid, "interrupted": False,
                                "workspace": STATE.get("workspace", "default")}
                        ws = STATE.get("workspace", "default") or "default"
                        WS.create_project(ws)
                        WS.save_session(ws, STATE["agent"], sid, STATE["messages"], meta)
                        # 未分配对话（default workspace）写 AI 记忆
                        if ws == "default":
                            try:
                                last = STATE["messages"][-1].get("content", "")[:200]
                                if last:
                                    WS.add_memory(last, project=ws, source="unassigned")
                            except Exception:
                                pass
                    except Exception:
                        pass
                tokens = sum(estimate_tokens(m.get("content", "")) for m in STATE["messages"])
                tool_info = None
                if steps:
                    first_tool = next((s for s in steps if s["kind"] == "tool"), None)
                    if first_tool:
                        tool_info = {"tool": first_tool["tool"], "result": first_tool["result"]}
                self._send(200, {
                    "reply": reply, "compressed": compressed, "tokens": tokens,
                    "tool": tool_info, "steps": steps, "rounds": len(steps),
                    "reasoning": getattr(_mp, "LAST_REASONING", "")[:600] if cfg.get("backend") == "api" else "",
                })
            except Exception as e:
                self._send(200, {"reply": "[错误] " + str(e), "error": True, "steps": steps})
            return

        if path == "/api/new":
            STATE["messages"] = []
            STATE["session_id"] = None
            # 新对话默认回到 default 项目 / new chat resets to default project
            STATE["workspace"] = "default"
            self._send(200, {"ok": True, "workspace": "default"})
            return

        if path == "/api/agent":
            name = body.get("name", "coding")
            if name in list_agents():
                changed = STATE["agent"] != name
                STATE["agent"] = name
                # 切换场景自动开新对话 / auto new chat on agent switch
                if changed:
                    STATE["messages"] = []
                    STATE["session_id"] = None
                self._send(200, {"ok": True, "agent": name, "new_chat": changed})
            else:
                self._send(400, {"error": "unknown agent"})
            return

        if path == "/api/undo":
            # 移除最后一轮（user + assistant）/ remove last turn
            msgs = STATE["messages"]
            while msgs and msgs[-1].get("role") == "assistant":
                msgs.pop()
            if msgs and msgs[-1].get("role") == "user":
                msgs.pop()
            self._send(200, {"ok": True})
            return

        if path == "/api/config":
            cfg = load_config()
            for k, v in body.get("config", {}).items():
                if k == "api_key" and v == "****":
                    continue
                cfg[k] = v
            save_config(cfg)
            self._send(200, {"ok": True})
            return

        if path == "/api/workspace":
            name = body.get("name", "default")
            if body.get("create"):
                WS.create_project(name)
            STATE["workspace"] = name
            self._send(200, {"ok": True, "workspace": name})
            return

        if path == "/api/workspace/create":
            name = body.get("name", "")
            if not name:
                self._send(400, {"error": "empty name"})
                return
            safe = WS.create_project(name)
            self._send(200, {"ok": True, "name": safe})
            return

        if path == "/api/module/call":
            # Agent 直接调用模块 / agent calls a module directly
            try:
                import module_bridge as MB
                self._send(200, MB.call_module(body.get("name", ""), body.get("args", {})))
            except Exception as e:
                self._send(200, {"ok": False, "error": str(e)})
            return

        if path == "/api/folder/pick":
            # 弹出原生文件夹选择器（档案总管）/ native folder picker
            picked = {"path": None}
            def _pick():
                try:
                    import tkinter as tk
                    from tkinter import filedialog
                    root = tk.Tk()
                    root.withdraw()
                    root.attributes("-topmost", True)
                    d = filedialog.askdirectory(title="選擇文件夾 / Select folder")
                    root.destroy()
                    picked["path"] = d or None
                except Exception:
                    picked["path"] = None
            th = threading.Thread(target=_pick, daemon=True)
            th.start()
            th.join(timeout=120)
            self._send(200, {"ok": bool(picked["path"]), "path": picked["path"]})
            return

        if path == "/api/folder/add":
            pathv = body.get("path", "")
            ok = WS.add_folder(pathv, body.get("project", "default"))
            self._send(200, {"ok": ok, "folder": {"path": pathv, "git": WS._git_info(pathv)} if ok else None})
            return

        if path == "/api/folder/remove":
            self._send(200, {"ok": WS.remove_folder(body.get("path", ""))})
            return

        if path == "/api/git/branch":
            ok = WS.checkout_branch(body.get("path", ""), body.get("branch", ""))
            self._send(200, {"ok": ok, "info": WS._git_info(body.get("path", ""))})
            return

        if path == "/api/project/update":
            name = body.get("name", "")
            updates = {k: v for k, v in body.items() if k != "name"}
            self._send(200, {"ok": WS.update_project_meta(name, updates)})
            return

        if path == "/api/project/delete":
            self._send(200, {"ok": WS.delete_project(body.get("name", ""))})
            return

        if path == "/api/memory":
            op = body.get("op", "list")
            if op == "add":
                ok = WS.add_memory(body.get("fact", ""), body.get("project", "default"), body.get("source", "unassigned"))
                self._send(200, {"ok": ok})
            else:
                self._send(200, {"facts": WS.list_memory(body.get("project", "default"))})
            return

        if path == "/api/confirm":
            self._send(200, {"ok": True})
            return

        if path == "/api/compact":
            compressed = do_compress()
            self._send(200, {"ok": True, "compressed": compressed})
            return

        # 主动提问：前端长轮询取题 / Proactive ask: frontend long-polls
        if path == "/api/ask":
            question = poll_question()
            self._send(200, {"question": question})
            return

        if path == "/api/ask/answer":
            qid = body.get("id")
            ok = answer_question(qid, body.get("answer")) if qid else False
            self._send(200, {"ok": ok})
            return

        if path == "/api/ask/raise":
            # Agent/工具主动发问 / Agent or tool proactively raises a question
            q = raise_question(body.get("question", ""), body.get("options") or [])
            self._send(200, {"id": q["id"], "question": q["question"],
                             "options": q["options"], "status": q["status"]})
            return

        if path == "/api/notify":
            # 桌面通知 / Desktop notification
            notify(body.get("title", "Axima"), body.get("message", ""))
            self._send(200, {"ok": True})
            return

        if path == "/api/parallel":
            # 多问题并发 / Parallel tasks
            questions = body.get("questions", [])
            if not isinstance(questions, list) or not questions:
                self._send(400, {"error": "questions must be a non-empty list"})
                return
            cfg = load_config()
            with STATE_LOCK:
                agent_name = STATE["agent"]
            tasks = start_parallel_tasks(questions, cfg, agent_name)
            self._send(200, tasks)
            return

        if path == "/api/team/task":
            # 多 Agent 共享任务板：新增任务 / add a task to the shared board
            tid = body.get("id", "")
            title = body.get("title", "")
            if not tid or not title:
                self._send(400, {"error": "id and title required"})
                return
            ok = ENGINE["team"].add(tid, title, body.get("owner"), body.get("blocked_by"))
            self._send(200, {"ok": ok, "snapshot": ENGINE["team"].snapshot()})
            return

        if path == "/api/plugin":
            # 插件市场操作 / plugin market actions
            action = body.get("action", "")
            name = body.get("name", "")
            market = ENGINE["plugins"]
            if action == "install":
                ok, msg = market.install(name, body.get("source"))
                self._send(200, {"ok": ok, "msg": msg, "plugins": market.list()})
            elif action == "enable":
                self._send(200, {"ok": market.set_enabled(name, True), "plugins": market.list()})
            elif action == "disable":
                self._send(200, {"ok": market.set_enabled(name, False), "plugins": market.list()})
            elif action == "uninstall":
                self._send(200, {"ok": market.uninstall(name), "plugins": market.list()})
            else:
                self._send(400, {"error": "unknown action"})
            return

        self._send(404, {"error": "not found"})


def main():
    port = int(os.environ.get("AXIMA_WEBUI_PORT", 8765))
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("Axima WebUI 启动 / started: http://127.0.0.1:%d" % port)
    try:
        webbrowser.open("http://127.0.0.1:%d" % port)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n关闭 / stopped")
        server.shutdown()


if __name__ == "__main__":
    main()
