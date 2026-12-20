# -*- coding: utf-8 -*-
"""多模态消息结构 / Multimodal message structures

构造含图片/文件的消息结构（base64 data URL 或文件路径）。当前模型可能
不支持图片，但先把消息结构准备好，便于后续接入多模态模型。

Build message structures carrying images/files (base64 data URLs or file
paths). The current model may not support images, but the message structures
are prepared ahead of time for future multimodal models.
"""
import base64
import mimetypes
import os


def _encode(path, as_base64=True):
    """把路径编码为 data URL；文件缺失或 as_base64=False 时返回路径本身。

    Encode a path into a data URL; fall back to the raw path when the file is
    missing or as_base64 is False.
    """
    if not as_base64 or not os.path.isfile(path):
        return path
    mime = mimetypes.guess_type(path)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    return "data:%s;base64,%s" % (mime, data)


class MessageBuilder:
    """增量构造多模态消息 / Incrementally build a multimodal message."""

    def __init__(self, role="user"):
        self.role = role
        self.parts = []

    def add_text(self, text):
        """添加文本部分 / Add a text part."""
        self.parts.append({"type": "text", "text": text})
        return self

    def add_image(self, path, as_base64=True):
        """添加图片部分 / Add an image part."""
        self.parts.append({
            "type": "image_url",
            "image_url": {"url": _encode(path, as_base64)},
            "path": path,
        })
        return self

    def add_file(self, path, as_base64=True):
        """添加文件部分 / Add a file part."""
        self.parts.append({
            "type": "file",
            "file": {
                "filename": os.path.basename(path),
                "data": _encode(path, as_base64),
            },
            "path": path,
        })
        return self

    def build(self):
        """构建消息 dict / Build the message dict."""
        return {"role": self.role, "content": list(self.parts)}


def image_message(path, text=None, as_base64=True):
    """构造含图片的消息 / Build a message containing an image."""
    builder = MessageBuilder()
    if text:
        builder.add_text(text)
    builder.add_image(path, as_base64=as_base64)
    return builder.build()


def file_message(path, text=None, as_base64=True):
    """构造含文件的消息 / Build a message containing a file."""
    builder = MessageBuilder()
    if text:
        builder.add_text(text)
    builder.add_file(path, as_base64=as_base64)
    return builder.build()
