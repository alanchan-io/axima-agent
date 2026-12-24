# -*- coding: utf-8 -*-
"""Agent 加载器 / Agent loader

读取独立 Agent 定义（agent.json + workflow.md + rules.md），组装 system prompt。
Load an independent agent definition (agent.json + workflow.md + rules.md)
and assemble the system prompt.

每个 Agent 是独立实体，有自己的身份、工作流、规则。
Each agent is an independent entity with its own identity, workflow, and rules.
"""
import json
import os

# 整套 Agent 的总名 / Suite name for all agents
SUITE_NAME = "Axima-agent"
SUITE_TAGLINE = "可验证上下文压缩智能体套件 / Verifiable context-compression agent suite"

AGENTS_DIR = os.path.dirname(os.path.abspath(__file__))


def list_agents():
    """列出所有 Agent / List all agents"""
    agents = []
    for name in sorted(os.listdir(AGENTS_DIR)):
        path = os.path.join(AGENTS_DIR, name, "agent.json")
        if os.path.exists(path):
            agents.append(name)
    return agents


def load_agent(name):
    """加载 Agent 定义 / Load an agent definition

    返回 dict：id, name, description, tools, model, temperature, max_tokens,
    system_prompt（由身份+工作流+规则组装）。
    """
    agent_dir = os.path.join(AGENTS_DIR, name)
    config_path = os.path.join(agent_dir, "agent.json")
    if not os.path.exists(config_path):
        raise ValueError("agent not found: " + name)

    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    def read_md(field):
        path = os.path.join(agent_dir, cfg.get(field, ""))
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    workflow = read_md("workflow")
    rules = read_md("rules")

    # 组装 system prompt：身份 + 工作流 + 规则
    # Assemble system prompt: identity + workflow + rules
    system_prompt = "\n\n".join([
        "# 身份 / Identity\n" + cfg.get("description", ""),
        "# 工作流 / Workflow\n" + workflow,
        "# 规则 / Rules\n" + rules,
    ])

    cfg["system_prompt"] = system_prompt
    cfg["dir"] = agent_dir
    return cfg


if __name__ == "__main__":
    print("可用 Agent / Available agents:", ", ".join(list_agents()))
    for name in list_agents():
        a = load_agent(name)
        print("\n=== %s ===" % a["name"])
        print("工具 / Tools:", ", ".join(a["tools"]))
        print("System prompt 长度 / length:", len(a["system_prompt"]))
