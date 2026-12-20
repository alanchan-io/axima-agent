# -*- coding: utf-8 -*-
"""交互式确认与永远允许 / Interactive confirmation and always-allow

删除文件或高风险操作时，Agent 自动弹出提示让用户确认；
用户可选择「允许一次 / 拒绝 / 永远允许」，后者持久化到白名单。

When a destructive or high-risk action is attempted, the agent prompts the
user: allow once, deny, or always allow (persisted to a whitelist).
"""
import json
import os
from typing import Callable, Dict, Optional, Tuple

ALLOW_ONCE = "once"
DENY = "deny"
ALWAYS = "always"


class ConfirmManager:
    """确认管理器 / Confirmation manager"""

    def __init__(self, whitelist_path: str = None, prompter: Callable = None):
        self.whitelist_path = whitelist_path or os.path.join(
            os.path.expanduser("~"), ".axima", "allowlist.json")
        self.whitelist: Dict[str, bool] = {}
        self.prompter = prompter or self._stdin_prompter
        self._load()

    def _load(self):
        if os.path.exists(self.whitelist_path):
            try:
                with open(self.whitelist_path, "r", encoding="utf-8") as f:
                    self.whitelist = json.load(f).get("allow", {})
            except Exception:
                self.whitelist = {}

    def _save(self):
        os.makedirs(os.path.dirname(self.whitelist_path), exist_ok=True)
        with open(self.whitelist_path, "w", encoding="utf-8") as f:
            json.dump({"allow": self.whitelist}, f, ensure_ascii=False, indent=2)

    @staticmethod
    def _stdin_prompter(action: str, detail: str) -> str:
        """默认终端提示 / Default terminal prompt"""
        print("\n⚠ 风险操作确认 / Risky action confirmation")
        print("  操作 / Action: %s" % action)
        print("  详情 / Detail: %s" % detail[:200])
        print("  [a] 允许一次 / allow once")
        print("  [d] 拒绝 / deny")
        print("  [y] 永远允许 / always allow")
        try:
            choice = input("  选择 / choice [a/d/y]: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return DENY
        return {"a": ALLOW_ONCE, "d": DENY, "y": ALWAYS}.get(choice, DENY)

    def _key(self, action: str, detail: str) -> str:
        """白名单 key：操作 + 详情签名 / whitelist key: action + detail signature"""
        return action + "::" + detail[:120]

    def is_always_allowed(self, action: str, detail: str) -> bool:
        return self.whitelist.get(self._key(action, detail), False)

    def confirm(self, action: str, detail: str) -> Tuple[bool, str]:
        """请求确认，返回 (是否允许, 决定)。
        Request confirmation; return (allowed, decision).
        """
        key = self._key(action, detail)
        if self.whitelist.get(key):
            return True, ALWAYS
        choice = self.prompter(action, detail)
        if choice == ALWAYS:
            self.whitelist[key] = True
            self._save()
            return True, ALWAYS
        if choice == ALLOW_ONCE:
            return True, ALLOW_ONCE
        return False, DENY

    def revoke(self, action: str, detail: str) -> bool:
        """撤销永远允许 / Revoke an always-allow entry"""
        key = self._key(action, detail)
        if key in self.whitelist:
            del self.whitelist[key]
            self._save()
            return True
        return False

    def list_allowed(self):
        return list(self.whitelist.keys())


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        # 模拟用户选「永远允许」/ simulate user choosing always allow
        cm = ConfirmManager(os.path.join(d, "allow.json"),
                            prompter=lambda a, x: ALWAYS)
        print(cm.confirm("delete_file", "/tmp/x.txt"))
        print(cm.confirm("delete_file", "/tmp/x.txt"))  # 第二次直接通过
        print(cm.list_allowed())
