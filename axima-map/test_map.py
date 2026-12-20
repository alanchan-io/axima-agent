# -*- coding: utf-8 -*-
"""Axima Map 统一测试入口 / Unified test entry for Axima Map.

运行 / run: ``python test_map.py``
覆盖四个模块：AST 索引、仓库地图、混合检索、LSP 桥接降级。
Covers all four modules: AST index, repo map, hybrid search, LSP degradation.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ast_index import ASTIndex
from repo_map import RepoMap
from hybrid_search import HybridSearch
from lsp_bridge import LSPBridge, LSPResult


class TestASTIndex(unittest.TestCase):
    """AST 语法树索引测试 / AST index tests."""

    SAMPLE = '''def helper(x):
    return x + 1

def login(user, retry=3):
    ok = helper(retry)
    return ok

class Session:
    def close(self):
        return helper(0)
'''

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmpdir.name, "sample.py")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(self.SAMPLE)
        self.idx = ASTIndex()
        self.idx.index_file(self.path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_function_signature_and_params(self):
        fn = self.idx.get_function("login")
        self.assertIsNotNone(fn)
        self.assertEqual(fn["signature"], "def login(user, retry=3)")
        self.assertEqual(fn["params"], ["user", "retry"])
        self.assertEqual(fn["lineno"], 4)

    def test_call_relations(self):
        self.assertIn("helper", self.idx.get_callees("login"))
        self.assertIn("login", self.idx.get_callers("helper"))
        self.assertIn("helper", self.idx.get_function("login")["calls"])

    def test_class_and_method(self):
        cls = self.idx.get_function("Session")
        self.assertIsNotNone(cls)
        self.assertEqual(cls["kind"], "class")
        self.assertIn("close", self.idx.symbols)

    def test_unsupported_ext_degrades(self):
        res = self.idx.index_file("some.js")
        self.assertIn(res["status"], ("unsupported", "tree_sitter_ready"))

    def test_index_repo(self):
        results = self.idx.index_repo(self.tmpdir.name)
        self.assertTrue(any(r["status"] == "ok" for r in results))


class TestRepoMap(unittest.TestCase):
    """仓库地图与依赖权重测试 / Repo map tests."""

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        root = self.tmpdir.name
        files = {
            "auth.py": "from utils import helper\n\ndef login(user):\n    helper(user)\n",
            "utils.py": "def helper(x):\n    return x\n",
            "report.py": "def render(data):\n    return str(data)\n",
            "billing.py": "from utils import helper\n\ndef charge():\n    helper(1)\n",
        }
        for name, content in files.items():
            with open(os.path.join(root, name), "w", encoding="utf-8") as fh:
                fh.write(content)
        self.rm = RepoMap().build(root)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_import_graph(self):
        self.assertIn("utils.py", self.rm.nodes["auth.py"].imports)
        self.assertIn("utils.py", self.rm.nodes["billing.py"].imports)

    def test_pagerank_prefers_imported_file(self):
        self.assertGreater(self.rm._pagerank_cache["utils.py"],
                           self.rm._pagerank_cache["report.py"])

    def test_top_files(self):
        top = self.rm.top_files("login helper", k=2)
        self.assertEqual(top[0], "auth.py")
        self.assertIn("utils.py", top)

    def test_empty_query_zero_score(self):
        self.assertEqual(self.rm.relevance_score("auth.py", ""), 0.0)


class TestHybridSearch(unittest.TestCase):
    """混合检索测试 / Hybrid search tests."""

    DOCS = [
        "def login(user, password): retry authentication up to 3 times on failure",
        "def render_report(data): format a table and return html",
        "def logout(session): clear the session cookie and redirect",
        "class DatabasePool: manage connections and retries",
    ]

    def setUp(self):
        self.hs = HybridSearch().index(self.DOCS)

    def test_search_ranking(self):
        results = self.hs.search("login retry", top_k=4, alpha=0.6)
        self.assertEqual(results[0][0], 0)  # 最相关文档排第一 / most relevant doc first

    def test_alpha_extremes(self):
        self.assertEqual(self.hs.search("login retry", top_k=2, alpha=1.0)[0][0], 0)
        self.assertEqual(self.hs.search("login retry", top_k=2, alpha=0.0)[0][0], 0)

    def test_empty_index(self):
        self.assertEqual(HybridSearch().search("anything"), [])

    def test_top_k_respected(self):
        self.assertEqual(len(self.hs.search("login", top_k=2)), 2)


class TestLSPBridge(unittest.TestCase):
    """LSP 桥接降级测试 / LSP bridge degradation tests."""

    def setUp(self):
        self.bridge = LSPBridge()  # 无 server，走降级路径 / no server -> degraded path

    def test_goto_definition_degrades(self):
        res = self.bridge.goto_definition("a.py", 0, 0)
        self.assertIsInstance(res, LSPResult)
        self.assertEqual(res.status, "unavailable")

    def test_find_references_degrades(self):
        self.assertEqual(self.bridge.find_references("login").status, "unavailable")

    def test_diagnostics_degrades(self):
        self.assertEqual(self.bridge.diagnostics("a.py").status, "unavailable")

    def test_to_dict(self):
        self.assertEqual(self.bridge.diagnostics("a.py").to_dict()["status"], "unavailable")


if __name__ == "__main__":
    unittest.main(verbosity=2)
