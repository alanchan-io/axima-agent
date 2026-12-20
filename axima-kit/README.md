# Axima Kit

通用工具与 MCP 插槽 / General Tools & MCP Slot

把「读写档、终端执行、搜索、网络查询入口」做成标准化积木与标准协议插槽，
以后换其他 Agent 框架也能直接挂载。

Turn file I/O, shell execution, search and network-query entry points into
standardized building blocks and a standard protocol slot, so any Agent
framework can mount them directly.

**零重依赖 / Zero heavy dependencies**：仅用 Python 3 标准库 / Python 3 stdlib only.

---

## 模块 / Modules

### 1. `tools.py` — 标准化工具积木 / Standardized Tool Building Blocks

| 函数 / Function | 作用 / Purpose |
| --- | --- |
| `read_file(path, root)` | 读取沙箱内文本档 / Read a text file in the sandbox |
| `write_file(path, content, root)` | 写入沙箱内文本档（建父目录）/ Write a file (create parents) |
| `list_dir(path, root)` | 列出沙箱内目录条目 / List directory entries |
| `search_files(path, pattern, root)` | 递归 glob 搜索文件 / Recursively glob for files |
| `run_command(cmd, root, timeout=30)` | 沙箱内执行命令 + 危险拦截 + 超时 / Execute with safety + timeout |

- **沙箱校验 / Sandbox**：所有路径工具用 `realpath + commonpath` 把路径限制在 `root`
  内，相对 `..` 穿越、绝对路径逃逸、符号链接逃逸均被拦截。
  All path tools confine paths to `root` via `realpath + commonpath`; traversal,
  absolute escape and symlink escape are blocked.
- **危险命令拦截 / Dangerous command blocking**：`rm -rf`、`shutdown`、`format`、
  `mkfs`、fork bomb、`curl | sh` 等命中即拒绝；`timeout` 防止挂死。
- **统一返回 / Uniform result**：`{"ok": bool, "data": ..., "error": ...}`。

```python
from tools import read_file, write_file, run_command

write_file("notes/a.txt", "hello", root="/tmp/sandbox")
print(read_file("notes/a.txt", root="/tmp/sandbox"))  # {'ok': True, 'data': 'hello', ...}
```

### 2. `registry.py` — 工具注册表 / Tool Registry

`ToolRegistry` 按名字注册工具，保存 schema（供 MCP `tools/list` 使用）：

- `register(name, fn, schema=None)` — 注册 / register
- `unregister(name)` — 注销 / unregister
- `get(name)` — 取 `{"fn", "schema"}` 记录 / fetch record
- `call(name, **kwargs)` — 调用 / call
- `list_tools()` — MCP schema 列表 / MCP schema list

```python
from registry import ToolRegistry

registry = ToolRegistry()
registry.register("add", lambda a, b: a + b,
                  {"description": "求和", "inputSchema": {"type": "object"}})
registry.call("add", a=1, b=2)  # 3
```

### 3. `mcp_adapter.py` — MCP 插槽 / MCP Slot

`MCPAdapter(registry)` 把注册表暴露为相容 MCP 的 stdio JSON-RPC 服务器：

- `handle_line(line)` — 处理单行请求，返回响应 JSON 字符串（通知返回空串）
- `run(stdin, stdout)` — 运行 stdio 循环 / run the stdio loop

支持方法 / Methods：`initialize`、`tools/list`、`tools/call`、`ping`、
`notifications/*`（无响应）。

正确生成 JSON（参考 `mcp.rs` 修复经验）：字符串 id 保留引号、`ping` 返回 `{}`、
输入 `\\uXXXX`（含代理对）正确解码；底层用标准库 `json` 保证合法输出。

```python
from registry import ToolRegistry
from mcp_adapter import MCPAdapter

adapter = MCPAdapter(ToolRegistry())
print(adapter.handle_line('{"jsonrpc":"2.0","id":"1","method":"ping"}'))
# {"jsonrpc": "2.0", "id": "1", "result": {}}
```

### 4. `test_kit.py` — 统一测试入口 / Unified Test Entry

全部测试使用临时目录，纯标准库。运行：

```bash
py test_kit.py
# 全部通过输出 / all-pass output:
# [PASS] axima-kit all tests passed
```

---

## 设计目标 / Design Goals

- **可移植 / Portable**：协议与框架解耦，换 Agent 框架只需替换挂载方式。
- **安全 / Safe**：路径沙箱 + 危险命令拦截，避免越权与破坏性操作。
- **零依赖 / Dependency-free**：仅 Python 3 标准库，开箱即用。
