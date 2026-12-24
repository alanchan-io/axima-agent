# -*- coding: utf-8 -*-
"""Agent 启动器 / Agent launcher

启动指定的独立 Agent（daily / coding / office），复用核心引擎能力。
Launch a specific independent agent (daily / coding / office),
reusing the core engine capabilities.

用法 / Usage:
  py agents/run.py daily
  py agents/run.py coding
  py agents/run.py office
  py agents/run.py --gui coding
  py agents/run.py --list
"""
import argparse
import os
import sys

AGENTS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(AGENTS_DIR)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "agent"))

from loader import list_agents, load_agent, SUITE_NAME  # noqa: E402
from offline_agent import (compress_history, history_chars, parse_tool_call,  # noqa: E402
                           COMPRESS_THRESHOLD, clean_final_reply, is_reasoning_leak)
from model_provider import chat as provider_chat  # noqa: E402
from config import load_config, get_model  # noqa: E402
from conversation import Conversation  # noqa: E402
from tool_registry import ToolRegistry  # noqa: E402


def run_cli(agent_cfg, model=None):
    """运行 Agent 的 CLI 模式 / Run the agent in CLI mode

    用 Conversation 管理历史（支持 undo/branch），用 ToolRegistry 动态管理工具。
    Uses Conversation for history (undo/branch) and ToolRegistry for tools.
    """
    conv = Conversation(agent_cfg["system_prompt"])
    config = load_config()
    registry = ToolRegistry(allowed_tools=agent_cfg["tools"], config=config)
    allowed_tools = registry.names()
    model = model or get_model(config)
    compress_count = 0

    print("=== %s | %s ===" % (SUITE_NAME, agent_cfg["name"]))
    print("工作流 / Workflow + 规则 / Rules 已加载 / loaded")
    print("工具 / Tools: %s" % ", ".join(allowed_tools))
    print("命令 / Commands: undo（撤销）/ branch [N]（分叉）/ tools（列出工具）/ quit（退出）")
    print("输入 quit 退出 / Type quit to exit\n")

    while True:
        try:
            user_input = input("你 / You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nbye")
            break
        if not user_input:
            continue
        low = user_input.lower()
        if low in ("quit", "exit"):
            break
        if low == "undo":
            removed = conv.undo()
            print("[撤销 / Undo] 已撤销 %d 条消息 / removed %d messages\n" %
                  (len(removed), len(removed)))
            continue
        if low == "tools":
            print("\n" + registry.describe() + "\n")
            continue
        if low == "branch" or low.startswith("branch "):
            parts = user_input.split()
            idx = int(parts[1]) if len(parts) >= 2 and parts[1].lstrip("-").isdigit() else 1
            conv = conv.branch(idx)
            print("[分支 / Branch] 从第 %d 条消息分叉，当前 %d 条消息\n" % (idx, len(conv)))
            continue

        conv.append({"role": "user", "content": user_input, "turn": len(conv)})

        messages = conv.get_messages()
        if history_chars(messages) > load_config().get("compress_threshold", COMPRESS_THRESHOLD):
            messages, result = compress_history(messages, max_sentences=30)
            if result:
                conv.set_messages(messages)
                compress_count += 1
                print("[压缩 / Compressed] %d -> %d 字符" %
                      (result.get("original_chars", 0), result.get("compressed_chars", 0)))

        def agent_config():
            cfg = load_config()
            if model:
                if cfg["backend"] == "api":
                    cfg["api_model"] = model
                else:
                    cfg["ollama_model"] = model
            return cfg

        tool_rounds = 0
        consecutive_errors = 0
        while tool_rounds < 5:
            reply = provider_chat(agent_config(), conv.get_messages(),
                                  num_predict=agent_cfg.get("max_tokens", 512),
                                  temperature=agent_cfg.get("temperature", 0.3))
            tool = parse_tool_call(reply)
            if tool is None:
                # 没有工具调用：清洗掉可能的推理泄漏 / 工具 JSON 残留。
                # 若清洗后为空（整段都是推理），强制模型重新直接作答。
                final = clean_final_reply(reply, user_input)
                if not final:
                    clean = [m for m in conv.get_messages()
                             if not (m["role"] == "assistant" and is_reasoning_leak(m["content"]))]
                    clean.append({"role": "user", "content":
                                  "请直接给出最终答案，不要输出思考过程，不要调用工具：" + user_input})
                    final = clean_final_reply(
                        provider_chat(agent_config(), clean, num_predict=512, temperature=0.3))
                conv.append({"role": "assistant", "content": final})
                print("\nAgent:", final[:1000])
                break
            result = registry.call(tool["tool"], **tool.get("args", {}))
            print("[工具 / Tool %s] %s" % (tool["tool"], result[:120]))
            # 连续工具错误（参数幻觉/被拦截）→ 提前降级，不再空转。
            if result.startswith("unknown parameters") or result.startswith("blocked:"):
                consecutive_errors += 1
            else:
                consecutive_errors = 0
            if consecutive_errors >= 2:
                print("[提示] 工具连续出错，改为直接回答 / tools failed twice, answering directly")
                clean = [m for m in conv.get_messages() if m["role"] != "assistant"
                         or not m["content"].strip().startswith("{")]
                clean.append({"role": "user", "content":
                              "请不要调用任何工具，直接回答原任务：" + user_input})
                reply = provider_chat(agent_config(), clean, num_predict=512)
                reply = clean_final_reply(reply, user_input) or "（无法生成有效回答，请重试）"
                print("\nAgent:", reply[:1000])
                break
            conv.append({"role": "assistant", "content": reply})
            conv.append({"role": "user", "content": "[工具结果 / Tool result] " + result})
            tool_rounds += 1
        else:
            # 工具循环耗尽：移除历史中的工具 JSON（避免继续触发），
            # 明确要求模型直接回答原任务。
            # Tool loop exhausted: strip tool-call JSON from history and ask
            # the model to answer the original task directly, without tools.
            clean = [m for m in conv.get_messages() if m["role"] != "assistant"
                     or not m["content"].strip().startswith("{")]
            clean.append({"role": "user", "content":
                          "请不要调用任何工具，直接根据已有信息回答原任务：" + user_input})
            final = provider_chat(agent_config(), clean, num_predict=512)
            final = clean_final_reply(final, user_input)
            if not final:
                final = "（无法生成有效回答，请重试或换用其他模型）"
            conv.append({"role": "assistant", "content": final})
            print("\nAgent:", final[:1000])
        print()

    registry.close()


def run_gui(agent_cfg, model=None):
    """运行 Agent 的 GUI 模式 / Run the agent in GUI mode"""
    from agent_gui import launch_gui_with_agent
    launch_gui_with_agent(agent_cfg, model=model)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("agent", nargs="?", help="Agent 名称 / agent name: daily, coding, office")
    parser.add_argument("--gui", action="store_true", help="启动 GUI / launch GUI")
    parser.add_argument("--list", action="store_true", help="列出 Agent / list agents")
    parser.add_argument("--model", help="模型 / model override")
    args = parser.parse_args()

    if args.list:
        print("%s - 可用 Agent / Available agents:" % SUITE_NAME)
        for name in list_agents():
            cfg = load_agent(name)
            print("  %-8s %s" % (name, cfg["name"]))
        return

    if not args.agent:
        parser.error("请指定 Agent / please specify an agent (daily/coding/office)")

    agent_cfg = load_agent(args.agent)
    if args.gui:
        run_gui(agent_cfg, args.model)
    else:
        run_cli(agent_cfg, args.model)


if __name__ == "__main__":
    main()
