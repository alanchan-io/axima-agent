# Axima-agent - 独立 Agent 定义 / Independent Agent Definitions

**Axima-agent** 是整套 Agent 的总名（可验证上下文压缩智能体套件）。
Axima-agent is the suite name for all agents (verifiable axima-fluxion agent suite).

本目录包含三个**独立的 Agent**，每个 Agent 本身就是一个场景，而非一个 Agent 切换场景。
This directory contains three **independent agents**. Each agent IS a scenario,
rather than a single agent switching between scenarios.

类似 Claude Code 的 subagent 机制：每个 Agent 有独立的身份、工作流、规则。
Similar to Claude Code's subagent mechanism: each agent has its own identity, workflow, and rules.

## 三个 Agent / Three agents

| Agent | 身份 / Identity | 工具 / Tools |
|---|---|---|
| `daily` | 日常助手 / Daily assistant | 文件 + 本地笔记 / files + local notes |
| `coding` | 代码助手 / Coding assistant | 全部工具（含命令执行）/ all tools |
| `office` | 办公助手 / Office assistant | 文件 + 本地笔记 / files + local notes |

## 目录结构 / Directory structure

```
agents/
  daily/
    agent.json     身份、工具、模型参数 / identity, tools, model params
    workflow.md    工作流步骤 / workflow steps
    rules.md       行为规则 / behavior rules
  coding/
    agent.json
    workflow.md
    rules.md
  office/
    agent.json
    workflow.md
    rules.md
  loader.py       加载定义，组装 system prompt / load definitions, assemble prompt
  run.py          启动器 / launcher
  test_agents.py  工作流测试 / workflow tests
```

## system prompt 组装 / System prompt assembly

每个 Agent 的 system prompt 由三部分拼接：
Each agent's system prompt is assembled from three parts:

```
身份 / Identity (agent.json description)
  + 工作流 / Workflow (workflow.md)
  + 规则 / Rules (rules.md)
```

## 使用 / Usage

```bash
# 列出 Agent / list agents
py agents/run.py --list

# 启动指定 Agent（CLI）/ launch a specific agent (CLI)
py agents/run.py daily
py agents/run.py coding
py agents/run.py office

# 启动指定 Agent（GUI）/ launch a specific agent (GUI)
py agents/run.py --gui coding
```

## 自定义 / Customization

修改任一 Agent 的 `workflow.md` 或 `rules.md` 即可改变其行为，无需改代码。
Edit any agent's `workflow.md` or `rules.md` to change its behavior without touching code.

例如，给 coding-agent 加规则「所有 Python 代码必须带类型注解」：
For example, add a rule to the coding agent: "all Python code must have type annotations":

```markdown
7. **类型注解 / Type hints**：所有 Python 代码必须带类型注解。
```

下次启动该 Agent 即生效。
It takes effect the next time the agent starts.

## 与旧场景模式的区别 / Difference from the old scenario mode

- **旧 / Old**：一个 Agent，运行时 `scenario` 参数切换 system prompt。
  One agent, switching system prompt via a `scenario` parameter at runtime.
- **新 / New**：三个独立 Agent 定义，每个有自己的工作流和规则文件，
  通过 `agents/run.py` 启动指定 Agent。
  Three independent agent definitions, each with its own workflow and rules files,
  launched by `agents/run.py`.
