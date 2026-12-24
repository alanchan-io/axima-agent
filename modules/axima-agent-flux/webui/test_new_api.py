# -*- coding: utf-8 -*-
"""新 API 轻量测试 / Lightweight tests for the new WebUI APIs.

直接运行 / Run directly:  py webui/test_new_api.py
不依赖 pytest；provider_chat 被 mock 替换，不会发起真实模型调用。
No pytest required; provider_chat is mocked so no real model calls are made.

覆盖 / Covers:
  1. 主动提问 / proactive ask  — raise / poll / answer（含长轮询超时）
  2. 多问题并发 / parallel tasks — 任务创建、完成、并发上限
  3. HTTP 路由 / HTTP endpoints — /api/ask*, /api/parallel*, /api/notify
"""
import importlib.util
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE_PATH = os.path.join(HERE, "axima-webui.py")

# 用 importlib 加载带连字符的文件名 / Load the hyphenated filename via importlib.
_spec = importlib.util.spec_from_file_location("axima_webui", MODULE_PATH)
mod = importlib.util.module_from_spec(_spec)
sys.modules["axima_webui"] = mod
_spec.loader.exec_module(mod)

# 让长轮询测试跑得快 / Shrink long-poll timing so tests stay fast.
mod.ASK_POLL_TIMEOUT = 0.4
mod.ASK_POLL_INTERVAL = 0.05

# 关闭桌面弹窗，测试环境不骚扰用户 / Disable desktop popups during tests.
mod.notify = lambda *a, **k: None

# ---- mock provider_chat，记录并发峰值 ----
_lock = threading.Lock()
_active = 0
_peak = 0


def fake_provider_chat(cfg, messages, **kwargs):
    """模拟模型调用：返回 REPLY:<user 消息>，并记录并发峰值。"""
    global _active, _peak
    user = ""
    for m in messages:
        if m.get("role") == "user":
            user = m.get("content", "")
    with _lock:
        _active += 1
        _peak = max(_peak, _active)
    try:
        time.sleep(0.08)  # 模拟模型延迟 / simulate model latency
        return "REPLY:" + str(user)
    finally:
        with _lock:
            _active -= 1


mod.provider_chat = fake_provider_chat


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  PASS:", msg)


def test_ask():
    print("[1] 主动提问 / proactive ask")
    with mod.STATE_LOCK:
        mod.STATE["pending_questions"] = []

    q = mod.raise_question("是否继续？", ["是", "否"])
    check(q["status"] == "pending", "raise_question -> status=pending")
    check(q["options"] == ["是", "否"], "options preserved")

    got = mod.poll_question(timeout=0.5)
    check(got is not None and got["id"] == q["id"], "poll_question returns the question")
    check(got["status"] == "asked", "poll marks status=asked")
    check(mod.poll_question(timeout=0.2) is None, "no duplicate delivery while awaiting answer")

    check(mod.answer_question(q["id"], "是") is True, "answer_question returns True")
    with mod.STATE_LOCK:
        item = mod.STATE["pending_questions"][0]
    check(item["status"] == "answered" and item["answer"] == "是", "status/answer updated")
    check(mod.answer_question("no-such-id", "x") is False, "unknown id -> False")

    # 长轮询超时 / long-poll timeout
    with mod.STATE_LOCK:
        mod.STATE["pending_questions"] = []
    check(mod.poll_question(timeout=0.2) is None, "long-poll returns None on timeout")


def test_parallel():
    print("[2] 多问题并发 / parallel tasks")
    with mod.STATE_LOCK:
        mod.STATE["tasks"] = {}
    cfg = mod.load_config()
    questions = ["q%d" % i for i in range(7)]

    tasks = mod.start_parallel_tasks(questions, cfg, "coding")
    check(len(tasks) == 7, "created 7 tasks")
    check(all(t["status"] == "running" for t in tasks), "tasks start with status=running")

    deadline = time.time() + 10
    while time.time() < deadline:
        st = mod.get_task_statuses()
        if all(t["status"] in ("done", "error") for t in st.values()):
            break
        time.sleep(0.05)
    st = mod.get_task_statuses()
    check(len(st) == 7, "status table contains all 7 tasks")
    check(all(t["status"] == "done" for t in st.values()), "all tasks finished as done")
    check(all(t["reply"] == "REPLY:" + t["question"] for t in st.values()), "each reply matches its question")
    check(_peak >= 2, "tasks actually ran in parallel (peak=%d)" % _peak)
    check(_peak <= mod.MAX_PARALLEL,
          "concurrency capped at %d (peak=%d)" % (mod.MAX_PARALLEL, _peak))


def _post(port, path, payload):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:%d%s" % (port, path),
        data=data, headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _get(port, path):
    with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def test_http():
    print("[3] HTTP 路由 / HTTP endpoints")
    from http.server import ThreadingHTTPServer
    server = ThreadingHTTPServer(("127.0.0.1", 0), mod.Handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with mod.STATE_LOCK:
            mod.STATE["pending_questions"] = []
            mod.STATE["tasks"] = {}

        raised = _post(port, "/api/ask/raise", {"question": "HTTP 问题?", "options": ["A"]})
        check(raised["status"] == "pending", "POST /api/ask/raise")

        asked = _post(port, "/api/ask", {})
        check(asked["question"]["id"] == raised["id"], "POST /api/ask returns the question")

        ans = _post(port, "/api/ask/answer", {"id": raised["id"], "answer": "A"})
        check(ans["ok"] is True, "POST /api/ask/answer")

        empty = _post(port, "/api/ask", {})
        check(empty["question"] is None, "POST /api/ask -> null when no question")

        created = _post(port, "/api/parallel", {"questions": ["h1", "h2"]})
        check(len(created) == 2, "POST /api/parallel creates tasks")

        deadline = time.time() + 5
        while time.time() < deadline:
            status = _get(port, "/api/parallel/status")
            if all(s["status"] == "done" for s in status):
                break
            time.sleep(0.05)
        check(len(status) == 2 and all(s["status"] == "done" for s in status),
              "GET /api/parallel/status shows completed tasks")

        n = _post(port, "/api/notify", {"title": "t", "message": "m"})
        check(n.get("ok") is True, "POST /api/notify")

        try:
            _post(port, "/api/parallel", {"questions": []})
            bad = False
        except urllib.error.HTTPError as e:
            bad = (e.code == 400)
        check(bad, "POST /api/parallel with empty list -> 400")
    finally:
        server.shutdown()


def main():
    test_ask()
    test_parallel()
    test_http()
    print("\nALL TESTS PASSED / 全部测试通过")


if __name__ == "__main__":
    main()
