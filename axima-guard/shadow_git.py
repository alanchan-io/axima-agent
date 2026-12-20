# -*- coding: utf-8 -*-
"""Shadow Git 检查点快照 / Shadow Git checkpoints

让 Agent 敢动工具又不炸专案：在专案根目录下建立一个隐藏的、独立的
Git 仓库（默认 ``.axima-shadow-git``），用 ``git --git-dir`` /
``--work-tree`` 操作它，因此完全不碰用户原本的 ``.git`` 提交历史。

每次 checkpoint 相当于一次 ``git add -A`` + ``git commit``；restore 则通过
``git reset --hard`` 精准还原工作树到指定检查点。

This module keeps an isolated, hidden Git repository inside the project so an
agent can create checkpoints, list them, diff against them and restore exactly,
without ever touching the user's real ``.git`` history.
"""
from __future__ import annotations

import os
import subprocess
from typing import Dict, List, Optional, Tuple

SHADOW_DIR_NAME = ".axima-shadow-git"


class ShadowGit:
    """影子 Git 检查点管理器 / Shadow Git checkpoint manager.

    所有命令都通过 ``--git-dir`` / ``--work-tree`` 指向隐藏仓库，
    与用户原有 Git 仓库相互隔离。
    All commands target the hidden repo via ``--git-dir`` / ``--work-tree``,
    fully isolated from the user's own repository.
    """

    def __init__(self) -> None:
        self.root: Optional[str] = None
        self.shadow_dir: Optional[str] = None

    # ------------------------------------------------------------------ #
    # 内部工具 / internal helpers
    # ------------------------------------------------------------------ #
    def _require_init(self) -> None:
        """确认已初始化 / Ensure the shadow repo has been initialized."""
        if not self.root or not self.shadow_dir or not os.path.isdir(self.shadow_dir):
            raise RuntimeError("ShadowGit 尚未初始化 / ShadowGit not initialized; call init() first")

    def _run(self, args: List[str]) -> subprocess.CompletedProcess:
        """在隐藏仓库上执行一条 git 命令 / Run a git command on the shadow repo."""
        self._require_init()
        cmd = ["git", "--git-dir", self.shadow_dir, "--work-tree", self.root, *args]
        return subprocess.run(
            cmd,
            cwd=self.root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    # ------------------------------------------------------------------ #
    # 公开 API / public API
    # ------------------------------------------------------------------ #
    def init(self, project_root: str) -> bool:
        """在专案根目录初始化隐藏 Git 仓库 / Initialize the hidden repo at project_root.

        - 若隐藏仓库已存在则直接复用，不破坏既有检查点。
        - 若用户对同一目录执行过 ``git init``，互不干扰。
        - 配置本地 user 身份，确保 commit 在无人值守环境也能成功。

        Returns True 表示初始化成功 / Returns True on success.
        """
        root = os.path.abspath(project_root)
        if not os.path.isdir(root):
            raise ValueError("专案根目录不存在 / project root does not exist: " + root)

        self.root = root
        self.shadow_dir = os.path.join(root, SHADOW_DIR_NAME)

        if not os.path.isdir(self.shadow_dir):
            # 用裸仓库，使隐藏目录本身就是 git-dir；再用 --work-tree 指向专案根目录。
            # Bare repo so the hidden dir itself is the git-dir, then point
            # --work-tree at the project root.
            proc = subprocess.run(
                ["git", "init", "--bare", self.shadow_dir],
                cwd=root,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            if proc.returncode != 0:
                raise RuntimeError("git init 失败 / git init failed: " + proc.stderr.strip())

            # 忽略隐藏仓库自身，避免 git add -A 把内部档案也提交进去。
            # Ignore the shadow dir itself so git add -A skips its internals.
            exclude_file = os.path.join(self.shadow_dir, "info", "exclude")
            with open(exclude_file, "a", encoding="utf-8") as f:
                f.write("\n" + SHADOW_DIR_NAME + "/\n")

        # 本地身份与换行符配置（仅作用于隐藏仓库）/
        # local identity & newline config (scoped to the shadow repo only)
        self._run(["config", "user.email", "axima-guard@local"])
        self._run(["config", "user.name", "Axima Guard"])
        self._run(["config", "core.safecrlf", "false"])
        self._run(["config", "core.autocrlf", "false"])
        self._run(["config", "core.quotepath", "false"])
        return True

    def checkpoint(self, label: str) -> str:
        """建立一个检查点快照 / Create a checkpoint snapshot.

        执行 ``git add -A`` + ``git commit``（``--allow-empty`` 保证每次都产生
        独立 commit）。返回检查点 id（完整 40 位 commit hash）。

        ``--allow-empty`` guarantees a unique commit even with no changes.
        Returns the full commit hash used as checkpoint id.
        """
        self._require_init()
        add = self._run(["add", "-A"])
        if add.returncode != 0:
            raise RuntimeError("git add 失败 / git add failed: " + add.stderr.strip())

        message = label or "checkpoint"
        commit = self._run(["commit", "--allow-empty", "-m", message])
        if commit.returncode != 0:
            raise RuntimeError("git commit 失败 / git commit failed: " + commit.stderr.strip())

        rev = self._run(["rev-parse", "HEAD"])
        if rev.returncode != 0:
            raise RuntimeError("读取检查点 id 失败 / failed to read checkpoint id: " + rev.stderr.strip())
        return rev.stdout.strip()

    def list_checkpoints(self) -> List[Dict[str, str]]:
        """列出所有检查点 / List all checkpoints.

        返回按时间排序的列表，每项含 ``id``（完整 hash）、``short``（短 hash）、
        ``label``（说明）与 ``time``（ISO 时间）。
        Returns dicts with ``id``, ``short``, ``label`` and ``time``.
        """
        self._require_init()
        proc = self._run([
            "log",
            "--format=%H%x1f%h%x1f%ad%x1f%s",
            "--date=iso-strict",
        ])
        if proc.returncode != 0:
            # 尚无提交 / no commits yet
            return []
        checkpoints: List[Dict[str, str]] = []
        for line in proc.stdout.splitlines():
            if not line.strip():
                continue
            parts = line.split("\x1f")
            if len(parts) < 4:
                continue
            checkpoints.append({
                "id": parts[0],
                "short": parts[1],
                "time": parts[2],
                "label": parts[3],
            })
        return checkpoints

    def restore(self, checkpoint_id: str) -> bool:
        """精准还原工作树到指定检查点 / Restore the working tree exactly to a checkpoint.

        先 ``git reset --hard`` 还原所有被跟踪档案，再用 ``git clean`` 删除
        该检查点之后新增的未跟踪档案（排除隐藏仓库本身与用户原本的 ``.git``）。

        ``reset --hard`` restores tracked files; ``git clean`` removes files that
        appeared after the checkpoint, excluding the shadow dir and the user's
        original ``.git``.
        """
        self._require_init()
        # 校验 id 存在 / verify the checkpoint exists
        verify = self._run(["rev-parse", "--verify", checkpoint_id + "^{commit}"])
        if verify.returncode != 0:
            raise ValueError("检查点不存在 / checkpoint not found: " + checkpoint_id)

        reset = self._run(["reset", "--hard", checkpoint_id])
        if reset.returncode != 0:
            raise RuntimeError("reset 失败 / git reset failed: " + reset.stderr.strip())

        clean = self._run([
            "clean", "-fd",
            "-e", SHADOW_DIR_NAME,
            "-e", ".git",
        ])
        if clean.returncode != 0:
            raise RuntimeError("clean 失败 / git clean failed: " + clean.stderr.strip())
        return True

    def diff(self, checkpoint_id: str = "") -> str:
        """查看当前工作树相对检查点的差异 / Diff current tree against a checkpoint.

        ``diff('')`` 表示相对最近一次检查点（HEAD）/ ``diff('')`` means HEAD.
        返回 unified diff 文本。
        Returns unified diff text.
        """
        self._require_init()
        target = checkpoint_id or "HEAD"
        verify = self._run(["rev-parse", "--verify", target + "^{commit}"])
        if verify.returncode != 0:
            raise ValueError("检查点不存在 / checkpoint not found: " + target)
        proc = self._run(["diff", target, "--"])
        if proc.returncode != 0:
            raise RuntimeError("git diff 失败 / git diff failed: " + proc.stderr.strip())
        return proc.stdout

    # 便利别名 / convenience alias
    def status(self) -> str:
        """返回隐藏仓库状态（调试用）/ Return shadow repo status (for debugging)."""
        self._require_init()
        proc = self._run(["status", "--short"])
        return proc.stdout


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        sg = ShadowGit()
        sg.init(tmp)
        with open(os.path.join(tmp, "a.txt"), "w", encoding="utf-8") as f:
            f.write("v1\n")
        cid = sg.checkpoint("初始版本")
        print("checkpoint:", cid[:8])
        for cp in sg.list_checkpoints():
            print("  ", cp["short"], cp["label"])
        with open(os.path.join(tmp, "a.txt"), "w", encoding="utf-8") as f:
            f.write("v2\n")
        print("diff:\n" + sg.diff())
        sg.restore(cid)
        with open(os.path.join(tmp, "a.txt"), encoding="utf-8") as f:
            print("restored:", repr(f.read()))
