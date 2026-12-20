# Axima Evolve

AI 自动进化与 Skill 自创建 / AI auto-evolution and self-created skills.

## 核心闭环 / Core loop

```
遇到场景 → 执行工作流 → 成功 → 沉淀为 SKILL.md
         → 下次相似场景 → 自动匹配复用 → 追踪成功率 → 淘汰失效
```

## 用法 / Usage

```python
from engine import EvolutionEngine

e = EvolutionEngine()  # 默认 ~/.axima/skills

# 成功后沉淀技能 / distill a successful workflow
e.distill("修复 Python import 错误",
          ["读报错", "搜索模块", "修正路径", "测试"],
          ["read_file", "search_files", "run_command"])

# 下次相似场景自动匹配 / auto-match next time
skill = e.match("代码报 ModuleNotFoundError")
if skill:
    print(skill.steps)  # 直接复用 / reuse directly

# 追踪效果 / track outcomes
e.record_outcome(skill.name, success=True)

# 淘汰失效技能 / prune failing skills
e.prune()
```

## Skill 格式 / Skill format

SKILL.md 用 YAML frontmatter + Markdown，兼容 Claude Code skill 风格。

## 测试 / Tests

```bash
py test_evolve.py   # 8 tests
```
