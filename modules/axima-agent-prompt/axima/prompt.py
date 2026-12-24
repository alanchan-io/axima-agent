"""提示词模板管理 / Prompt template management.

版本化、变量插值、A/B 分流。用 ``string.Formatter`` 做安全的变量替换，
不用 ``eval``；A/B 分流用确定性 hash，保证同一 key 永远命中同一变体。

Versioning, variable interpolation and A/B assignment. Interpolation uses
``string.Formatter`` (no ``eval``); A/B assignment uses a deterministic hash
so the same key always maps to the same variant.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import json
import zlib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from string import Formatter
from typing import Any, Dict, Iterable, List, Optional


class PromptError(ValueError):
    """提示词错误（缺变量、未知版本等）/ Prompt error (missing var, unknown version, ...)."""


@dataclass
class Prompt:
    """一个版本的提示词模板 / A prompt template at a specific version.

    ```` `` 变量用 ``{name}`` 语法。``description`` 与 ``tags`` 仅作元数据。
    Variables use ``{name}`` syntax; ``description`` / ``tags`` are metadata.
    """

    name: str
    template: str
    version: str = "1"
    description: str = ""
    tags: List[str] = field(default_factory=list)

    def variables(self) -> List[str]:
        """返回模板中的变量名（去重、保持顺序）/ Return variable names (unique, ordered)."""
        result: List[str] = []
        for _literal, field_name, _fmt, _conv in Formatter().parse(self.template):
            if field_name and field_name not in result:
                result.append(field_name)
        return result

    def render(self, **values: Any) -> str:
        """用提供的值渲染模板；缺变量抛错 / Render with given values; raise on missing."""
        required = set(self.variables())
        missing = required - set(values)
        if missing:
            raise PromptError(f"missing variables: {sorted(missing)}")
        return self.template.format(**values)

    def to_dict(self) -> Dict[str, Any]:
        """转为可 JSON 序列化的字典 / Convert to a JSON-serializable dict."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Prompt":
        """从字典构造 / Build from a dict."""
        return cls(
            name=str(data["name"]),
            template=str(data["template"]),
            version=str(data.get("version", "1")),
            description=str(data.get("description", "")),
            tags=[str(t) for t in data.get("tags", [])],
        )


class PromptRegistry:
    """按名字与版本管理提示词 / Manage prompts by name and version."""

    def __init__(self) -> None:
        self._prompts: Dict[tuple[str, str], Prompt] = {}

    def register(self, prompt: Prompt) -> Prompt:
        """注册一个版本；同 name+version 重复则抛错 / Register a version; duplicate raises."""
        key = (prompt.name, prompt.version)
        if key in self._prompts:
            raise PromptError(f"prompt already registered: {key}")
        self._prompts[key] = prompt
        return prompt

    def get(self, name: str, version: str = "1") -> Prompt:
        """取指定版本；不存在则抛错 / Get a version; raise if missing."""
        key = (name, version)
        if key not in self._prompts:
            raise PromptError(f"unknown prompt: {key}")
        return self._prompts[key]

    def versions(self, name: str) -> List[str]:
        """列出某名字的所有版本 / List all versions of a name."""
        return sorted(v for n, v in self._prompts if n == name)

    def render(self, name: str, version: str = "1", **values: Any) -> str:
        """取模板并渲染 / Get a template and render it."""
        return self.get(name, version).render(**values)

    def write_json(self, path: str | Path) -> Path:
        """把注册表写成 JSON / Write the registry to JSON."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        data = [p.to_dict() for p in self._prompts.values()]
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    @classmethod
    def read_json(cls, path: str | Path) -> "PromptRegistry":
        """从 JSON 读回注册表 / Read a registry from JSON."""
        registry = cls()
        for raw in json.loads(Path(path).read_text(encoding="utf-8")):
            registry.register(Prompt.from_dict(raw))
        return registry


class ABTest:
    """确定性 A/B 分流 / Deterministic A/B assignment.

    同一 ``key`` 永远命中同一变体，保证实验可复现。
    The same ``key`` always maps to the same variant, so experiments reproduce.
    """

    def __init__(self, name: str, variants: Iterable[str]) -> None:
        variants_list = list(variants)
        if not variants_list:
            raise PromptError("ABTest needs at least one variant")
        self.name = name
        self.variants = variants_list

    def assign(self, key: str) -> str:
        """把 key 确定性分配到某变体 / Assign a key to a variant deterministically."""
        bucket = zlib.crc32(f"{self.name}:{key}".encode("utf-8")) % len(self.variants)
        return self.variants[bucket]
