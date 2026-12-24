# -*- coding: utf-8 -*-
"""会话格式版本化与迁移 / Session format versioning & migration

对标 DSH 的 SESSION_FORMAT_VERSION 单一真源 + 相邻迁移。
保证旧会话在新版本 Axima 中仍可读，数据格式演进有兼容性保障。
Single source of truth for format version + adjacent migrations (V1 -> V2).

迁移规则 / Migrations:
  V1 (无版本 / legacy): 原始格式，无 format_version 字段，meta 可能缺字段
  V2 (当前): 增加 format_version=2，统一 meta 结构（workspace/agent/model），
             消息补 turn 字段，增加 migrated_from 溯源
"""
import time

# 单一真源 / single source of truth
SESSION_FORMAT_VERSION = 2
RELEASED_VERSION = 2
EVIDENCE_TAG = "axima-v2"


def current_version():
    return SESSION_FORMAT_VERSION


def detect_version(data):
    """检测会话数据版本 / Detect the version of a session payload."""
    if not isinstance(data, dict):
        return 0
    v = data.get("format_version")
    if isinstance(v, int):
        return v
    return 1  # 旧格式（无版本字段）/ legacy (no version field)


def _migrate_v1_to_v2(data):
    """V1 → V2：补版本、统一 meta、消息补 turn。"""
    out = dict(data)
    out["format_version"] = 2
    meta = dict(out.get("meta") or {})
    # 从顶层字段补全 meta（旧格式把 agent/project 放顶层）
    meta.setdefault("agent", out.get("agent", ""))
    meta.setdefault("workspace", out.get("project", "default"))
    meta.setdefault("model", meta.get("model", ""))
    out["meta"] = meta
    # 消息补 turn 字段 / add turn to messages
    msgs = []
    for i, m in enumerate(out.get("messages") or []):
        m = dict(m)
        if "turn" not in m:
            m["turn"] = i
        msgs.append(m)
    out["messages"] = msgs
    out["migrated_from"] = 1
    out["migrated_at"] = time.time()
    return out


_MIGRATIONS = {1: _migrate_v1_to_v2}


def migrate(data):
    """把任意版本会话迁移到当前版本 / Migrate a session to the current version.

    返回 (迁移后的数据, 是否发生迁移)。无法迁移时返回 (原数据, False)。
    """
    if not isinstance(data, dict):
        return data, False
    v = detect_version(data)
    if v == SESSION_FORMAT_VERSION:
        return data, False
    out = data
    changed = False
    while detect_version(out) < SESSION_FORMAT_VERSION:
        step = _MIGRATIONS.get(detect_version(out))
        if not step:
            break
        out = step(out)
        changed = True
    return out, changed


def wrap(data):
    """保存前包装：写入当前版本 / Wrap before saving with the current version."""
    out = dict(data)
    out["format_version"] = SESSION_FORMAT_VERSION
    out.setdefault("evidence_tag", EVIDENCE_TAG)
    return out


if __name__ == "__main__":
    # 自检
    legacy = {"name": "old", "agent": "coding", "project": "default",
              "messages": [{"role": "user", "content": "hi"}]}
    assert detect_version(legacy) == 1
    migrated, changed = migrate(legacy)
    assert changed and migrated["format_version"] == 2
    assert migrated["meta"]["workspace"] == "default"
    assert migrated["messages"][0]["turn"] == 0
    assert migrated["migrated_from"] == 1
    # 当前版本无需迁移
    again, changed2 = migrate(migrated)
    assert not changed2
    # wrap
    wrapped = wrap({"name": "new"})
    assert wrapped["format_version"] == 2 and wrapped["evidence_tag"] == EVIDENCE_TAG
    print("[OK] 会话格式版本化与迁移 V1→V2 全部自检通过")
