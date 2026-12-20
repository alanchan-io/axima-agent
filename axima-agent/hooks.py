# -*- coding: utf-8 -*-
"""Hook 挂钩 / Lifecycle hooks

生命周期挂钩（例如每次写档后自动跑格式化工具）。
Lifecycle hooks (e.g. auto-run formatter after every file write).
"""
from typing import Callable, Dict, List


class HookManager:
    """管理生命周期挂钩 / Manage lifecycle hooks"""

    def __init__(self):
        self.hooks: Dict[str, List[Callable]] = {}

    def register(self, event: str, fn: Callable):
        """注册挂钩 / Register a hook"""
        self.hooks.setdefault(event, []).append(fn)

    def trigger(self, event: str, context: dict) -> List[str]:
        """触发挂钩 / Trigger hooks for an event"""
        results = []
        for fn in self.hooks.get(event, []):
            try:
                results.append(str(fn(context)))
            except Exception as e:
                results.append("[hook error] " + str(e))
        return results


if __name__ == "__main__":
    h = HookManager()
    h.register("after_write", lambda ctx: "格式化 " + ctx.get("path", ""))
    h.register("after_write", lambda ctx: "lint " + ctx.get("path", ""))
    print(h.trigger("after_write", {"path": "main.py"}))
