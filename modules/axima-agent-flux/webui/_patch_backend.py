# -*- coding: utf-8 -*-
"""一次性补丁：把 axima-webui.py 的会话/工作空间端点接到 workspace_store"""
import io, re
import os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'axima-webui.py')
s = io.open(p, encoding='utf-8').read()

# 1) import workspace_store
if 'import workspace_store' not in s:
    s = s.replace(
        'from py_compress import compress as py_compress  # noqa: E402',
        'from py_compress import compress as py_compress  # noqa: E402\n'
        'import workspace_store as WS  # noqa: E402')

# 2) /api/sessions 整段替换
start = s.index('        if path == "/api/sessions":')
end = s.index('        if path == "/api/session":', start)
new_sessions = '''        if path == "/api/sessions":
            agent_filter = qs.get("agent", [None])[0]
            ws_filter = qs.get("workspace", [None])[0]
            sessions = WS.list_sessions(workspace=ws_filter, agent=agent_filter)
            out = [{"id": x["path"], "name": x["name"], "time": x["time"],
                    "count": x["count"], "agent": x["agent"], "workspace": x["workspace"]}
                   for x in sessions]
            self._send(200, out)
            return

'''
s = s[:start] + new_sessions + s[end:]

# 3) /api/session 用 WS.load_session
start = s.index('        if path == "/api/session":')
end = s.index('        if path == "/api/models":', start)
new_session = '''        if path == "/api/session":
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

'''
s = s[:start] + new_session + s[end:]

# 4) /api/workspaces 用 WS + 支持创建（GET 列出，POST 创建）
start = s.index('        if path == "/api/workspaces":')
end = s.index('        if path == "/api/plugins":', start)
new_ws = '''        if path == "/api/workspaces":
            self._send(200, {"workspaces": WS.list_workspaces()})
            return

'''
s = s[:start] + new_ws + s[end:]

# 5) POST /api/workspace 用 WS.create_workspace
start = s.index('        if path == "/api/workspace":')
# 找到该 if 块结束（下一个 if path ==）
end = s.index('        if path == "/api/confirm":', start)
new_ws_post = '''        if path == "/api/workspace":
            name = body.get("name", "default")
            if body.get("create"):
                WS.create_workspace(name)
            STATE["workspace"] = name
            self._send(200, {"ok": True, "workspace": name})
            return

        if path == "/api/workspace/create":
            name = body.get("name", "")
            if not name:
                self._send(400, {"error": "empty name"})
                return
            safe = WS.create_workspace(name)
            self._send(200, {"ok": True, "name": safe})
            return

        if path == "/api/memory":
            op = body.get("op", "list")
            if op == "add":
                ok = WS.add_memory(body.get("fact", ""), body.get("source", "unassigned"))
                self._send(200, {"ok": ok})
            else:
                self._send(200, {"facts": WS.list_memory()})
            return

'''
s = s[:start] + new_ws_post + s[end:]

# 6) chat 保存用 WS.save_session
old_save = '''                        # 存到 workspace/agent/日期/标题.json（像 Claude 文件夹结构）
                        meta = {"agent": STATE["agent"], "model": cfg.get("api_model"),
                                "session_id": sid, "interrupted": False,
                                "workspace": STATE.get("workspace", "default")}
                        import datetime as _dt2
                        day = _dt2.date.today().isoformat()
                        ws = STATE.get("workspace", "default") or "default"
                        safe = lambda x: _re.sub(r'[\\\\/:*?"<>|]', '_', str(x))[:60]
                        folder = os.path.join(os.path.expanduser("~"), ".axima", "sessions",
                                              safe(ws), safe(STATE["agent"]), day)
                        os.makedirs(folder, exist_ok=True)
                        with open(os.path.join(folder, safe(sid) + ".json"), "w", encoding="utf-8") as f:
                            json.dump({"name": sid, "messages": STATE["messages"],
                                       "meta": meta, "saved_at": time.time()}, f, ensure_ascii=False)
                        try:
                            SESSIONS.save(sid, STATE["messages"], meta)
                        except Exception:
                            pass'''
new_save = '''                        # 存到 workspace/agent/日期/标题.json（对标 DSH workspace）
                        meta = {"agent": STATE["agent"], "model": cfg.get("api_model"),
                                "session_id": sid, "interrupted": False,
                                "workspace": STATE.get("workspace", "default")}
                        ws = STATE.get("workspace", "default") or "default"
                        WS.create_workspace(ws)
                        WS.save_session(ws, STATE["agent"], sid, STATE["messages"], meta)
                        # 未分配对话（default workspace）写 AI 记忆
                        if ws == "default":
                            try:
                                last = STATE["messages"][-1].get("content", "")[:200]
                                if last:
                                    WS.add_memory(last, source="unassigned")
                            except Exception:
                                pass'''
if old_save in s:
    s = s.replace(old_save, new_save)
else:
    print('WARN: save block not matched exactly')

io.open(p, 'w', encoding='utf-8').write(s)
print('patched', p, len(s))
