"""axima-agent-harness 的 axima-cli 插件 / CLI plugin."""

from __future__ import annotations

import json
from typing import Any

from harness import count_tokens, legacy_estimate_tokens, run_eval, verify_result


def _cases():
    return [
        ("压缩", "Axima 可验证压缩", lambda o: "压缩" in str(o)),
        ("检索", "Axima 使用 BM25 检索", lambda o: "BM25" in str(o)),
    ]


def _candidate(x):
    return "Axima 可验证压缩" if "压缩" in str(x) else "BM25 检索"


def _cmd_tokens(args) -> int:
    extra = list(args.extra)
    text = " ".join(extra) if extra else "Axima 可验证压缩与上下文压缩技术"
    print(json.dumps({
        "cjk_tokens": count_tokens(text),
        "legacy_tokens": legacy_estimate_tokens(text),
    }, ensure_ascii=False))
    return 0


def _cmd_eval(args) -> int:
    result = run_eval(_cases(), _candidate, corpus_fingerprint="axima-harness-v1")
    print(json.dumps({**result.to_dict(), "verified": verify_result(result)}, ensure_ascii=False, indent=2))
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
    cli.register(_Command("harness-tokens", "CJK 感知 token 计数", _cmd_tokens, "axima-agent-harness"))
    cli.register(_Command("harness-eval", "跑可验证评测并输出凭证", _cmd_eval, "axima-agent-harness"))
