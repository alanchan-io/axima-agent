# -*- coding: utf-8 -*-
"""统一模型调用层 / Unified model provider layer

封装本地 Ollama 与 OpenAI 兼容 API，提供统一调用接口。
Wrap local Ollama and OpenAI-compatible APIs behind a unified interface.

调用方只需传配置与消息，无需关心后端细节。
Callers pass config and messages without worrying about backend details.
"""
import json
import urllib.error
import urllib.request

import ollama

from config import get_model

# 最近一次 API 调用的推理内容（供 UI 展示思考过程 / for UI reasoning display）
LAST_REASONING = ""


def chat(cfg, messages, stream=True, think=False, num_predict=1024, temperature=0.3):
    """统一调用接口 / Unified chat interface

    返回完整文本。stream 参数保留兼容但由调用方处理显示。
    Returns the full text. The stream parameter is kept for compatibility;
    display streaming is handled by callers.
    """
    backend = cfg.get("backend", "ollama")
    if backend == "api":
        return chat_api(cfg, messages, num_predict, temperature)
    else:
        return chat_ollama(cfg, messages, think, num_predict, temperature=temperature)


def chat_ollama(cfg, messages, think=False, num_predict=1024, retries=1, temperature=0.3):
    """调用本地 Ollama，连接失败时自动重试。
    Call local Ollama, retrying once on connection failure.
    """
    import time
    last_error = None
    for attempt in range(retries + 1):
        try:
            resp = ollama.chat(
                model=get_model(cfg),
                messages=messages,
                think=think,
                options={"temperature": temperature, "num_predict": num_predict},
            )
            return resp["message"]["content"]
        except Exception as e:
            last_error = e
            if attempt < retries:
                # 连接失败时等待后重试 / wait and retry on connection failure
                time.sleep(2)
    return "[Ollama 错误 / Ollama error] " + str(last_error)


def chat_api(cfg, messages, num_predict=1024, temperature=0.3, retries=2):
    """调用 OpenAI 兼容 API，失败时自动重试 / Call an OpenAI-compatible API with retries.

    使用标准库 urllib，零额外依赖。429/限流与 5xx 采用更长退避，
    其它网络错误短等待，行为与 chat_ollama 的重试策略保持一致。
    Uses the standard library urllib, zero extra dependencies. Rate-limit (429)
    and 5xx responses get a longer backoff; other network errors wait briefly,
    mirroring chat_ollama's retry strategy.
    """
    import time

    base = cfg.get("api_base_url", "").rstrip("/")
    key = cfg.get("api_key", "")
    model = get_model(cfg)
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": num_predict,
    }
    # 推理模型（如 deepseek-v4.1-flash）默认把所有输出放 reasoning_content，
    # 导致 content 为空。禁用思考，让模型直接输出答案。
    # Reasoning models put output in reasoning_content by default, leaving
    # content empty. Disable thinking so the answer goes into content.
    # 思考程度（前端下拉）现真正生效：minimal→禁用；其它→reasoning_effort。
    # thinking_level now actually takes effect: minimal→disabled; others→reasoning_effort.
    level = cfg.get("thinking_level")
    # 若显式设置了 thinking_level 则以它为准；否则沿用 disable_thinking（默认禁用，避免空回复）。
    if level:
        if level == "minimal":
            payload["thinking"] = {"type": "disabled"}
        else:
            payload["reasoning_effort"] = level
    elif cfg.get("disable_thinking", True):
        payload["thinking"] = {"type": "disabled"}
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    last_error = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(
            base + "/chat/completions",
            data=data,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            msg = result["choices"][0]["message"]
            content = msg.get("content")
            # 记录推理内容供 UI 展示思考过程（不影响返回的主内容）
            global LAST_REASONING
            LAST_REASONING = msg.get("reasoning_content") or ""
            # 某些推理模型（如 deepseek-v4.1-flash）把内容放在 reasoning_content，
            # content 为空。降级提取，避免返回空回复。
            if not content:
                content = msg.get("reasoning_content") or ""
            if isinstance(content, list):
                content = "".join(
                    (b.get("text") or b.get("content") or "")
                    for b in content if isinstance(b, dict)
                )
            return content or ""
        except urllib.error.HTTPError as e:
            last_error = e
            # 限流/服务端错误加长退避 / longer backoff for rate limit & server errors
            if e.code in (429, 500, 502, 503, 504):
                retry_after = e.headers.get("Retry-After")
                try:
                    delay = min(60, float(retry_after)) if retry_after else min(30, 5 * (2 ** attempt))
                except (ValueError, TypeError):
                    delay = min(30, 5 * (2 ** attempt))
                if attempt < retries:
                    time.sleep(delay)
                    continue
            elif attempt < retries:
                time.sleep(2)
                continue
            break
        except Exception as e:
            last_error = e
            if attempt < retries:
                time.sleep(2)
    return "[API 错误 / API error] " + str(last_error)


def is_error_reply(text: str) -> bool:
    """检测回复是否为错误而非模型输出 / Detect error strings returned instead of model output"""
    return isinstance(text, str) and (
        text.startswith("[Ollama 错误") or text.startswith("[API 错误")
    )


def test_connection(cfg):
    """测试后端连接 / Test backend connectivity"""
    if cfg.get("backend") == "api":
        base = cfg.get("api_base_url", "").rstrip("/")
        try:
            req = urllib.request.Request(base + "/models",
                                         headers={"Authorization": "Bearer " + cfg.get("api_key", "")})
            with urllib.request.urlopen(req, timeout=15) as resp:
                return True, "API 可连接 / API reachable"
        except Exception as e:
            return False, str(e)
    else:
        try:
            ollama.list()
            return True, "Ollama 可连接 / Ollama reachable"
        except Exception as e:
            return False, str(e)
