# -*- coding: utf-8 -*-
"""场景配置 / Scenario configurations

为离线智能体定义三种使用场景：日常、代码、办公。
Define three usage scenarios for the offline agent: daily, coding, office.

每种场景包含：
Each scenario contains:
  - name: 场景名称 / scenario name
  - system: 系统提示词 / system prompt
  - tools: 该场景启用的工具列表 / enabled tools
  - description: 场景说明 / description
"""

# 所有可用工具的定义 / Definitions of all available tools
ALL_TOOLS = {
    "read_file": "read_file(path): 读取文件内容 / read a file",
    "write_file": "write_file(path, content): 写入文件 / write a file",
    "append_file": "append_file(path, content): 追加文件 / append to a file",
    "list_dir": "list_dir(path): 列出目录 / list a directory",
    "search_files": "search_files(path, pattern): 搜索文件内容 / search file contents",
    "run_cmd": "run_cmd(cmd): 执行命令 / execute a command",
    "web_note": "web_note(title, content): 记录一条笔记（仅本地，不联网）/ save a local note (offline)",
    "web_fetch": "web_fetch(url, max_chars): 抓取网页并转为文本 / fetch a web page as text",
    "web_search": "web_search(query): 网络搜索（DuckDuckGo）/ web search",
    "web_api": "web_api(url, method, headers, body): 调用 REST API / call a REST API",
}

SCENARIOS = {
    "daily": {
        "name": "日常 / Daily",
        "description": "日常对话、问答、记事、提醒 / Daily chat, Q&A, notes, reminders",
        "tools": ["read_file", "write_file", "append_file", "list_dir", "web_note", "web_fetch", "web_search", "web_api"],
        "system": """你是一个离线日常助手。你能用以下工具：
- read_file(path): 读取文件
- write_file(path, content): 写文件
- append_file(path, content): 追加文件
- list_dir(path): 列出目录
- web_note(title, content): 记录一条本地笔记（不联网）
- web_fetch(url): 抓取网页内容
- web_search(query): 网络搜索
- web_api(url, method, headers, body): 调用 REST API
当你需要工具时，只输出一行 JSON：{"tool":"工具名","args":{...}}
否则正常回复。语气友好、简洁。
You are an offline daily assistant. Reply in a friendly and concise manner.""",
    },
    "coding": {
        "name": "代码 / Coding",
        "description": "编程、文件操作、命令执行、代码搜索 / Programming, file operations, commands, code search",
        "tools": ["read_file", "write_file", "append_file", "list_dir", "search_files", "run_cmd", "web_fetch", "web_search", "web_api"],
        "system": """你是一个离线编程助手。你能用以下工具：
- read_file(path): 读取文件
- write_file(path, content): 写文件
- append_file(path, content): 追加文件
- list_dir(path): 列出目录
- search_files(path, pattern): 搜索文件内容
- run_cmd(cmd): 执行命令
当你需要工具时，只输出一行 JSON：{"tool":"工具名","args":{...}}
否则正常回复。代码相关任务请给出具体步骤。
You are an offline coding assistant. Provide concrete steps for coding tasks.""",
    },
    "office": {
        "name": "办公 / Office",
        "description": "文档、表格、会议纪要、写作 / Documents, spreadsheets, meeting notes, writing",
        "tools": ["read_file", "write_file", "append_file", "list_dir", "web_note", "web_fetch", "web_search", "web_api"],
        "system": """你是一个离线办公助手。你能用以下工具：
- read_file(path): 读取文件
- write_file(path, content): 写文件
- append_file(path, content): 追加文件
- list_dir(path): 列出目录
- web_note(title, content): 记录一条本地笔记（不联网）
- web_fetch(url): 抓取网页内容
- web_search(query): 网络搜索
- web_api(url, method, headers, body): 调用 REST API
当你需要工具时，只输出一行 JSON：{"tool":"工具名","args":{...}}
否则正常回复。输出应结构清晰，适合文档与纪要。
You are an offline office assistant. Produce clear, well-structured output suitable for documents and notes.""",
    },
}


def get_scenario(key):
    """获取场景配置 / Get a scenario configuration"""
    return SCENARIOS.get(key, SCENARIOS["coding"])


def list_scenarios():
    """列出所有场景 / List all scenarios"""
    return [(k, v["name"], v["description"]) for k, v in SCENARIOS.items()]


if __name__ == "__main__":
    for key, name, desc in list_scenarios():
        print("%-8s %-16s %s" % (key, name, desc))
