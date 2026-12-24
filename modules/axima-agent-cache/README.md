<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>

# axima-agent-cache · LLM 响应缓存

确定性缓存 key、TTL 过期、内存与文件缓存，省掉重复查询的 token。

## 这是什么 / What is it

**中文**：`axima-agent-cache` 是 Axima 系列的 LLM 响应缓存模块。`make_key` 用排序后的 JSON + sha256 生成确定性 key（等价输入同一 key）；`MemoryCache` 与 `FileCache` 提供 TTL 过期缓存。只缓存 JSON 可序列化数据，**不用 pickle**——加载缓存不会执行代码。

**English**: `axima-agent-cache` is the LLM response cache of the Axima series. `make_key` builds deterministic keys via sorted JSON + sha256; `MemoryCache` and `FileCache` provide TTL expiry. Only JSON-serializable data is cached — **no pickle**, so loading never executes code.

## 如何使用 / How to use

**中文**：

```python
from cache import make_key, MemoryCache

key = make_key("gpt-4o", [{"role": "user", "content": "hi"}], temperature=0.5)
c = MemoryCache(ttl=300)
hit = c.get(key)
if hit is None:
    hit = call_llm(...)
    c.set(key, hit)
```

**English**: Build a key with `make_key()`, `get()` from a `MemoryCache` / `FileCache`, and `set()` on a miss.

## 单独使用 / Standalone use

**中文**：克隆本仓库即可使用，零第三方依赖。运行 `python test_cache.py` 验证。

**English**: Clone this repo; zero third-party dependencies. Run `python test_cache.py` to verify.

## 安全 / Safety

**中文**：缓存内容只写 JSON；`FileCache` 加载时校验结构，不反序列化任意对象，避免 pickle 类漏洞。

**English**: Cache content is JSON only; `FileCache` validates structure on load and never deserializes arbitrary objects, avoiding pickle-style vulnerabilities.

## 许可 / License

MIT © 2026 alanchan-io
