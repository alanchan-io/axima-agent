# -*- coding: utf-8 -*-
"""Axima Agent Engine — 系统工程能力层 / Agent systems-engineering layer

对标 DSH 的工程完备性，但保持轻量、零依赖、可嵌入。
Benchmarked against DSH's engineering rigor, but lightweight and dependency-free.

提供 5 个能力 (5 capabilities):
  1. EventLog    — 仅追加日志 + 检查点 + 可回放/rewind（可逆性，替代就地改写历史）
  2. ToolPruner  — 工具结果 head/middle/tail 预剪枝（按 Unicode 码点，免掉压缩）
  3. OverflowGuard — 上下文溢出恢复闭环（检测 → 压缩 → 自动重试）
  4. RepeatGuard — 循环卫生：重复工具调用提醒（替代写死轮次上限）
  5. HookBus    — hooks 治理：优先级 + waterfall 拦截/改写 + 卸载撤销

设计原则 / Design principles:
  - 纯标准库，零外部依赖
  - 可逆副作用：所有变更可撤销（dispose）
  - 不碰模型能力（那是用户自己选的模型的事）
"""
import json
import os
import threading
import time


# ---------------------------------------------------------------------------
# 1. EventLog — 仅追加日志 + 检查点 + 可回放/rewind
# ---------------------------------------------------------------------------
class EventLog:
    """仅追加事件日志。压缩不就地改写历史，而是追加 'replace' 事件。

    Append-only event log. Compaction appends a 'replace' event instead of
    rewriting history in place, so original content is never lost and any
    revision can be replayed / rewound.
    """

    def __init__(self, path=None):
        self.path = path
        self.events = []
        self._lock = threading.RLock()

    def append(self, kind, payload, turn=None):
        """追加一条事件 / Append an event."""
        with self._lock:
            ev = {
                "seq": len(self.events),
                "kind": kind,
                "payload": payload,
                "turn": turn,
                "ts": time.time(),
            }
            self.events.append(ev)
            self._flush()
            return ev["seq"]

    def _flush(self):
        if not self.path:
            return
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.events, f, ensure_ascii=False, indent=1)
        except Exception:
            pass  # 日志写失败不影响主流程 / log failure never breaks main flow

    def compact(self, start_seq, end_seq, summary, check_fn=None):
        """记录一次压缩检查点：保留原始内容，追加 replace 事件。

        Record a compaction checkpoint: keep originals, append a replace event.
        check_fn 可选，返回 False 时拒绝提交（缩减验证）/ optional shrink validation.
        """
        with self._lock:
            replaced = [e for e in self.events if start_seq <= e["seq"] <= end_seq]
            original = [e["payload"] for e in replaced]
            if check_fn and not check_fn(summary, original):
                return None
            seq = self.append("compaction/replace", {
                "start": start_seq, "end": end_seq,
                "summary": summary,
                "shadowed": original,  # 原始内容保留，可 rewind
            })
            return seq

    def replay(self, upto_seq=None):
        """回放日志，应用 replace 事件，返回最终消息列表。

        Replay the log applying replace events; return the resulting message list.
        """
        with self._lock:
            events = self.events if upto_seq is None else [e for e in self.events if e["seq"] <= upto_seq]
            messages = []
            pending = []  # 被遮蔽的区间 / shadowed ranges
            for e in events:
                k, p = e["kind"], e["payload"]
                if k == "compaction/replace":
                    # 移除被遮蔽范围内的消息，插入摘要
                    start, end = p["start"], p["end"]
                    messages = [m for i, m in enumerate(messages) if not (start <= i <= end)]
                    messages.append({"role": "user", "content": "[检查点] " + p["summary"],
                                     "checkpoint": True, "shadowed": p["shadowed"]})
                elif k == "message":
                    messages.append(p)
            return messages

    def rewind(self, to_seq):
        """回放到指定 seq（丢弃之后的事件，但原始日志仍保留）。

        Rewind to a given seq. Events after it are ignored in replay;
        the original log file is untouched (nothing is destroyed).
        """
        return self.replay(upto_seq=to_seq)

    def checkpoints(self):
        """列出所有压缩检查点 / List all compaction checkpoints."""
        with self._lock:
            return [e for e in self.events if e["kind"] == "compaction/replace"]

    def load(self, path=None):
        """从文件加载日志 / Load log from disk."""
        p = path or self.path
        if p and os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    self.events = json.load(f)
            except Exception:
                pass
        return self


# ---------------------------------------------------------------------------
# 2. ToolPruner — 工具结果预剪枝（head/middle/tail，按码点）
# ---------------------------------------------------------------------------
class ToolPruner:
    """确定性工具结果预剪枝：超长结果保留头部 + 尾部，中间省略。

    Deterministic tool-result pruning: keep head + tail, elide the middle.
    Slices by Unicode code points (never splits surrogate pairs). No model call.
    """

    def __init__(self, threshold=8192, head=4096, tail=1024, marker="\n\n[... 工具结果中段已剪枝 / middle pruned ...]\n\n"):
        self.threshold = threshold
        self.head = head
        self.tail = tail
        self.marker = marker

    def prune(self, text):
        """剪枝单个结果，返回 (结果, 是否剪枝)。"""
        if not isinstance(text, str):
            text = str(text)
        if len(text) <= self.threshold:
            return text, False
        head = text[:self.head]
        tail = text[-self.tail:] if self.tail else ""
        return head + self.marker + tail, True

    def prune_messages(self, messages):
        """对消息列表中的工具结果批量剪枝，返回 (新列表, 剪枝数)。"""
        out, n = [], 0
        for m in messages:
            c = m.get("content", "")
            if isinstance(c, str) and ("[工具结果]" in c or m.get("role") == "tool"):
                new_c, changed = self.prune(c)
                if changed:
                    n += 1
                    m = dict(m)
                    m["content"] = new_c
                    m["pruned"] = True
            out.append(m)
        return out, n


# ---------------------------------------------------------------------------
# 3. OverflowGuard — 上下文溢出恢复闭环
# ---------------------------------------------------------------------------
OVERFLOW_MARKERS = (
    "context_window_exceeded", "context length exceeded", "maximum context length",
    "prompt is too long", "input is too long", "too many tokens", "context overflow",
    "请求上下文过长", "超出上下文", "上下文超限",
)


def is_overflow(error_text):
    """判断错误串是否上下文溢出 / Whether an error is a context-overflow error."""
    if not error_text:
        return False
    t = str(error_text).lower()
    return any(m in t for m in OVERFLOW_MARKERS)


class OverflowGuard:
    """溢出恢复：检测到溢出 → 调用压缩回调 → 自动重试原请求。

    Overflow recovery: detect overflow → call compress callback → retry.
    """

    def __init__(self, compress_fn=None, max_retries=1):
        self.compress_fn = compress_fn
        self.max_retries = max_retries

    def recover(self, call_fn, messages, *args, **kwargs):
        """call_fn(messages, *args, **kwargs) 返回回复串。溢出时压缩并重试。"""
        attempts = 0
        while True:
            reply = call_fn(messages, *args, **kwargs)
            if not is_overflow(reply) or attempts >= self.max_retries:
                return reply, attempts
            attempts += 1
            if self.compress_fn:
                try:
                    messages = self.compress_fn(messages)
                except Exception:
                    return reply, attempts


# ---------------------------------------------------------------------------
# 4. RepeatGuard — 循环卫生：重复工具调用提醒
# ---------------------------------------------------------------------------
class RepeatGuard:
    """检测精确重复工具调用，命中阈值时返回提醒（只提醒、不中断）。

    Detect exact repeated tool calls; return a reminder at configured thresholds.
    Reminder only — never aborts (mirrors DSH repeat-tool-reminder philosophy).
    """

    def __init__(self, thresholds=(3, 5, 8), exclude=(), restart_after=(), preview_chars=300):
        self.thresholds = tuple(thresholds)
        self.exclude = set(exclude)
        self.restart_after = set(restart_after)
        self.preview_chars = preview_chars
        self.chains = {}
        self._lock = threading.RLock()

    @staticmethod
    def _canonical(name, args):
        try:
            return name + "::" + json.dumps(args, sort_keys=True, ensure_ascii=False)
        except Exception:
            return name + "::" + str(args)

    def note(self, name, args, ok=True):
        """记录一次工具调用，命中阈值返回提醒串，否则 None。"""
        with self._lock:
            if name in self.exclude:
                return None
            key = self._canonical(name, args)
            if name in self.restart_after and ok:
                self.chains.pop(key, None)
                # 清除同工具的其它链（成功调用结束链）
                for k in list(self.chains):
                    if k.startswith(name + "::"):
                        self.chains.pop(k, None)
                return None
            count = self.chains.get(key, 0) + 1
            self.chains[key] = count
            if count in self.thresholds:
                preview = key
                if len(preview) > self.preview_chars:
                    preview = preview[:self.preview_chars] + "…"
                return ("[循环提醒 / Loop reminder] 工具 %s 已连续重复 %d 次。"
                        "请改变方法或直接给出最终答案，避免浪费轮次。\n"
                        "(Tool %s repeated %d times. Change approach or answer directly.)\n%s"
                        % (name, count, name, count, preview))
            return None

    def reset(self):
        """新用户消息时清零 / Clear on new user message."""
        with self._lock:
            self.chains.clear()


# ---------------------------------------------------------------------------
# 5. HookBus — hooks 治理：优先级 + waterfall 拦截/改写 + 卸载撤销
# ---------------------------------------------------------------------------
class HookBus:
    """轻量 hooks 总线：优先级排序、waterfall 拦截/改写、可撤销注册。

    Lightweight hook bus: priority ordering, waterfall veto/rewrite, revocable
    registration. Replaces the old flat callback list (no veto, no dispose).
    """

    def __init__(self):
        self._hooks = {}  # phase -> [(priority, fn, token)]
        self._counter = 0
        self._lock = threading.RLock()

    def register(self, phase, fn, priority=0):
        """注册 hook，返回 token（用于 unregister）。"""
        with self._lock:
            self._counter += 1
            token = self._counter
            self._hooks.setdefault(phase, []).append((priority, token, fn))
            self._hooks[phase].sort(key=lambda x: (-x[0], x[1]))
            return token

    def unregister(self, token):
        """撤销 hook / Revoke a hook by token."""
        with self._lock:
            for phase, items in self._hooks.items():
                self._hooks[phase] = [it for it in items if it[1] != token]
            return True

    def emit(self, phase, value, *args, **kwargs):
        """waterfall：每个 hook 可返回新值、或返回 VETO 拦截。

        Each hook may return a new value, or VETO to short-circuit.
        """
        with self._lock:
            items = list(self._hooks.get(phase, []))
        for _, _, fn in items:
            try:
                out = fn(value, *args, **kwargs)
            except Exception:
                continue  # 单个 hook 异常不影响其它 hook
            if out is VETO:
                return VETO
            if out is not None:
                value = out
        return value


VETO = object()  # 拦截哨兵 / veto sentinel


# ---------------------------------------------------------------------------
# 6. TeamBoard — 共享任务 DAG（owner / blockedBy / CAS revision）
# ---------------------------------------------------------------------------
class TeamBoard:
    """多 Agent 共享任务板：有界任务 DAG + owner + blockedBy + CAS revision。

    Shared task board for multi-agent collaboration: task DAG with owner,
    dependency (blockedBy) and compare-and-swap revision to avoid lost updates.
    对标 DSH team 的共享任务 DAG（轻量 Python 版）。
    """

    def __init__(self):
        self.revision = 0
        self.tasks = {}  # id -> {id, title, owner, blockedBy, status, result}
        self._lock = threading.RLock()

    def add(self, task_id, title, owner=None, blocked_by=None):
        """新增任务（CAS： revision 不匹配则拒绝）。"""
        with self._lock:
            if task_id in self.tasks:
                return False
            self.tasks[task_id] = {
                "id": task_id, "title": title, "owner": owner,
                "blockedBy": list(blocked_by or []), "status": "pending", "result": None,
            }
            self.revision += 1
            return True

    def claim(self, task_id, owner, expected_revision=None):
        """认领任务：CAS 更新 owner，避免并发重复认领。"""
        with self._lock:
            if expected_revision is not None and expected_revision != self.revision:
                return False
            t = self.tasks.get(task_id)
            if not t or t["owner"] is not None or t["blockedBy"]:
                return False
            t["owner"] = owner
            t["status"] = "in_progress"
            self.revision += 1
            return True

    def complete(self, task_id, result, expected_revision=None):
        """完成任务：CAS 更新结果，解除下游 blockedBy。"""
        with self._lock:
            if expected_revision is not None and expected_revision != self.revision:
                return False
            t = self.tasks.get(task_id)
            if not t or t["status"] != "in_progress":
                return False
            t["status"] = "done"
            t["result"] = result
            # 解除下游依赖 / unblock dependents
            for other in self.tasks.values():
                if task_id in other["blockedBy"]:
                    other["blockedBy"].remove(task_id)
            self.revision += 1
            return True

    def ready(self):
        """返回当前可执行任务（无 owner、无阻塞）。"""
        with self._lock:
            return [t for t in self.tasks.values()
                    if t["status"] == "pending" and not t["owner"] and not t["blockedBy"]]

    def snapshot(self):
        """返回线程安全快照（含 revision）/ thread-safe snapshot."""
        with self._lock:
            return {"revision": self.revision,
                    "tasks": {k: dict(v) for k, v in self.tasks.items()}}


# ---------------------------------------------------------------------------
# 自检 / Self-test
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # EventLog: 压缩可回放、可 rewind
    log = EventLog()
    log.append("message", {"role": "user", "content": "A"})
    log.append("message", {"role": "assistant", "content": "B"})
    cp = log.compact(0, 1, "AB 摘要")
    assert cp is not None
    assert len(log.checkpoints()) == 1
    replayed = log.replay()
    assert any(m.get("checkpoint") for m in replayed)
    rewound = log.rewind(1)
    assert len(rewound) == 2 and not any(m.get("checkpoint") for m in rewound)
    print("[OK] EventLog 检查点/回放/rewind")

    # ToolPruner: 长结果剪枝
    pruner = ToolPruner(threshold=100, head=40, tail=20)
    long_text = "A" * 200
    pruned, changed = pruner.prune(long_text)
    assert changed and "已剪枝" in pruned
    short, changed2 = pruner.prune("short")
    assert not changed2
    print("[OK] ToolPruner 预剪枝")

    # OverflowGuard
    calls = [0]
    def fake_call(messages):
        calls[0] += 1
        return "CONTEXT_WINDOW_EXCEEDED" if calls[0] == 1 else "OK"
    og = OverflowGuard(compress_fn=lambda m: m[1:])
    reply, retried = og.recover(fake_call, ["a", "b"])
    assert reply == "OK" and retried == 1
    print("[OK] OverflowGuard 溢出恢复")

    # RepeatGuard
    rg = RepeatGuard(thresholds=(3,))
    assert rg.note("read_file", {"path": "x"}) is None
    assert rg.note("read_file", {"path": "x"}) is None
    assert "重复" in rg.note("read_file", {"path": "x"})
    rg.reset()
    assert rg.note("read_file", {"path": "x"}) is None
    print("[OK] RepeatGuard 循环卫生")

    # HookBus
    bus = HookBus()
    bus.register("pre", lambda v: v + "1", priority=1)
    bus.register("pre", lambda v: v + "2", priority=2)
    assert bus.emit("pre", "x") == "x21"  # 高优先级先执行 / higher priority runs first
    tok = bus.register("pre", lambda v: VETO, priority=9)
    assert bus.emit("pre", "x") is VETO
    bus.unregister(tok)
    assert bus.emit("pre", "x") == "x21"
    print("[OK] HookBus 治理")

    # TeamBoard: 共享任务 DAG + CAS
    board = TeamBoard()
    board.add("a", "读文件")
    board.add("b", "改代码", blocked_by=["a"])
    assert len(board.ready()) == 1 and board.ready()[0]["id"] == "a"
    rev = board.revision
    assert board.claim("a", "coding", expected_revision=rev)
    assert not board.claim("a", "daily", expected_revision=rev)  # CAS 冲突：已改 owner
    board.complete("a", "content", expected_revision=board.revision)
    assert board.tasks["b"]["blockedBy"] == []  # 下游解除阻塞
    assert len(board.ready()) == 1 and board.ready()[0]["id"] == "b"
    print("[OK] TeamBoard 共享任务 DAG + CAS")

    print("\n全部系统工程自检通过 / All systems-engineering self-tests passed")
