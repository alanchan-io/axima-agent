# 工具调用 JSON 格式 v1.0 / Tool Call JSON Format v1.0

## 请求 / Agent 输出

```json
{"tool": "read_file", "args": {"path": "src/main.rs"}}
```

- 可嵌在文字中或 ```json 代码块中
- `tool`：工具名（必须在注册表）
- `args`：参数对象，键名必须匹配工具 schema

## 响应 / 工具结果

```json
{"ok": true, "data": "文件内容", "error": null}
```

失败时 `ok=false`，`error` 为说明。

## 标准工具 / Standard tools

| 工具 | 参数 |
|---|---|
| read_file | path |
| write_file | path, content |
| append_file | path, content |
| list_dir | path |
| search_files | path, pattern |
| run_command | cmd |
| web_note | title, content |

## 安全要求 / Security

- 路径工具必须沙箱校验（realpath + commonpath）
- 命令工具必须危险命令拦截 + 超时
- 未知参数返回纠正提示
