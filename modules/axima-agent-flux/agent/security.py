# -*- coding: utf-8 -*-
"""安全工具 / Security utilities

 protecting file tools from path traversal and command injection.
防止文件工具路径穿越与命令注入。

默认沙箱为项目根目录，可通过环境变量 CONTEXT_COMPRESS_SANDBOX 覆盖。
Sandbox defaults to the project root; override with CONTEXT_COMPRESS_SANDBOX.
"""
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SANDBOX = os.path.abspath(os.environ.get("CONTEXT_COMPRESS_SANDBOX", PROJECT_ROOT))

# 危险命令特征（小写匹配）/ dangerous command patterns (lowercase match)
DANGEROUS = [
    "rm -rf", "rm /", "rm -r", "rm -f", "del /f", "format ", "mkfs", "diskpart",
    "shutdown", "taskkill /f", "start /b", "reg delete",
    ":(){", "drop database", "truncate table",
    "> /dev/sda", "curl |", "wget |", "iwr |", "iex ",
]


def safe_path(path, allow_absolute=False):
    """将路径限制在沙箱内，返回 (ok, resolved_path, error)。
    Resolve a path within the sandbox; return (ok, resolved_path, error).
    """
    if not path:
        return False, "", "empty path"
    # 展开 ~ 与环境变量 / expand ~ and environment variables
    expanded = os.path.expandvars(os.path.expanduser(path))
    # 用 realpath 解析符号链接/目录联接，防止链接逃逸。
    # Use realpath to resolve symlinks/junctions, preventing link escapes.
    candidate = os.path.realpath(os.path.join(SANDBOX, expanded))
    sandbox_real = os.path.realpath(SANDBOX)
    try:
        common = os.path.commonpath([os.path.normcase(sandbox_real),
                                     os.path.normcase(candidate)])
    except ValueError:
        return False, "", "path outside sandbox"
    if common != os.path.normcase(sandbox_real):
        return False, "", "path outside sandbox: " + path
    return True, candidate, ""


def safe_command(cmd):
    """检查命令是否安全，返回 (ok, error)。
    Check whether a command is safe; return (ok, error).
    """
    if not cmd or not cmd.strip():
        return False, "empty command"
    # 归一化空白（双空格/tab 绕过）/ normalize whitespace (defeat double-space/tab bypass)
    import re as _re
    lowered = _re.sub(r'\s+', ' ', cmd.lower()).strip()
    for pattern in DANGEROUS:
        normalized = _re.sub(r'\s+', ' ', pattern.lower()).strip()
        if normalized in lowered:
            return False, "dangerous command blocked: " + pattern.strip()
    return True, ""


if __name__ == "__main__":
    print("Sandbox:", SANDBOX)
    for p in ["src/main.rs", "../../etc/passwd", "C:/Windows/System32", "~/.ssh/id_rsa"]:
        print(p, "->", safe_path(p))
    for c in ["echo hello", "rm -rf /", "cargo test", "shutdown /s"]:
        print(c, "->", safe_command(c))
