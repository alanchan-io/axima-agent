"""通用工具积木 / General Tool Building Blocks.

把「读写档、列目录、搜索、终端执行」做成标准化积木：每个函数都做沙箱
校验（realpath + commonpath 限制在 root 内，防路径穿越/符号链接逃逸），
并返回统一的 ``{ok, data, error}`` 字典，供上层 Agent 框架直接挂载。

Turn file read/write, directory listing, search and shell execution into
standardized building blocks. Every path function performs sandbox validation
(realpath + commonpath confined to ``root``, blocking traversal and symlink
escape) and returns a uniform ``{ok, data, error}`` dict, ready to be mounted
by any Agent framework.

标准库实现，零重依赖 / Standard library only, no heavy deps.
"""

from __future__ import annotations

import fnmatch
import os
import re
import subprocess
from typing import Any, Dict, List, Optional, Union

# 危险命令特征（大小写不敏感）/ Dangerous command signatures (case-insensitive)
# 命中即拒绝执行，避免 rm -rf /、shutdown、format、fork bomb 等破坏性操作。
_DANGEROUS_REGEXES = [
    re.compile(r"\brm\s+-[a-zA-Z]*[rR][a-zA-Z]*[fF][a-zA-Z]*\b"),   # rm -rf / rm -fr
    re.compile(r"\brm\s+-[a-zA-Z]*[fF][a-zA-Z]*[rR][a-zA-Z]*\b"),   # rm -fr
    re.compile(r"\bshutdown\b"),
    re.compile(r"\breboot\b"),
    re.compile(r"\bformat\b"),
    re.compile(r"\bmkfs\b"),
    re.compile(r"\bdel\b.{0,40}[\\/][fFqQ]\b"),                     # Windows del /f
    re.compile(r":\s*\(\s*\)\s*\{"),                                # fork bomb
    re.compile(r"\bdd\b.{0,80}\bof\s*=\s*/dev/"),                   # dd of=/dev/...
    re.compile(r"\b(?:curl|wget)\b.{0,120}\|\s*(?:ba)?sh\b"),       # curl | sh
]


def _ok(data: Any) -> Dict[str, Any]:
    """构造成功结果 / Build a success result."""
    return {"ok": True, "data": data, "error": None}


def _err(error: Any) -> Dict[str, Any]:
    """构造失败结果 / Build a failure result."""
    return {"ok": False, "data": None, "error": str(error)}


def _safe_path(path: str, root: str) -> str:
    """把 ``path`` 解析为 root 内的真实绝对路径，越界则抛 ValueError。

    Resolve ``path`` to a real absolute path confined within ``root``;
    raise ``ValueError`` if it escapes the sandbox.

    先统一 root 为 realpath，再对候选路径做 realpath（解析 ``..`` 与符号
   链接），最后用 commonpath 判定包含关系。Windows 下用 normcase 忽略盘符
    大小写差异。Symlink 指向沙箱外也会被拦截。
    """
    root_real = os.path.realpath(os.path.abspath(root))
    candidate = path if os.path.isabs(path) else os.path.join(root_real, path)
    target_real = os.path.realpath(candidate)
    try:
        common = os.path.commonpath([root_real, target_real])
    except ValueError:  # 不同盘符 / different drives
        raise ValueError(f"路径越界 / path outside sandbox: {path!r}")
    if os.path.normcase(common) != os.path.normcase(root_real):
        raise ValueError(f"路径越界 / path outside sandbox: {path!r}")
    return target_real


def read_file(path: str, root: str) -> Dict[str, Any]:
    """读取沙箱内的文本档 / Read a text file inside the sandbox.

    Args:
        path: 相对 root 的路径（也接受绝对路径，仍会被校验）。
        root: 沙箱根目录 / Sandbox root directory.

    Returns:
        统一结果字典，``data`` 为文件文本 / Uniform dict, ``data`` is text.
    """
    try:
        target = _safe_path(path, root)
        if not os.path.isfile(target):
            return _err(f"不是文件 / not a file: {path}")
        with open(target, "r", encoding="utf-8") as handle:
            return _ok(handle.read())
    except (OSError, ValueError) as exc:
        return _err(exc)


def write_file(path: str, content: str, root: str) -> Dict[str, Any]:
    """写入沙箱内的文本档（按需创建父目录）/ Write a text file in the sandbox.

    Returns:
        统一结果字典，``data`` 含写入路径与字节数 / ``data`` has path and size.
    """
    try:
        target = _safe_path(path, root)
        parent = os.path.dirname(target)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(content)
        # f.write 返回字符数，这里报告实际 UTF-8 字节数 / report real byte count.
        return _ok({"path": path, "bytes": len(content.encode("utf-8"))})
    except (OSError, ValueError, TypeError) as exc:
        return _err(exc)


def list_dir(path: str, root: str) -> Dict[str, Any]:
    """列出沙箱内目录条目（排序）/ List entries of a directory in the sandbox.

    Returns:
        统一结果字典，``data`` 为排序后的名称列表 / sorted names.
    """
    try:
        target = _safe_path(path, root)
        if not os.path.isdir(target):
            return _err(f"不是目录 / not a directory: {path}")
        return _ok(sorted(os.listdir(target)))
    except (OSError, ValueError) as exc:
        return _err(exc)


def search_files(path: str, pattern: str, root: str) -> Dict[str, Any]:
    """在沙箱目录内递归按 glob 模式搜索文件 / Recursively glob for files.

    使用 fnmatch 匹配文件名，返回相对 root 的正斜杠路径，便于跨平台使用。
    Match file names with fnmatch; return forward-slash paths relative to root.

    Returns:
        统一结果字典，``data`` 为排序后的相对路径列表 / sorted relative paths.
    """
    try:
        base = _safe_path(path, root)
        if not os.path.isdir(base):
            return _err(f"不是目录 / not a directory: {path}")
        matches: List[str] = []
        # os.walk 默认 followlinks=False，不会穿越符号链接目录逃逸沙箱。
        for dirpath, _dirnames, filenames in os.walk(base):
            for name in filenames:
                if fnmatch.fnmatch(name, pattern):
                    full = os.path.join(dirpath, name)
                    rel = os.path.relpath(full, root).replace(os.sep, "/")
                    matches.append(rel)
        return _ok(sorted(matches))
    except (OSError, ValueError) as exc:
        return _err(exc)


def _is_dangerous(cmd: Union[str, List[str]]) -> Optional[str]:
    """返回命中的危险特征，安全则返回 None / Return matched dangerous pattern."""
    text = cmd if isinstance(cmd, str) else " ".join(str(part) for part in cmd)
    lowered = text.lower()
    for regex in _DANGEROUS_REGEXES:
        if regex.search(lowered):
            return regex.pattern
    return None


def run_command(
    cmd: Union[str, List[str]], root: str, timeout: int = 30
) -> Dict[str, Any]:
    """在沙箱目录内执行命令，拦截危险命令并限制超时。

    Execute a command inside the sandbox, blocking dangerous commands and
    enforcing a timeout. ``cmd`` 可为字符串（shell=True）或参数列表
    （shell=False，更安全，跨平台）。

    Returns:
        统一结果字典，``data`` 含 stdout/stderr/returncode / Uniform dict.
    """
    dangerous = _is_dangerous(cmd)
    if dangerous:
        return _err(f"危险命令已拦截 / dangerous command blocked: {dangerous}")
    try:
        cwd = os.path.realpath(os.path.abspath(root))
        proc = subprocess.run(
            cmd,
            cwd=cwd,
            shell=isinstance(cmd, str),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return _ok({
            "stdout": proc.stdout,
            "stderr": proc.stderr,
            "returncode": proc.returncode,
        })
    except subprocess.TimeoutExpired:
        return _err(f"命令超时 / command timed out after {timeout}s")
    except (OSError, ValueError) as exc:
        return _err(exc)
