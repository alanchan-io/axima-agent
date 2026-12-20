# -*- coding: utf-8 -*-
"""对话回溯与分支 / Conversation rewind and branching

提供 Conversation 类，以“轮（turn）”为单位管理消息列表，支持撤销、重生成、
编辑与分叉。轮 = 一条真实用户消息 + 其后跟随的 assistant/tool 消息。

Provide a Conversation class that manages messages by turns and supports
undo, regenerate, edit and branch operations. A turn is one real user
message followed by its assistant/tool messages.
"""
import copy

# 内部 user 消息前缀：工具结果、降级提示等，不算新一轮。
# Internal user-message prefixes (tool results, fallback prompts) do not
# start a new turn.
_INTERNAL_PREFIXES = ("[工具结果", "[Tool result]", "请不要调用任何工具")


class Conversation:
    """按轮管理对话历史 / Manage conversation history by turns.

    消息以 dict 形式保存（role/content 及其他可选字段）。system 消息位于
    开头，不属于任何轮；每遇到一条真实 user 消息即开启新一轮。

    Messages are stored as dicts (role/content plus optional fields). The
    system message sits at the front and is not part of any turn; every real
    user message starts a new turn.
    """

    def __init__(self, system_prompt=None, messages=None):
        """初始化对话 / Initialize a conversation.

        Args:
            system_prompt: 可选系统提示词 / optional system prompt.
            messages: 可选初始消息列表（会被深拷贝）/ optional initial messages
                      (deep-copied).
        """
        self.messages = []
        if system_prompt is not None:
            self.messages.append({"role": "system", "content": system_prompt})
        if messages is not None:
            self.messages = copy.deepcopy(messages)
        self._regenerate_index = None

    # ---------- 轮边界 / Turn boundaries ----------

    @staticmethod
    def _is_turn_start(msg):
        """判断一条消息是否开启新一轮 / Whether a message starts a new turn."""
        if not isinstance(msg, dict) or msg.get("role") != "user":
            return False
        if msg.get("tool_result"):
            return False
        content = str(msg.get("content", "")).strip()
        return not any(content.startswith(p) for p in _INTERNAL_PREFIXES)

    def _turn_starts(self):
        """返回所有轮的起始消息索引 / Return start indexes of all turns."""
        return [i for i, m in enumerate(self.messages) if self._is_turn_start(m)]

    def turn_count(self):
        """返回轮数 / Return the number of turns."""
        return len(self._turn_starts())

    # ---------- 基本要求的方法 / Required API ----------

    def append(self, msg):
        """追加一条消息 / Append a message.

        追加 assistant 消息时会自动清除待重生成标记。
        Appending an assistant message clears any pending regenerate flag.
        """
        self.messages.append(copy.deepcopy(msg))
        if isinstance(msg, dict) and msg.get("role") == "assistant":
            self._regenerate_index = None
        return self

    def undo(self):
        """撤销最后一轮，返回被移除的消息 / Undo the last turn.

        若没有可撤销的轮，返回空列表。工具结果等内部消息会随所属轮一并移除。
        Returns an empty list when there is nothing to undo. Internal messages
        such as tool results are removed together with their owning turn.
        """
        starts = self._turn_starts()
        if not starts:
            return []
        last = starts[-1]
        removed = self.messages[last:]
        self.messages = self.messages[:last]
        self._regenerate_index = None
        return removed

    def regenerate(self):
        """标记最后一条 assistant 消息待重生成 / Mark last assistant for regeneration.

        返回被标记消息的索引；没有 assistant 消息时返回 None。标记保存在对象
        内部状态中，不会污染传给模型的消息内容。
        Returns the index of the marked message, or None. The flag is kept in
        internal state so message content passed to the model stays clean.
        """
        for i in range(len(self.messages) - 1, -1, -1):
            if self.messages[i].get("role") == "assistant":
                self._regenerate_index = i
                return i
        return None

    def is_regenerate_pending(self):
        """是否有待重生成的消息 / Whether a regeneration is pending."""
        return self._regenerate_index is not None

    @property
    def regenerate_index(self):
        """待重生成消息的索引（只读）/ Index pending regeneration (read-only)."""
        return self._regenerate_index

    def branch(self, from_index):
        """从指定消息索引分叉，返回新 Conversation / Branch at a message index.

        新对话保留 messages[:from_index] 的深拷贝（含 system），原对话不变。
        The new conversation keeps a deep copy of messages[:from_index]
        (including system); the original is unchanged.
        """
        if from_index < 0:
            from_index = max(0, len(self.messages) + from_index)
        new = Conversation()
        new.messages = copy.deepcopy(self.messages[:from_index])
        return new

    def branch_turn(self, turn_index):
        """按轮号分叉 / Branch by turn number.

        turn_index 为 0-based 轮号；结果保留该轮之前的消息（不含该轮）。
        turn_index is 0-based; messages before that turn are kept (exclusive).
        """
        starts = self._turn_starts()
        if turn_index < 0 or turn_index >= len(starts):
            return self.branch(len(self.messages))
        return self.branch(starts[turn_index])

    def edit(self, index, new_content):
        """编辑指定索引消息的 content / Edit content of a message by index.

        成功返回 True，索引越界返回 False。
        Returns True on success, False when the index is out of range.
        """
        if 0 <= index < len(self.messages) and isinstance(self.messages[index], dict):
            self.messages[index]["content"] = new_content
            return True
        return False

    def get_messages(self):
        """返回消息列表的深拷贝 / Return a deep copy of the message list."""
        return copy.deepcopy(self.messages)

    def set_messages(self, messages):
        """替换整个消息列表（压缩历史时使用）/ Replace all messages (used after compression)."""
        self.messages = copy.deepcopy(messages)
        self._regenerate_index = None
        return self

    def __len__(self):
        return len(self.messages)

    def __repr__(self):
        return "Conversation(turns=%d, messages=%d)" % (self.turn_count(), len(self.messages))
