# -*- coding: utf-8 -*-
"""AST 语法树索引 / AST syntax tree index

用 Python 标准库 ``ast`` 解析 .py 文件，提取函数签名、参数、类、调用关系与行号，
输出结构化符号信息。其他语言预留 tree-sitter 接口，按需导入并优雅降级。
Parse .py files with the stdlib ``ast`` module; extract function signatures,
parameters, classes, call relationships and line numbers as structured symbols.
Other languages reserve a tree-sitter hook that is imported on demand with a
graceful fallback.
"""
from __future__ import annotations

import ast
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class Symbol:
    """结构化代码符号 / A structured code symbol."""

    name: str
    kind: str                       # function / method / class
    file: str
    lineno: int
    end_lineno: int = 0
    signature: str = ""
    params: List[str] = field(default_factory=list)
    calls: List[str] = field(default_factory=list)
    docstring: str = ""

    def to_dict(self) -> dict:
        """转为普通字典 / Convert to a plain dict."""
        return {
            "name": self.name,
            "kind": self.kind,
            "file": self.file,
            "lineno": self.lineno,
            "end_lineno": self.end_lineno,
            "signature": self.signature,
            "params": list(self.params),
            "calls": list(self.calls),
            "docstring": self.docstring,
        }


def _call_name(node: ast.AST) -> Optional[str]:
    """从 ``Call.func`` 节点提取可读名称 / Extract a readable name from a Call.func node.

    支持 ``foo()``、``self.foo()``、``os.path.join()`` 等常见形式，返回最右端的
    属性名或函数名。Supports Name / Attribute (and Subscript) forms, returning
    the right-most attribute or function name.
    """
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Subscript):
        return _call_name(node.value)
    return None


def _signature(node: ast.FunctionDef) -> str:
    """生成函数签名字符串 / Build a function signature string."""
    a = node.args
    bits: List[str] = []

    pos = list(a.posonlyargs) + list(a.args)
    defaults = list(a.defaults)
    num_no_default = len(pos) - len(defaults)
    for i, arg in enumerate(pos):
        text = arg.arg
        if arg.annotation is not None:
            text += ": " + ast.unparse(arg.annotation)
        if i >= num_no_default:
            text += "=" + ast.unparse(defaults[i - num_no_default])
        bits.append(text)

    if a.posonlyargs:
        bits.insert(len(a.posonlyargs), "/")
    if a.vararg is not None:
        bits.append("*" + a.vararg.arg)
    elif a.kwonlyargs:
        bits.append("*")
    for arg, dv in zip(a.kwonlyargs, a.kw_defaults):
        text = arg.arg
        if arg.annotation is not None:
            text += ": " + ast.unparse(arg.annotation)
        if dv is not None:
            text += "=" + ast.unparse(dv)
        bits.append(text)
    if a.kwarg is not None:
        bits.append("**" + a.kwarg.arg)

    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return "%s %s(%s)" % (prefix, node.name, ", ".join(bits))


def _params(node: ast.FunctionDef) -> List[str]:
    """提取参数名列表 / Extract the parameter name list."""
    a = node.args
    names = [arg.arg for arg in a.posonlyargs] + [arg.arg for arg in a.args]
    if a.vararg is not None:
        names.append("*" + a.vararg.arg)
    names += [arg.arg for arg in a.kwonlyargs]
    if a.kwarg is not None:
        names.append("**" + a.kwarg.arg)
    return names


class _SymbolCollector(ast.NodeVisitor):
    """遍历 AST 收集符号与调用关系 / Walk the AST collecting symbols and calls."""

    def __init__(self, file: str, index: "ASTIndex"):
        self.file = file
        self.index = index
        self.local_symbols: List[Symbol] = []
        self._scope_stack: List[str] = []

    def _record_call(self, callee: str) -> None:
        """把当前作用域内的一次调用记入索引 / Record a call in the current scope."""
        if not self._scope_stack or not callee:
            return
        caller = self._scope_stack[-1]
        for sym in self.local_symbols:
            if sym.name == caller and callee not in sym.calls:
                sym.calls.append(callee)
        self.index._callees.setdefault(caller, [])
        if callee not in self.index._callees[caller]:
            self.index._callees[caller].append(callee)
        self.index._callers.setdefault(callee, [])
        if caller not in self.index._callers[callee]:
            self.index._callers[callee].append(caller)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._handle_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._handle_function(node)

    def _handle_function(self, node: ast.FunctionDef) -> None:
        sym = Symbol(
            name=node.name,
            kind="function",
            file=self.file,
            lineno=node.lineno,
            end_lineno=getattr(node, "end_lineno", 0) or 0,
            signature=_signature(node),
            params=_params(node),
            docstring=ast.get_docstring(node) or "",
        )
        self.local_symbols.append(sym)
        self.index._register(sym)

        # 函数体内嵌套定义的方法/函数也归入当前作用域的调用来源
        self._scope_stack.append(node.name)
        for stmt in node.body:
            self.visit(stmt)
        self._scope_stack.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        sym = Symbol(
            name=node.name,
            kind="class",
            file=self.file,
            lineno=node.lineno,
            end_lineno=getattr(node, "end_lineno", 0) or 0,
            signature="class %s" % node.name,
            docstring=ast.get_docstring(node) or "",
        )
        self.local_symbols.append(sym)
        self.index._register(sym)
        for stmt in node.body:
            self.visit(stmt)

    def visit_Call(self, node: ast.Call) -> None:
        callee = _call_name(node.func)
        if callee:
            self._record_call(callee)
        self.generic_visit(node)


class ASTIndex:
    """AST 语法树索引 / AST syntax tree index.

    索引 Python 源码并回答「函数在哪、谁调用它、它调用了谁」这类结构性问题。
    Indexes Python source and answers structural questions such as where a
    function is defined, who calls it and what it calls.
    """

    def __init__(self) -> None:
        self.symbols: Dict[str, Symbol] = {}
        self._callers: Dict[str, List[str]] = {}   # callee -> callers
        self._callees: Dict[str, List[str]] = {}   # caller -> callees
        self.files: List[str] = []

    def _register(self, sym: Symbol) -> None:
        self.symbols[sym.name] = sym

    def index_file(self, path: str) -> dict:
        """索引单个文件 / Index a single file.

        对 .py 使用标准库 ast；其他语言走 tree-sitter 占位并降级返回提示。
        Uses stdlib ast for .py; other languages go through a tree-sitter
        placeholder and degrade to an informative message.
        """
        ext = os.path.splitext(path)[1].lower()
        if ext != ".py":
            return self._index_other(path)

        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            source = fh.read()
        try:
            tree = ast.parse(source, filename=path)
        except SyntaxError as exc:
            return {"file": path, "status": "syntax_error", "message": str(exc), "symbols": []}

        collector = _SymbolCollector(path, self)
        collector.visit(tree)
        if path not in self.files:
            self.files.append(path)
        return {
            "file": path,
            "status": "ok",
            "symbols": [s.name for s in collector.local_symbols],
        }

    def index_repo(self, root: str) -> List[dict]:
        """递归索引仓库中所有 .py 文件 / Recursively index all .py files under root."""
        results: List[dict] = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for fn in filenames:
                if fn.endswith(".py"):
                    results.append(self.index_file(os.path.join(dirpath, fn)))
        return results

    def get_function(self, name: str) -> Optional[dict]:
        """按名称取函数/类符号字典 / Get a function/class symbol as a dict."""
        sym = self.symbols.get(name)
        return sym.to_dict() if sym is not None else None

    def get_callers(self, name: str) -> List[str]:
        """返回调用 ``name`` 的函数名列表 / Return names of functions calling ``name``."""
        return list(self._callers.get(name, []))

    def get_callees(self, name: str) -> List[str]:
        """返回 ``name`` 调用的函数名列表 / Return names of functions called by ``name``."""
        return list(self._callees.get(name, []))

    def _index_other(self, path: str) -> dict:
        """非 Python 语言的占位接口 / Placeholder hook for non-Python languages.

        真实项目可在此按需 ``import tree_sitter`` 并接入对应 language grammar，
        未安装依赖时保持降级。In a real project, import tree_sitter here on demand
        with the proper grammar; degrade gracefully when the dependency is absent.
        """
        try:  # 可选依赖：按需探测 / optional dependency: probe on demand
            import tree_sitter  # noqa: F401
            return {
                "file": path,
                "status": "tree_sitter_ready",
                "message": "tree-sitter 可用，需接入对应语言语法 / tree-sitter available; wire a grammar",
            }
        except ImportError:
            return {
                "file": path,
                "status": "unsupported",
                "message": "仅 .py 走标准库 ast；安装 tree-sitter 可扩展其他语言 "
                           "/ only .py via stdlib ast; install tree-sitter for other languages",
            }


if __name__ == "__main__":
    sample = '''def helper(x):
    return x + 1

def login(user, retry=3):
    ok = helper(retry)
    return ok
'''
    import tempfile

    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tmp:
        tmp.write(sample)
        tmp_path = tmp.name
    idx = ASTIndex()
    idx.index_file(tmp_path)
    print(idx.get_function("login"))
    print("callers of helper:", idx.get_callers("helper"))
    print("callees of login:", idx.get_callees("login"))
    os.unlink(tmp_path)
