# -*- coding: utf-8 -*-
"""Token 计数与预算 / Token counting and budgeting

提供中英混合文本的 token 估算，以及基于 token 数的压缩判断与预算检查。
Provide token estimation for mixed Chinese/English text, plus token-based
compression checks and budget reporting.

用于替代"按字符数阈值"判断压缩：中文字符信息密度高，字符数会低估 token 占用。
Replaces naive character-count thresholds: Chinese characters are information-dense,
so character counts underestimate actual token usage.

纯标准库，零依赖。/ Pure standard library, zero dependencies.

估算规则 / Estimation rules:
  - 一个中日韩（CJK）字符约 1.5 token / one CJK character ≈ 1.5 tokens
  - 其余（英文/数字/标点）每 4 字符约 1 token / other chars ≈ 1 token per 4 chars
"""
import math
import unicodedata


def _is_cjk(ch):
    """判断单字符是否为中日韩文字 / Whether a character is CJK."""
    code = ord(ch)
    return (
        0x4E00 <= code <= 0x9FFF    # CJK 统一汉字 / Unified Ideographs
        or 0x3400 <= code <= 0x4DBF  # 扩展 A / Extension A
        or 0x20000 <= code <= 0x2FA1F  # 扩展 B-F / Extensions B-F
        or 0xF900 <= code <= 0xFAFF  # 兼容汉字 / Compatibility Ideographs
        or 0x3040 <= code <= 0x30FF  # 日文假名 / Kana
        or 0xAC00 <= code <= 0xD7AF  # 韩文 / Hangul
    )


def estimate_tokens(text):
    """估算文本的 token 数 / Estimate the token count of a text.

    中英混合：CJK 按 1.5，其它字符按 1/4，向上取整。
    Mixed text: CJK counts 1.5, other characters 1/4, rounded up.
    """
    if not text:
        return 0
    if not isinstance(text, str):
        text = str(text)
    total = 0.0
    for ch in text:
        if _is_cjk(ch):
            total += 1.5
        elif unicodedata.category(ch).startswith("C"):
            # 控制字符不计 / control characters don't count
            continue
        else:
            total += 0.25
    return int(math.ceil(total))


def count_message_tokens(messages):
    """统计消息列表所有 content 的 token 总数 / Sum tokens across message contents."""
    if not messages:
        return 0
    return sum(estimate_tokens(m.get("content", "")) for m in messages)


class TokenBudget:
    """Token 预算工具 / Token budget helper.

    支持检查是否超预算、是否该压缩，以及生成统计报告。
    Supports over-budget checks, compression decisions and statistics reports.
    """

    def check(self, messages, max_tokens):
        """是否在预算内（含） / Whether the messages fit within the budget (inclusive)."""
        return count_message_tokens(messages) <= max_tokens

    def should_compress(self, messages, threshold):
        """是否超过阈值、应当压缩 / Whether the token count exceeds the threshold."""
        return count_message_tokens(messages) > threshold

    def report(self, messages):
        """生成统计报告字典 / Return a statistics report dict.

        字段 / fields: tokens, characters, messages, by_role
        """
        tokens = count_message_tokens(messages)
        characters = sum(len(m.get("content", "")) for m in messages or [])
        by_role = {}
        for m in messages or []:
            role = m.get("role", "unknown")
            by_role[role] = by_role.get(role, 0) + estimate_tokens(m.get("content", ""))
        return {
            "tokens": tokens,
            "characters": characters,
            "messages": len(messages or []),
            "by_role": by_role,
        }


if __name__ == "__main__":
    samples = ["你好世界", "hello world", "你好 hello 世界"]
    for s in samples:
        print("%-20s -> %d tokens" % (s, estimate_tokens(s)))
