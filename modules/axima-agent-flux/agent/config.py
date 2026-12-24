# -*- coding: utf-8 -*-
"""配置管理 / Configuration management

支持本地 Ollama 与自定义 API（OpenAI 兼容）两种后端。
Support local Ollama and custom OpenAI-compatible API backends.

配置保存在 agent/config.json，可通过 GUI 或 CLI 修改。
Configuration is stored in agent/config.json, editable via GUI or CLI.
"""
import copy
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

DEFAULT_CONFIG = {
    "backend": "ollama",              # "ollama" 或 "api" / "ollama" or "api"
    "ollama_model": "qwen3.5:4b",
    "api_base_url": "https://api.openai.com/v1",
    "api_key": "",
    "api_model": "gpt-4o-mini",
    "website": "",                    # 可选网站地址 / optional website URL
    "scenario": "coding",
    "mcp_servers": [],                # MCP 服务器配置列表 / MCP server configs
    "multi_agent": False,             # 是否启用多 Agent / enable multi-agent
    "compress_threshold": 8000,       # 历史超过此字符数则压缩 / compress when history exceeds this
}


def load_config():
    """加载配置，缺失字段用默认值补齐。
    Load configuration, filling missing fields with defaults.
    """
    if not os.path.exists(CONFIG_PATH):
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        cfg = copy.deepcopy(DEFAULT_CONFIG)
        cfg.update(data)
        return cfg
    except Exception:
        return copy.deepcopy(DEFAULT_CONFIG)


def save_config(cfg):
    """保存配置 / Save configuration"""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return CONFIG_PATH


def get_model(cfg):
    """根据后端返回模型标识 / Return model identifier based on backend"""
    if cfg.get("backend") == "api":
        return cfg.get("api_model", DEFAULT_CONFIG["api_model"])
    return cfg.get("ollama_model", DEFAULT_CONFIG["ollama_model"])


if __name__ == "__main__":
    cfg = load_config()
    print(json.dumps(cfg, ensure_ascii=False, indent=2))
