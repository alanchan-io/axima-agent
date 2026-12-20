# -*- coding: utf-8 -*-
"""Skill 数据结构 / Skill data structure

一个 Skill 是可复用的工作流：遇到相似场景时可直接调用，不用重新摸索。
A Skill is a reusable workflow: when a similar scenario appears, invoke it
directly instead of figuring it out again.
"""
import json
import time
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any


@dataclass
class Skill:
    """可复用技能 / A reusable skill"""
    name: str
    description: str
    scenario: str                      # 触发场景描述 / triggering scenario
    steps: List[str] = field(default_factory=list)   # 工作流步骤 / workflow steps
    tools: List[str] = field(default_factory=list)   # 用到哪些工具 / tools used
    tags: List[str] = field(default_factory=list)
    success_count: int = 0
    fail_count: int = 0
    created_at: float = field(default_factory=time.time)
    last_used: float = 0.0
    source: str = "auto"               # auto / manual

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict) -> "Skill":
        return Skill(**{k: v for k, v in d.items() if k in Skill.__dataclass_fields__})

    def to_markdown(self) -> str:
        """导出为 SKILL.md 格式（类似 Claude Code skill）/ Export as SKILL.md"""
        lines = [
            "---",
            "name: " + self.name,
            "description: " + self.description,
            "tags: " + ", ".join(self.tags),
            "success_count: " + str(self.success_count),
            "---",
            "",
            "# " + self.name,
            "",
            "## 触发场景 / Scenario",
            self.scenario,
            "",
            "## 步骤 / Steps",
        ]
        for i, step in enumerate(self.steps, 1):
            lines.append("%d. %s" % (i, step))
        if self.tools:
            lines += ["", "## 工具 / Tools", ", ".join(self.tools)]
        return "\n".join(lines)

    @staticmethod
    def from_markdown(text: str) -> "Skill":
        """从 SKILL.md 解析 / Parse from SKILL.md"""
        import re
        meta = {}
        if text.startswith("---"):
            end = text.find("---", 3)
            if end > 0:
                for line in text[3:end].strip().split("\n"):
                    if ":" in line:
                        k, v = line.split(":", 1)
                        meta[k.strip()] = v.strip()
        body = text[end + 3:] if end > 0 else text
        # 提取步骤 / extract steps
        steps = re.findall(r'^\d+\.\s+(.+)$', body, re.MULTILINE)
        # 提取场景 / extract scenario
        m = re.search(r'##\s*触发场景.*?\n(.+?)(?:\n##|\Z)', body, re.DOTALL)
        scenario = m.group(1).strip() if m else meta.get("description", "")
        # 提取工具 / extract tools
        mt = re.search(r'##\s*工具.*?\n(.+?)(?:\n##|\Z)', body, re.DOTALL)
        tools = [t.strip() for t in mt.group(1).split(",") if t.strip()] if mt else []
        return Skill(
            name=meta.get("name", "unnamed"),
            description=meta.get("description", ""),
            scenario=scenario,
            steps=steps,
            tools=tools,
            tags=[t.strip() for t in meta.get("tags", "").split(",") if t.strip()],
            success_count=int(meta.get("success_count", 0) or 0),
            source=meta.get("source", "manual"),
        )

    def confidence(self) -> float:
        """成功率置信度 / Success confidence"""
        total = self.success_count + self.fail_count
        return self.success_count / total if total else 0.0


if __name__ == "__main__":
    s = Skill("fix-import-error", "修 Python import 错误",
              "代码报 ModuleNotFoundError",
              ["读报错定位缺失模块", "搜索项目中该模块位置", "修正 import 路径", "运行测试验证"],
              ["read_file", "search_files", "run_command"], ["python", "debug"])
    md = s.to_markdown()
    print(md[:200])
    print("---roundtrip---")
    s2 = Skill.from_markdown(md)
    print(s2.name, len(s2.steps))
