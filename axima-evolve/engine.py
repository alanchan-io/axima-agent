# -*- coding: utf-8 -*-
"""AI 自动进化引擎 / AI auto-evolution engine

核心闭环：
1. 遇到场景 → 执行工作流
2. 成功 → 沉淀为 Skill（SKILL.md）
3. 下次相似场景 → 自动匹配并复用 Skill
4. 持续追踪成功率，淘汰失效 Skill

Loop: scenario -> execute -> distill into Skill -> match & reuse next time.
"""
import json
import os
import re
import time
from typing import List, Dict, Optional

from skill import Skill


def _bigrams(text: str) -> set:
    chars = [c for c in text.lower() if not c.isspace()]
    return {chars[i] + chars[i + 1] for i in range(len(chars) - 1)}


def similarity(a: str, b: str) -> float:
    """文本相似度（bigram Jaccard + token 重叠）
    Text similarity via bigram Jaccard combined with token overlap.

    bigram 对中文好，token 重叠对英文技术词（如 ModuleNotFoundError）好。
    """
    sa, sb = _bigrams(a), _bigrams(b)
    bigram = len(sa & sb) / len(sa | sb) if sa and sb else 0.0
    ta = set(w.lower() for w in re.findall(r'\w+', a) if len(w) > 2)
    tb = set(w.lower() for w in re.findall(r'\w+', b) if len(w) > 2)
    token = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    return max(bigram, token)


class EvolutionEngine:
    """自动进化引擎 / Auto-evolution engine"""

    def __init__(self, skills_dir: str = None):
        self.skills_dir = skills_dir or os.path.join(
            os.path.expanduser("~"), ".axima", "skills")
        self.skills: Dict[str, Skill] = {}
        self._load()

    def _load(self):
        """从目录加载所有 SKILL.md / Load all SKILL.md files"""
        if not os.path.isdir(self.skills_dir):
            return
        for fn in os.listdir(self.skills_dir):
            if fn.endswith(".md"):
                path = os.path.join(self.skills_dir, fn)
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        skill = Skill.from_markdown(f.read())
                    self.skills[skill.name] = skill
                except Exception:
                    pass

    def save_skill(self, skill: Skill):
        """保存 Skill 到 SKILL.md / Save a skill as SKILL.md"""
        os.makedirs(self.skills_dir, exist_ok=True)
        path = os.path.join(self.skills_dir, skill.name + ".md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(skill.to_markdown())
        self.skills[skill.name] = skill

    def distill(self, scenario: str, steps: List[str], tools: List[str] = None,
                success: bool = True, name: str = None) -> Skill:
        """把成功的工作流沉淀成 Skill / Distill a successful workflow into a skill"""
        name = name or self._auto_name(scenario)
        existing = self.skills.get(name)
        if existing:
            # 更新已有 Skill / update existing skill
            existing.steps = steps
            existing.tools = tools or existing.tools
            if success:
                existing.success_count += 1
            else:
                existing.fail_count += 1
            existing.last_used = time.time()
            self.save_skill(existing)
            return existing
        skill = Skill(
            name=name,
            description=scenario[:80],
            scenario=scenario,
            steps=steps,
            tools=tools or [],
            success_count=1 if success else 0,
            fail_count=0 if success else 1,
            last_used=time.time(),
        )
        self.save_skill(skill)
        return skill

    def _auto_name(self, scenario: str) -> str:
        """自动生成 skill 名 / Auto-generate a skill name"""
        words = re.findall(r'\w+', scenario.lower())
        return "-".join(words[:4]) or "skill-" + str(int(time.time()))

    # 常见技术词同义词 / common technical synonyms for semantic-ish matching
    SYNONYMS = {
        "importerror": "import", "modulenotfounderror": "import",
        "module": "import", "依赖": "import", "导入": "import",
        "报错": "错误", "exception": "错误", "error": "错误",
        "失败": "错误", "bug": "错误", "exception": "错误",
        "修复": "fix", "解决": "fix", "repair": "fix",
    }

    def _expand(self, text: str) -> str:
        """同义词扩展 / Expand synonyms into canonical forms"""
        words = re.findall(r'\w+', text.lower())
        extra = [self.SYNONYMS[w] for w in words if w in self.SYNONYMS]
        return text + " " + " ".join(extra)

    def match(self, scenario: str, threshold: float = 0.15) -> Optional[Skill]:
        """找最匹配的 Skill / Find the best matching skill"""
        best, best_score = None, threshold
        query = self._expand(scenario)
        for skill in self.skills.values():
            # 只考虑成功率高的 / only consider skills with decent confidence
            if skill.confidence() < 0.5 and skill.success_count + skill.fail_count > 0:
                continue
            candidates = [skill.scenario, skill.description] + skill.tags
            score = max(similarity(query, self._expand(c)) for c in candidates)
            if score > best_score:
                best, best_score = skill, score
        if best:
            best.last_used = time.time()
        return best

    def record_outcome(self, name: str, success: bool):
        """记录一次使用结果 / Record a usage outcome"""
        skill = self.skills.get(name)
        if not skill:
            return
        if success:
            skill.success_count += 1
        else:
            skill.fail_count += 1
        skill.last_used = time.time()
        self.save_skill(skill)

    def prune(self, max_fail_ratio: float = 0.7) -> List[str]:
        """淘汰失效 Skill / Prune failing skills"""
        removed = []
        for name, skill in list(self.skills.items()):
            total = skill.success_count + skill.fail_count
            if total >= 3 and skill.fail_count / total > max_fail_ratio:
                path = os.path.join(self.skills_dir, name + ".md")
                if os.path.exists(path):
                    os.remove(path)
                del self.skills[name]
                removed.append(name)
        return removed

    def stats(self) -> dict:
        """统计 / Statistics"""
        return {
            "total_skills": len(self.skills),
            "auto": sum(1 for s in self.skills.values() if s.source == "auto"),
            "manual": sum(1 for s in self.skills.values() if s.source == "manual"),
            "total_success": sum(s.success_count for s in self.skills.values()),
            "total_fail": sum(s.fail_count for s in self.skills.values()),
        }


if __name__ == "__main__":
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        e = EvolutionEngine(d)
        e.distill("修复 Python import 错误", ["读报错", "搜索模块", "修正路径", "测试"],
                  ["read_file", "search_files", "run_command"])
        m = e.match("代码报 ModuleNotFoundError 怎么修")
        print("匹配到:", m.name if m else None)
        print("统计:", e.stats())
