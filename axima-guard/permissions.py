# -*- coding: utf-8 -*-
"""权限分级与沙盒 / Permission tiers and sandbox

让 Agent 敢动工具又不炸专案：对工具调用做三级权限分级，默认拦截高风险
指令，并提供路径沙箱与带超时的沙盒执行。安全逻辑扩充自
``Axima-Flux/agent/security.py``。

Three permission tiers gate tool calls. HIGH_RISK actions are blocked unless
explicitly confirmed. Path sandboxing and subprocess timeouts keep execution
contained. Security logic extends ``Axima-Flux/agent/security.py``.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Tuple

# 三级权限 / three permission tiers
READ_ONLY = "READ_ONLY"      # 读档、搜索 / read files, search
SAFE_WRITE = "SAFE_WRITE"    # 修改专案档案 / edit project files
HIGH_RISK = "HIGH_RISK"      # 删档、装套件、联网 / delete, install, network

_RANK = {READ_ONLY: 0, SAFE_WRITE: 1, HIGH_RISK: 2}

# 只读工具 / read-only tools
READ_ONLY_TOOLS = {
    "read_file", "read", "view", "cat", "get", "show", "head", "tail",
    "search", "grep", "find", "list", "ls", "glob", "stat", "diff",
    "status", "count", "wc", "pwd", "which", "where", "print", "echo",
}
# 安全写工具 / safe-write tools
WRITE_TOOLS = {
    "write", "write_file", "edit", "patch", "apply_patch", "create",
    "touch", "move", "mv", "rename", "mkdir", "copy", "cp", "save",
}
# 高风险工具 / high-risk tools
HIGH_RISK_TOOLS = {
    "rm", "del", "delete", "remove", "uninstall", "install", "pip",
    "npm", "yarn", "apt", "apt-get", "brew", "curl", "wget", "sudo",
    "shell", "exec", "execute", "bash", "sh", "powershell", "cmd",
    "format", "mkfs", "diskpart", "shutdown", "taskkill", "reg",
    "invoke-webrequest", "start-process", "network", "upload", "download",
}

# 危险命令特征（小写匹配）/ dangerous command patterns (lowercase match)
DANGEROUS = [
    "rm -rf", "rm /", "rm -r", "del /f", "format ", "mkfs", "diskpart",
    "shutdown", "taskkill /f", "start /b", "reg delete",
    ":(){", "drop database", "truncate table",
    "> /dev/sda", "curl |", "wget |", "iwr |", "iex ",
    "pip install", "npm install", "apt install", "apt-get install",
    "sudo ", "chmod 777", "wget ", "curl ",
]


class PermissionGuard:
    """权限守卫 / Permission guard.

    负责分级 (classify)、检查 (check)、模式切换 (set_mode) 与沙盒执行
    (execute)。默认模式为 SAFE_WRITE，高风险操作默认拦截。

    Handles classification, checking, mode switching and sandboxed execution.
    Default mode is SAFE_WRITE; HIGH_RISK actions are blocked by default.
    """

    def __init__(self, sandbox_root: Optional[str] = None, mode: str = SAFE_WRITE,
                 interactive_confirm: bool = False, confirm_manager=None) -> None:
        self.sandbox_root = os.path.abspath(sandbox_root or os.getcwd())
        self.mode = SAFE_WRITE
        # 交互式确认：高风险操作时自动弹出提示（类似真实 Agent）。
        self.interactive_confirm = interactive_confirm
        self.confirm_manager = confirm_manager
        if interactive_confirm and confirm_manager is None:
            from confirm import ConfirmManager
            self.confirm_manager = ConfirmManager()
        self.set_mode(mode)

    # ------------------------------------------------------------------ #
    # 模式 / mode
    # ------------------------------------------------------------------ #
    def set_mode(self, mode: str) -> str:
        """设置当前权限模式 / Set the current permission mode.

        切到 HIGH_RISK 即视为对高风险操作的一次显式授权（仍需 check 时
        传入 confirm=True）。
        Switching to HIGH_RISK counts as explicit mode-level authorization;
        individual checks still require ``confirm=True``.
        """
        if mode not in _RANK:
            raise ValueError("未知权限模式 / unknown permission mode: " + str(mode))
        self.mode = mode
        return self.mode

    # ------------------------------------------------------------------ #
    # 内部工具 / internal helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _strings(args: Any) -> List[str]:
        """递归提取 args 中的字符串 / Recursively collect strings from args."""
        out: List[str] = []
        if args is None:
            return out
        if isinstance(args, str):
            out.append(args)
        elif isinstance(args, dict):
            for k, v in args.items():
                out.append(str(k))
                out.extend(PermissionGuard._strings(v))
        elif isinstance(args, (list, tuple, set)):
            for item in args:
                out.extend(PermissionGuard._strings(item))
        else:
            out.append(str(args))
        return out

    @staticmethod
    def _matches_dangerous(combined: str) -> bool:
        """检查文本是否命中危险命令特征 / Check text against dangerous patterns."""
        normalized = re.sub(r"\s+", " ", combined.lower())
        return any(pattern in normalized for pattern in DANGEROUS)

    def _resolve_within_sandbox(self, path: str) -> Tuple[bool, str]:
        """把路径限制在沙箱内，返回 (ok, resolved)。
        Resolve a path within the sandbox; return (ok, resolved).
        """
        if not path or not path.strip():
            return True, ""
        expanded = os.path.expandvars(os.path.expanduser(path))
        candidate = os.path.abspath(os.path.join(self.sandbox_root, expanded))
        try:
            common = os.path.commonpath([self.sandbox_root, candidate])
        except ValueError:
            return False, "路径不在沙箱内 / path outside sandbox: " + path
        if common != self.sandbox_root:
            return False, "路径穿越被拦截 / path traversal blocked: " + path
        return True, candidate

    def _check_paths(self, args: Any) -> Tuple[bool, str]:
        """校验 args 中出现的路径是否越出沙箱 / Validate path-like args."""
        for text in self._strings(args):
            # 跳过含空格的完整命令串（由危险命令检查处理）
            # skip full command lines with spaces (handled by dangerous-pattern check)
            if not text or " " in text.strip():
                continue
            if "/" in text or "\\" in text or text.startswith("."):
                ok, reason = self._resolve_within_sandbox(text)
                if not ok:
                    return False, reason
        return True, ""

    # ------------------------------------------------------------------ #
    # 公开 API / public API
    # ------------------------------------------------------------------ #
    def classify(self, tool_name: str, args: Any = None) -> str:
        """判定工具调用的权限等级 / Classify a tool call into a permission tier.

        先按工具名归类，再用危险命令特征修正（只读工具的参数若含危险
        命令同样升级为 HIGH_RISK）。返回 READ_ONLY / SAFE_WRITE / HIGH_RISK。

        Classify by tool name, then escalate via dangerous patterns. Returns
        one of READ_ONLY / SAFE_WRITE / HIGH_RISK.
        """
        name = (tool_name or "").strip().lower()
        combined = " ".join([name] + self._strings(args))
        dangerous = self._matches_dangerous(combined)

        if name in HIGH_RISK_TOOLS or dangerous:
            return HIGH_RISK
        if name in READ_ONLY_TOOLS:
            return READ_ONLY
        if name in WRITE_TOOLS:
            return SAFE_WRITE
        # 未知工具：含危险特征则高风险，否则保守归为安全写 / unknown tools
        return SAFE_WRITE

    def check(self, tool_name: str, args: Any = None, mode: Optional[str] = None,
              confirm: bool = False) -> Tuple[bool, str]:
        """检查一次工具调用是否被允许 / Check whether a tool call is allowed.

        返回 ``(allowed, reason)``。规则：
        1. 所需权限高于当前模式 → 拒绝；
        2. HIGH_RISK 操作未显式 ``confirm=True`` → 拒绝；
        3. 路径越出沙箱 → 拒绝。

        Rules: (1) required > current mode → deny; (2) HIGH_RISK without
        explicit confirm → deny; (3) path outside sandbox → deny.
        """
        mode = mode or self.mode
        if mode not in _RANK:
            raise ValueError("未知权限模式 / unknown permission mode: " + str(mode))

        required = self.classify(tool_name, args)
        # 交互确认模式下，高风险操作通过弹窗确认放行（而非直接权限不足拒绝）。
        # In interactive mode, HIGH_RISK actions are gated by the prompt instead
        # of being rejected by the mode rank.
        interactive_gate = (self.interactive_confirm and self.confirm_manager
                            and required == HIGH_RISK and not confirm)
        if _RANK[required] > _RANK[mode] and not interactive_gate:
            return False, (
                "权限不足 / insufficient permission: %s 需要 %s，当前模式 %s"
                % (tool_name, required, mode)
            )
        if required == HIGH_RISK and not confirm:
            # 交互式确认：弹出提示，支持「永远允许」白名单。
            if self.interactive_confirm and self.confirm_manager:
                detail = json.dumps(args, ensure_ascii=False) if isinstance(args, dict) else str(args)
                allowed, decision = self.confirm_manager.confirm(tool_name, detail)
                if allowed:
                    return True, "用户确认 / user confirmed (%s)" % decision
                return False, "用户拒绝 / user denied"
            return False, "高风险操作需显式确认 / HIGH_RISK action requires explicit confirmation"

        ok, reason = self._check_paths(args)
        if not ok:
            return False, reason
        return True, "允许 / allowed (required=%s, mode=%s)" % (required, mode)

    def execute(self, command: str, timeout: int = 10, mode: Optional[str] = None,
                confirm: bool = False) -> Dict[str, Any]:
        """在沙盒中执行命令，带超时强制中断 / Execute a command in the sandbox with timeout.

        执行前先经 ``check`` 校验。返回 dict 含 ``ok``、``reason``、
        ``stdout``、``stderr``、``timeout``。超时会强制中断子进程。

        Validates via ``check`` first. Returns a dict with ``ok``, ``reason``,
        ``stdout``, ``stderr`` and ``timeout``. Exceeding ``timeout`` kills
        the subprocess.
        """
        # 用中性的 "command" 工具名，让风险依据命令内容本身（危险模式）判定，
        # 而非一刀切把所有命令执行都视为高风险。
        # Neutral tool name: risk is judged by command content (dangerous
        # patterns) rather than treating every command as high-risk.
        allowed, reason = self.check("command", {"command": command}, mode, confirm)
        if not allowed:
            return {"ok": False, "reason": reason, "stdout": "", "stderr": "", "timeout": False}

        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=self.sandbox_root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            return {
                "ok": proc.returncode == 0,
                "reason": "exit=%d" % proc.returncode,
                "stdout": proc.stdout,
                "stderr": proc.stderr,
                "timeout": False,
            }
        except subprocess.TimeoutExpired as e:
            return {
                "ok": False,
                "reason": "执行超时（%ss）强制中断 / execution timed out after %ss" % (timeout, timeout),
                "stdout": (e.stdout or "") if isinstance(e.stdout, str) else "",
                "stderr": (e.stderr or "") if isinstance(e.stderr, str) else "",
                "timeout": True,
            }


if __name__ == "__main__":
    g = PermissionGuard()
    print("read_file      ->", g.classify("read_file", {"path": "a.txt"}))
    print("write_file     ->", g.classify("write_file", {"path": "a.txt"}))
    print("rm -rf /       ->", g.classify("shell", {"command": "rm -rf /"}))
    print("check read     ->", g.check("read_file", {"path": "a.txt"}))
    print("check traversal->", g.check("read_file", {"path": "../../etc/passwd"}))
    print("check rm       ->", g.check("shell", {"command": "rm -rf /"}))
    print("execute sleep  ->", g.execute("python -c \"import time; time.sleep(2)\"",
                                        timeout=1, mode=HIGH_RISK, confirm=True))
