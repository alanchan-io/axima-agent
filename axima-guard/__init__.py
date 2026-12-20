# -*- coding: utf-8 -*-
"""Axima Guard — 隔离、安全与容错层 / isolation, safety & fault tolerance.

导出 Shadow Git 检查点、权限分级沙盒与模糊容错修补三大接口。
Exposes Shadow Git checkpoints, permission-tiered sandbox and fuzzy patching.
"""
from .shadow_git import ShadowGit
from .permissions import PermissionGuard, READ_ONLY, SAFE_WRITE, HIGH_RISK
from .fuzzy_patch import FuzzyPatcher
from .confirm import ConfirmManager, ALLOW_ONCE, DENY, ALWAYS

__all__ = [
    "ShadowGit",
    "PermissionGuard",
    "FuzzyPatcher",
    "ConfirmManager",
    "ALLOW_ONCE",
    "DENY",
    "ALWAYS",
    "READ_ONLY",
    "SAFE_WRITE",
    "HIGH_RISK",
]
