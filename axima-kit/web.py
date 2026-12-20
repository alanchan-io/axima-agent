# -*- coding: utf-8 -*-
"""上网能力 / Web access tools

让 Agent 有上网能力：网页抓取、网络搜索、API 调用。
带安全控制：域名白名单/黑名单、超时、内容蒸馏（避免烧光上下文）。

Give the agent web access: fetch, search, API calls, with domain allow/deny
lists, timeouts, and content distillation to avoid burning context.
"""
import html
import ipaddress
import json
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict, List, Optional

# 默认黑名单：本地/内网地址，防止 SSRF / default denylist for SSRF protection
DEFAULT_DENY_HOSTS = ["localhost", "127.0.0.1", "0.0.0.0", "::1", "169.254.169.254"]
DEFAULT_DENY_PREFIXES = ["192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19."]


def _host_of(url: str) -> str:
    try:
        return urllib.parse.urlparse(url).hostname or ""
    except Exception:
        return ""


def _is_private_ip(host: str) -> bool:
    """判断主机是否解析到私网/回环/链路本地地址（防 SSRF 绕过）。
    Check whether a host resolves to a private/loopback/link-local address.
    """
    # 归一化：去尾点、处理十进制/十六进制/八进制 IP、IPv6 映射
    candidates = [host.rstrip(".")]
    try:
        if host.rstrip(".").isdigit():
            candidates.append(str(ipaddress.IPv4Address(int(host.rstrip(".")))))
        if host.lower().startswith("0x"):
            candidates.append(str(ipaddress.IPv4Address(int(host, 16))))
        if re.fullmatch(r'[0-7.]+', host):
            candidates.append(str(ipaddress.IPv4Address(int(host.replace(".", ""), 8))))
    except Exception:
        pass
    # 短写 IP (127.1) / IPv4-mapped IPv6
    parts = host.split(":")[-1].rstrip(".")
    if re.fullmatch(r'\d+(\.\d+){1,3}', parts):
        candidates.append(parts)
    ips = set()
    for c in candidates:
        try:
            ips.add(ipaddress.ip_address(c))
        except ValueError:
            try:
                for info in socket.getaddrinfo(c, None):
                    ips.add(ipaddress.ip_address(info[4][0]))
            except Exception:
                pass
    for ip in ips:
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return True
    return False


def is_allowed(url: str, allow_hosts: Optional[List[str]] = None,
               deny_hosts: Optional[List[str]] = None) -> tuple:
    """检查 URL 是否允许访问（含 SSRF 绕过防护）。
    Check whether a URL is allowed, with SSRF-bypass protection.
    """
    host = _host_of(url).lower()
    if not host:
        return False, "invalid URL"
    deny = list(DEFAULT_DENY_HOSTS) + (deny_hosts or [])
    if host in deny or host.rstrip(".") in deny:
        return False, "blocked host (SSRF protection): " + host
    # 私网/回环/元数据地址（含各种编码绕过）/ private, loopback, metadata
    if _is_private_ip(host):
        return False, "blocked private/loopback address (SSRF protection): " + host
    if allow_hosts and host not in allow_hosts and host.rstrip(".") not in allow_hosts:
        return False, "host not in allowlist: " + host
    return True, ""


def _distill(text: str, max_chars: int) -> str:
    """内容蒸馏：去脚本/样式，压缩空白 / Distill HTML to text"""
    text = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = html.unescape(text)
    text = re.sub(r'\s+', ' ', text).strip()
    if len(text) > max_chars:
        text = text[:max_chars] + "\n[... truncated %d chars ...]" % (len(text) - max_chars)
    return text


def fetch(url: str, max_chars: int = 4000, timeout: int = 15,
          allow_hosts: Optional[List[str]] = None,
          deny_hosts: Optional[List[str]] = None,
          opener=None) -> Dict:
    """抓取网页并蒸馏为文本 / Fetch a web page and distill to text"""
    ok, reason = is_allowed(url, allow_hosts, deny_hosts)
    if not ok:
        return {"ok": False, "data": "", "error": reason}
    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Axima-Agent/1.0",
            "Accept": "text/html,application/json,text/plain,*/*",
        })
        op = opener or urllib.request.urlopen
        with op(req, timeout=timeout) as resp:
            raw = resp.read(200000).decode("utf-8", errors="ignore")
            content_type = resp.headers.get("Content-Type", "")
        if "json" in content_type:
            data = raw[:max_chars]
        else:
            data = _distill(raw, max_chars)
        return {"ok": True, "data": data, "error": None}
    except Exception as e:
        return {"ok": False, "data": "", "error": str(e)[:200]}


def api_call(url: str, method: str = "GET", headers: Optional[Dict] = None,
             body: Optional[Dict] = None, timeout: int = 15,
             allow_hosts: Optional[List[str]] = None,
             opener=None) -> Dict:
    """调用 REST API / Call a REST API"""
    ok, reason = is_allowed(url, allow_hosts)
    if not ok:
        return {"ok": False, "data": "", "error": reason}
    try:
        data = json.dumps(body).encode() if body is not None else None
        hdrs = {"Content-Type": "application/json", "User-Agent": "Axima-Agent/1.0"}
        hdrs.update(headers or {})
        req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
        op = opener or urllib.request.urlopen
        with op(req, timeout=timeout) as resp:
            result = resp.read(100000).decode("utf-8", errors="ignore")
        return {"ok": True, "data": result[:8000], "error": None}
    except Exception as e:
        return {"ok": False, "data": "", "error": str(e)[:200]}


def search(query: str, backend: str = "duckduckgo", timeout: int = 15,
           opener=None) -> Dict:
    """网络搜索（轻量，无需 API key）/ Web search (lightweight, no API key)

    用 DuckDuckGo HTML 端点；结果蒸馏为文本。
    Use DuckDuckGo HTML endpoint; distill results to text.
    """
    if backend == "duckduckgo":
        url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Axima-Agent/1.0"})
            op = opener or urllib.request.urlopen
            with op(req, timeout=timeout) as resp:
                raw = resp.read(200000).decode("utf-8", errors="ignore")
            # 提取结果标题与摘要 / extract result titles and snippets
            titles = re.findall(r'class="result__a"[^>]*>(.*?)</a>', raw, re.DOTALL)
            snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', raw, re.DOTALL)
            lines = []
            for i in range(min(5, len(titles))):
                t = _distill(titles[i], 150)
                s = _distill(snippets[i], 250) if i < len(snippets) else ""
                lines.append("%d. %s\n   %s" % (i + 1, t, s))
            return {"ok": True, "data": "\n".join(lines) or "no results", "error": None}
        except Exception as e:
            return {"ok": False, "data": "", "error": str(e)[:200]}
    return {"ok": False, "data": "", "error": "unknown search backend: " + backend}


if __name__ == "__main__":
    print("SSRF test:", is_allowed("http://localhost:8080/admin"))
    print("Allowed test:", is_allowed("https://example.com"))
