# -*- coding: utf-8 -*-
"""模糊容错匹配 / Fuzzy patch matching

当 Agent 给出的 search 块与原文只差空白、换行或缩排时，仍应能定位并替换。
本模块用 ``difflib.SequenceMatcher`` 对「规范化空白后」的文本做相似度对齐，
只有在唯一匹配时才替换；出现多个候选时返回明确的歧义错误。

A fuzzy patcher that locates and replaces a block even when the search text
differs from the source only in whitespace, line breaks or indentation. It
uses ``difflib.SequenceMatcher`` on whitespace-normalized text and replaces
only on a unique match, returning an explicit ambiguity error otherwise.
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Any, Dict, Tuple


class FuzzyPatcher:
    """模糊修补器 / Fuzzy patcher.

    ``apply`` 返回 ``(new_text, match_info)``。匹配不到或有歧义时 ``new_text``
    保持原文不变，``match_info['ok']`` 为 False 并带 ``error`` / ``message``。

    ``apply`` returns ``(new_text, match_info)``. On failure ``new_text`` is
    the original text and ``match_info['ok']`` is False with error details.
    """

    @staticmethod
    def _normalize(text: str) -> str:
        """规范化空白：去行首尾、压缩行内空白、统一换行 / Normalize whitespace."""
        lines = [re.sub(r"\s+", " ", line.strip()) for line in text.splitlines()]
        return "\n".join(lines)

    def apply(self, original: str, search: str, replace: str,
              threshold: float = 0.85) -> Tuple[str, Dict[str, Any]]:
        """以模糊容错方式替换 search → replace / Replace with fuzzy tolerance.

        流程：先试精确匹配（唯一则直接替换）；否则对原文所有等长连续行窗口
        计算规范化后的相似度，唯一达到 ``threshold`` 的窗口才替换。

        First try exact match; otherwise slide an equal-length window over the
        source, score normalized similarity, and replace only on a unique hit.
        """
        info: Dict[str, Any] = {
            "ok": False,
            "method": "",
            "score": 0.0,
            "start_line": -1,
            "end_line": -1,
            "candidates": 0,
            "error": "",
            "message": "",
        }

        if not search:
            info["error"] = "empty_search"
            info["message"] = "search 为空 / empty search block"
            return original, info

        original_lines = original.splitlines(keepends=True)
        search_lines = search.splitlines()
        n = len(search_lines)
        if n == 0 or n > len(original_lines):
            info["error"] = "not_found"
            info["message"] = "search 块比原文长 / search block longer than source"
            return original, info

        # 1) 精确匹配：连续 n 行的「行内容」与 search_lines 完全相同
        #    Exact match: n consecutive lines equal search_lines
        exact = [
            i for i in range(0, len(original_lines) - n + 1)
            if [ln.rstrip("\r\n") for ln in original_lines[i:i + n]] == search_lines
        ]
        if exact:
            info["candidates"] = len(exact)
            if len(exact) > 1:
                info["error"] = "ambiguous"
                info["message"] = (
                    "精确匹配到 %d 处，存在歧义 / exact match is ambiguous (%d locations)"
                    % (len(exact), len(exact))
                )
                return original, info
            i = exact[0]
            info.update(ok=True, method="exact", score=1.0,
                        start_line=i, end_line=i + n,
                        message="精确匹配 / exact match")
            return self._replace(original_lines, i, n, replace), info

        # 2) 模糊匹配：对所有等长窗口做相似度对齐
        #    Fuzzy match: score every equal-length window
        norm_search = self._normalize(search)
        candidates = []
        for i in range(0, len(original_lines) - n + 1):
            window_text = "".join(original_lines[i:i + n])
            score = SequenceMatcher(None, norm_search, self._normalize(window_text)).ratio()
            if score >= threshold:
                candidates.append((i, score))

        info["candidates"] = len(candidates)
        if not candidates:
            best = 0.0
            if original_lines:
                best = max(
                    SequenceMatcher(
                        None, norm_search,
                        self._normalize("".join(original_lines[i:i + n]))
                    ).ratio()
                    for i in range(0, len(original_lines) - n + 1)
                )
            info["error"] = "not_found"
            info["score"] = best
            info["message"] = (
                "未找到匹配（最高相似度 %.3f < 阈值 %.3f）/ no match "
                "(best %.3f < threshold %.3f)" % (best, threshold, best, threshold)
            )
            return original, info

        if len(candidates) > 1:
            detail = ", ".join("行%s(%.3f)" % (i + 1, s) for i, s in candidates)
            info["error"] = "ambiguous"
            info["score"] = max(s for _, s in candidates)
            info["message"] = (
                "模糊匹配到 %d 处，存在歧义 / fuzzy match is ambiguous (%d): %s"
                % (len(candidates), len(candidates), detail)
            )
            return original, info

        i, score = candidates[0]
        info.update(ok=True, method="fuzzy", score=score,
                    start_line=i, end_line=i + n,
                    message="模糊匹配成功 / fuzzy match (score=%.3f)" % score)
        return self._replace(original_lines, i, n, replace), info

    @staticmethod
    def _replace(original_lines, start: int, count: int, replace: str) -> str:
        """执行替换；保留窗口末行换行以避免行粘连 / Perform replacement."""
        before = "".join(original_lines[:start])
        after = "".join(original_lines[start + count:])
        last = original_lines[start + count - 1] if start + count - 1 < len(original_lines) else ""
        replacement = replace
        if last.endswith("\n") and replace and not replace.endswith("\n"):
            replacement = replace + "\n"
        return before + replacement + after


if __name__ == "__main__":
    fp = FuzzyPatcher()
    original = "def foo():\n    x = 1\n    return x\n"
    search = "def foo():\n  x=1\n  return   x\n"   # 缩进/空白不同
    replace = "def foo():\n    x = 99\n    return x\n"
    new, info = fp.apply(original, search, replace)
    print("fuzzy:", info)
    print(repr(new))

    ambiguous = "item = 1\nitem = 1\n"
    new2, info2 = fp.apply(ambiguous, "item = 1", "item = 2")
    print("ambiguous:", info2)
    print("unchanged:", new2 == ambiguous)
