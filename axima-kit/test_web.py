# -*- coding: utf-8 -*-
"""web 工具测试 / Web tool tests"""
import io
import unittest

import web
from registry import ToolRegistry


class FakeResponse:
    def __init__(self, body, headers=None):
        self._body = body.encode()
        self.headers = headers or {"Content-Type": "text/html"}
    def read(self, n=-1):
        return self._body
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


class TestWeb(unittest.TestCase):
    def test_ssrf_blocked(self):
        ok, reason = web.is_allowed("http://localhost:8080/admin")
        self.assertFalse(ok)
        self.assertIn("SSRF", reason)
        ok2, _ = web.is_allowed("http://192.168.1.1/admin")
        self.assertFalse(ok2)

    def test_allowlist(self):
        ok, _ = web.is_allowed("https://example.com", allow_hosts=["example.com"])
        self.assertTrue(ok)
        ok2, _ = web.is_allowed("https://evil.com", allow_hosts=["example.com"])
        self.assertFalse(ok2)

    def test_fetch_distill(self):
        # 注入 opener / inject opener
        html = "<html><script>bad()</script><body>Hello <b>World</b></body></html>"
        opener = lambda req, timeout: FakeResponse(html)
        r = web.fetch("https://example.com", opener=opener)
        self.assertTrue(r["ok"])
        self.assertIn("Hello", r["data"])
        self.assertIn("World", r["data"])
        self.assertNotIn("bad()", r["data"])  # 脚本被去掉

    def test_fetch_truncate(self):
        opener = lambda req, timeout: FakeResponse("x" * 1000)
        r = web.fetch("https://example.com", max_chars=100, opener=opener)
        self.assertIn("truncated", r["data"])

    def test_api_call(self):
        opener = lambda req, timeout: FakeResponse('{"ok":true}',
                                                    {"Content-Type": "application/json"})
        r = web.api_call("https://api.example.com/x", opener=opener)
        self.assertTrue(r["ok"])
        self.assertIn("ok", r["data"])

    def test_search(self):
        html = ('<a class="result__a">Result One</a>'
                '<a class="result__snippet">Snippet one</a>')
        opener = lambda req, timeout: FakeResponse(html)
        r = web.search("test query", opener=opener)
        self.assertTrue(r["ok"])
        self.assertIn("Result One", r["data"])


class TestRegistryWithWeb(unittest.TestCase):
    def test_register_web_tools(self):
        reg = ToolRegistry()
        reg.register("web_fetch", web.fetch, {"name": "web_fetch", "description": "抓取网页"})
        reg.register("web_search", web.search, {"name": "web_search", "description": "网络搜索"})
        names = reg.list_tools()
        self.assertTrue(any(t["name"] == "web_fetch" for t in names))
        self.assertTrue(any(t["name"] == "web_search" for t in names))


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.loadTestsFromModule(__import__("__main__"))
    import sys
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if result.wasSuccessful():
        print("\n[PASS] axima-kit web tests passed")
    else:
        sys.exit(1)
