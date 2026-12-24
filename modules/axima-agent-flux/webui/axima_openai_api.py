# -*- coding: utf-8 -*-
"""Axima OpenAI 兼容 API — 让 Open WebUI 调用 Axima Agent

Open WebUI 通过 OpenAI 兼容 API 连接外部模型。本服务实现该协议，
把请求路由到 Axima 的三个独立 Agent（daily/coding/office）。

模型名格式 / Model name format:
  axima-daily    → 日常助手
  axima-coding   → 代码助手
  axima-office   → 办公助手

启动 / Run:
  py webui/axima_openai_api.py        # 默认 port 8001
  OPENAI_API_KEY=sk-axima py webui/axima_openai_api.py
"""
import json
import os
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "agent"))
sys.path.insert(0, os.path.join(ROOT, "agents"))

from config import load_config  # noqa: E402
from model_provider import chat as provider_chat  # noqa: E402
from loader import list_agents, load_agent  # noqa: E402
from offline_agent import parse_tool_call, run_tool  # noqa: E402
from token_counter import estimate_tokens  # noqa: E402

API_KEY = os.environ.get("AXIMA_API_KEY", "sk-axima-local")
PORT = int(os.environ.get("AXIMA_API_PORT", 8001))

# 每个 session 的消息历史 / per-session message history
SESSIONS = {}


def agent_for_model(model):
    """从模型名解析 Agent / Resolve agent from model name"""
    if model and model.startswith("axima-"):
        name = model[6:]
        if name in list_agents():
            return name
    return "coding"


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _auth_ok(self):
        auth = self.headers.get("Authorization", "")
        return auth in ("Bearer " + API_KEY, "Bearer " + API_KEY)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        if self.path.rstrip("/") == "/v1/models":
            models = [
                {
                    "id": "axima-" + name,
                    "object": "model",
                    "created": int(time.time()),
                    "owned_by": "axima",
                }
                for name in list_agents()
            ]
            self._send(200, {"object": "list", "data": models})
            return
        self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self.path.startswith("/v1/chat/completions"):
            self._send(404, {"error": "not found"})
            return
        if not self._auth_ok():
            self._send(401, {"error": {"message": "invalid api key", "type": "invalid_request_error"}})
            return

        n = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
        model = body.get("model", "axima-coding")
        agent_name = agent_for_model(model)
        agent = load_agent(agent_name)
        session_id = body.get("user") or "default"
        history = SESSIONS.setdefault(session_id, [])

        # 构造消息 / build messages
        msgs = [{"role": "system", "content": agent["system_prompt"]}]
        for m in body.get("messages", []):
            role = m.get("role", "user")
            content = m.get("content", "")
            if isinstance(content, list):
                content = " ".join(
                    p.get("text", "") for p in content if isinstance(p, dict)
                )
            msgs.append({"role": role, "content": content})

        cfg = load_config()
        # 强制使用本地模型（避免和 Open WebUI 自己的模型冲突）
        # force local model to avoid conflict with Open WebUI's own model
        reply = provider_chat(
            cfg, msgs,
            num_predict=agent.get("max_tokens", 1024),
            temperature=agent.get("temperature", 0.3),
        )

        # 简单工具循环 / simple tool loop
        tool = parse_tool_call(reply)
        if tool:
            result = run_tool(tool["tool"], tool.get("args", {}), agent["tools"])
            msgs.append({"role": "assistant", "content": reply})
            msgs.append({"role": "user", "content": "[工具结果] " + result})
            reply = provider_chat(cfg, msgs, num_predict=agent.get("max_tokens", 1024))

        history.extend(msgs[1:])
        history.append({"role": "assistant", "content": reply})

        completion_id = "chatcmpl-" + uuid.uuid4().hex[:12]
        response = {
            "id": completion_id,
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": reply},
                "finish_reason": "stop",
            }],
            "usage": {
                "prompt_tokens": sum(estimate_tokens(str(m.get("content", ""))) for m in msgs),
                "completion_tokens": estimate_tokens(reply),
                "total_tokens": 0,
            },
        }
        response["usage"]["total_tokens"] = (
            response["usage"]["prompt_tokens"] + response["usage"]["completion_tokens"]
        )
        self._send(200, response)


def main():
    print("Axima OpenAI API 启动 / started: http://127.0.0.1:%d/v1" % PORT)
    print("API Key:", API_KEY)
    print("模型 / models:", ", ".join("axima-" + n for n in list_agents()))
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
