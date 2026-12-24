"""axima-agent-redact 的 axima-cli 插件 / CLI plugin for axima-cli.

参数用位置形式（args.extra），不依赖 __file__ / from cli import Command，
以兼容 discover() 用 exec 加载插件的方式。
"""

from __future__ import annotations

import json
import os
from typing import Any

from redact import redact, restore


def _corpus_path() -> str:
    try:
        here = os.path.dirname(os.path.abspath(__file__))
    except NameError:
        here = os.path.join(os.path.dirname(os.getcwd()), "axima-agent-redact")
    return os.path.join(here, "corpus.txt")


def _cmd_redact(args) -> int:
    extra = list(args.extra)
    reversible = "reversible" in extra
    path = _corpus_path()
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    cleaned, report = redact(text, reversible=reversible)
    print(json.dumps({"cleaned": cleaned, "report": report.to_dict()}, ensure_ascii=False, indent=2))
    return 0


def _cmd_check(args) -> int:
    path = _corpus_path()
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    _, report = redact(text)
    print(json.dumps(report.to_dict(), ensure_ascii=False))
    return 0


class _Command:
    def __init__(self, name, description, handler, module):
        self.name = name
        self.description = description
        self.handler = handler
        self.module = module

    def to_dict(self):
        return {"name": self.name, "description": self.description, "module": self.module}


def register(cli: Any) -> None:
    cli.register(_Command("redact", "脱敏语料中的敏感信息", _cmd_redact, "axima-agent-redact"))
    cli.register(_Command("redact-check", "仅报告脱敏统计", _cmd_check, "axima-agent-redact"))
