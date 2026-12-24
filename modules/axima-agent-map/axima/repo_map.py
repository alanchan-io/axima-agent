# -*- coding: utf-8 -*-
"""仓库地图与依赖权重 / Repository map and dependency weights

解析 import 关系建立文件依赖图，用简化 PageRank 给文件打「重要性」分，再结合
任务 query 的关键词，只挑出最相关的 k 个文件给 Agent 阅读。
Parse import relationships into a file dependency graph, score files with a
simplified PageRank, then combine with task-query keywords to select only the
top-k most relevant files for the agent to read.
"""
from __future__ import annotations

import ast
import os
import re
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Set

_TOKEN_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")


@dataclass
class FileNode:
    """仓库中一个 Python 文件的地图信息 / Map info for one Python file."""

    path: str
    imports: Set[str] = field(default_factory=set)   # 仓库内相对路径 / in-repo relative paths
    symbols: Set[str] = field(default_factory=set)   # 定义的函数/类 / defined functions & classes
    text: str = ""


def _module_name(rel: str) -> str:
    """相对路径转模块名 / Convert a relative path to a dotted module name."""
    parts = rel.replace("\\", "/").split("/")
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    else:
        parts[-1] = parts[-1][:-3]
    return ".".join(parts)


def _package_of(rel: str) -> str:
    """返回文件所在包名 / Return the package containing the file."""
    parts = rel.replace("\\", "/").split("/")
    if parts[-1].endswith(".py"):
        parts = parts[:-1]
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
    return ".".join(parts)


def _resolve(name: str, module_to_path: Dict[str, str]) -> str | None:
    """把模块名解析到仓库内文件路径 / Resolve a module name to an in-repo path."""
    if not name:
        return None
    if name in module_to_path:
        return module_to_path[name]
    prefix = name + "."
    matches = sorted(p for m, p in module_to_path.items() if m.startswith(prefix))
    return matches[0] if matches else None


def _import_targets(tree: ast.AST, rel: str, module_to_path: Dict[str, str]) -> Set[str]:
    """从 AST 提取该文件 import 的仓库内目标 / Extract in-repo import targets from the AST."""
    targets: Set[str] = set()
    pkg = _package_of(rel)

    def add(candidate: str) -> None:
        target = _resolve(candidate, module_to_path)
        if target and target != rel:
            targets.add(target)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            names = [n.name for n in node.names]
            if node.level:
                base = pkg.split(".") if pkg else []
                if node.level > 1:
                    base = base[: max(0, len(base) - (node.level - 1))]
                prefix = ".".join(base)
                if node.module:
                    add(".".join(x for x in (prefix, node.module) if x))
                for name in names:
                    add(".".join(x for x in (prefix, node.module, name) if x))
            else:
                if node.module:
                    add(node.module)
                for name in names:
                    add(".".join(x for x in (node.module, name) if x))
    return targets


class RepoMap:
    """仓库依赖地图 / Repository dependency map.

    build() 扫描仓库建立 import 图与 PageRank；relevance_score() 给单个文件打分；
    top_files() 按任务 query 返回最相关的 k 个文件。
    build() scans the repo to build an import graph and PageRank; relevance_score()
    scores a single file; top_files() returns the k most relevant files for a query.
    """

    def __init__(self, damping: float = 0.85, iterations: int = 20) -> None:
        self.damping = damping
        self.iterations = iterations
        self.root: str | None = None
        self.nodes: Dict[str, FileNode] = {}
        self._pagerank_cache: Dict[str, float] = {}

    def build(self, root: str) -> "RepoMap":
        """扫描 root 建立依赖图与权重 / Scan root to build the dependency graph and weights."""
        self.root = root
        self.nodes = {}

        pyfiles: List[tuple] = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for fn in filenames:
                if fn.endswith(".py"):
                    full = os.path.join(dirpath, fn)
                    rel = os.path.relpath(full, root).replace("\\", "/")
                    pyfiles.append((full, rel))

        module_to_path = {_module_name(rel): rel for _, rel in pyfiles}

        for full, rel in pyfiles:
            with open(full, "r", encoding="utf-8", errors="replace") as fh:
                source = fh.read()
            try:
                tree = ast.parse(source)
            except SyntaxError:
                tree = None

            imports: Set[str] = set()
            symbols: Set[str] = set()
            if tree is not None:
                imports = _import_targets(tree, rel, module_to_path)
                for n in ast.walk(tree):
                    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        symbols.add(n.name)
            self.nodes[rel] = FileNode(path=rel, imports=imports, symbols=symbols, text=source)

        self._pagerank_cache = self._pagerank()
        return self

    def _pagerank(self) -> Dict[str, float]:
        """简化 PageRank：被越多重要文件 import，分数越高 / Simplified PageRank."""
        nodes = list(self.nodes)
        n = len(nodes)
        if n == 0:
            return {}

        incoming: Dict[str, List[str]] = defaultdict(list)
        outdeg: Dict[str, int] = {}
        for src, node in self.nodes.items():
            outs = [t for t in node.imports if t in self.nodes]
            outdeg[src] = len(outs)
            for target in outs:
                incoming[target].append(src)

        pr = {node: 1.0 / n for node in nodes}
        for _ in range(self.iterations):
            new_pr: Dict[str, float] = {}
            for node in nodes:
                inbound = 0.0
                for src in incoming[node]:
                    if outdeg.get(src, 0) > 0:
                        inbound += pr[src] / outdeg[src]
                new_pr[node] = (1 - self.damping) / n + self.damping * inbound
            pr = new_pr
        return pr

    @staticmethod
    def _tokens(query: str) -> List[str]:
        """把 query 拆成小写词元 / Tokenize a query into lowercase tokens."""
        return [t.lower() for t in _TOKEN_RE.findall(query)]

    def relevance_score(self, path: str, task_query: str) -> float:
        """计算文件与任务的相关度 / Compute a file's relevance to the task query."""
        node = self.nodes.get(path)
        if node is None:
            return 0.0
        tokens = self._tokens(task_query)
        if not tokens:
            return 0.0

        haystack = (path + " " + " ".join(sorted(node.symbols)) + " " + node.text).lower()
        matches = sum(1 for t in tokens if t in haystack)
        text_score = matches / len(tokens)
        if text_score == 0.0:
            return 0.0

        max_pr = max(self._pagerank_cache.values()) if self._pagerank_cache else 0.0
        pr_norm = self._pagerank_cache.get(path, 0.0) / max_pr if max_pr else 0.0
        return text_score * (1.0 + 0.5 * pr_norm)

    def top_files(self, query: str, k: int = 5) -> List[str]:
        """返回与 query 最相关的 k 个文件路径 / Return the k most relevant file paths."""
        scored = [(self.relevance_score(p, query), p) for p in self.nodes]
        scored = [(s, p) for s, p in scored if s > 0.0]
        scored.sort(key=lambda item: (-item[0], item[1]))
        return [p for _, p in scored[:k]]


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as root:
        files = {
            "auth.py": "from utils import helper\n\ndef login(user):\n    helper(user)\n",
            "utils.py": "def helper(x):\n    return x\n",
            "report.py": "def render(data):\n    return str(data)\n",
        }
        for name, content in files.items():
            with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
                fh.write(content)
        rm = RepoMap().build(root)
        print("top files for 'login helper':", rm.top_files("login helper", k=2))
