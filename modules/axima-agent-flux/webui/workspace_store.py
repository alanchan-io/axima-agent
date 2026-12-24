# -*- coding: utf-8 -*-
"""Axima 项目/文件夹/记忆/Git 数据层 / Project, folder, memory & Git store

对标 DSH 的两层工作区概念：
- **项目 (project)**：虚拟容器，含多个对话 + 记忆 + 档案指示 + 排程任务 + 绑定的文件夹
- **文件工作区 (folder)**：真实 OS 路径，可选目录，Git 分支，AI 在此读写

一个项目可绑定 0 或多个文件夹；未绑定文件夹的对话写项目记忆。
数据根 / Data root: ~/.axima/
  projects/<project>/meta.json, memory.json, sessions/<agent>/<date>/<title>.json
  folders.json  — 注册的文件夹路径
"""
import json
import os
import re
import subprocess
import time
from typing import Dict, List, Optional
import session_format as SF  # 会话格式版本化与迁移 / session format versioning & migration

HOME = os.path.join(os.path.expanduser("~"), ".axima")
PROJ_ROOT = os.path.join(HOME, "projects")
FOLDERS_FILE = os.path.join(HOME, "folders.json")
MEMORY_FILE = os.path.join(HOME, "memory.json")


def _safe(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", str(name)).strip("._ ")[:80] or "untitled"


def ensure_root():
    os.makedirs(PROJ_ROOT, exist_ok=True)


# ---------- 项目 project ----------
def list_projects() -> List[str]:
    ensure_root()
    try:
        return sorted([d for d in os.listdir(PROJ_ROOT)
                       if os.path.isdir(os.path.join(PROJ_ROOT, d)) and not d.startswith(".")])
    except OSError:
        return []


def create_project(name: str) -> str:
    ensure_root()
    safe = _safe(name)
    p = os.path.join(PROJ_ROOT, safe)
    os.makedirs(os.path.join(p, "sessions"), exist_ok=True)
    meta_path = os.path.join(p, "meta.json")
    if not os.path.exists(meta_path):
        _write(meta_path, {"name": name, "folders": [], "pinned": False,
                           "archived": False, "created": time.time()})
    return safe


def project_meta(name: str) -> dict:
    p = os.path.join(PROJ_ROOT, _safe(name), "meta.json")
    if not os.path.exists(p):
        return {"name": name, "folders": [], "pinned": False, "archived": False}
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {"name": name, "folders": [], "pinned": False, "archived": False}


def update_project_meta(name: str, updates: dict) -> bool:
    safe = _safe(name)
    create_project(name)
    p = os.path.join(PROJ_ROOT, safe, "meta.json")
    meta = project_meta(safe)
    meta.update(updates)
    return _write(p, meta)


def delete_project(name: str) -> bool:
    import shutil
    p = os.path.join(PROJ_ROOT, _safe(name))
    try:
        shutil.rmtree(p)
        return True
    except OSError:
        return False


# ---------- 对话 sessions（在项目下） ----------
def save_session(project: str, agent: str, title: str, messages: list,
                 meta: Optional[dict] = None) -> str:
    ensure_root()
    create_project(project)
    day = time.strftime("%Y-%m-%d")
    folder = os.path.join(PROJ_ROOT, _safe(project), "sessions", _safe(agent), day)
    os.makedirs(folder, exist_ok=True)
    data = {"name": _safe(title), "title": title, "project": project, "agent": agent,
            "messages": messages, "meta": meta or {}, "saved_at": time.time()}
    data = SF.wrap(data)  # 写入当前格式版本 / stamp current format version
    path = os.path.join(folder, _safe(title) + ".json")
    return path if _write(path, data) else ""


def list_sessions(project: Optional[str] = None, agent: Optional[str] = None) -> List[dict]:
    ensure_root()
    out = []
    projs = [project] if project else list_projects()
    for pr in projs:
        base = os.path.join(PROJ_ROOT, _safe(pr), "sessions")
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            for fn in files:
                if not fn.endswith(".json"):
                    continue
                p = os.path.join(root, fn)
                try:
                    d = json.load(open(p, encoding="utf-8"))
                    if agent and d.get("agent") != agent:
                        continue
                    out.append({"id": p, "name": d.get("title", d.get("name", fn[:-5])),
                                "project": pr, "agent": d.get("agent", "coding"),
                                "time": time.strftime("%m-%d %H:%M", time.localtime(d.get("saved_at", 0))),
                                "count": len(d.get("messages", [])), "path": p})
                except (OSError, ValueError):
                    continue
    out.sort(key=lambda x: x.get("path", ""), reverse=True)
    return out[:300]


def load_session(path: str) -> Optional[dict]:
    try:
        data = json.load(open(path, encoding="utf-8"))
        # 旧格式自动迁移到当前版本（不改动原文件，保留溯源）/ auto-migrate legacy sessions
        data, _ = SF.migrate(data)
        return data
    except (OSError, ValueError):
        return None


def delete_session(path: str) -> bool:
    try:
        os.remove(path)
        return True
    except OSError:
        return False


# ---------- 文件夹 folder（真实 OS 路径） ----------
def list_folders() -> List[dict]:
    if not os.path.exists(FOLDERS_FILE):
        return []
    try:
        return json.load(open(FOLDERS_FILE, encoding="utf-8"))
    except (OSError, ValueError):
        return []


def add_folder(path: str, project: str = "default") -> bool:
    if not os.path.isdir(path):
        return False
    folders = list_folders()
    if any(f.get("path") == path for f in folders):
        return True
    git = _git_info(path)
    folders.append({"path": os.path.abspath(path), "project": project,
                    "git": git, "added": time.time()})
    return _write(FOLDERS_FILE, folders)


def remove_folder(path: str) -> bool:
    folders = [f for f in list_folders() if f.get("path") != path]
    return _write(FOLDERS_FILE, folders)


def _git_info(path: str) -> dict:
    try:
        r = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"],
                           cwd=path, capture_output=True, text=True, timeout=5)
        if r.returncode != 0:
            return {"is_git": False}
        br = subprocess.run(["git", "branch", "--show-current"],
                            cwd=path, capture_output=True, text=True, timeout=5)
        branches = subprocess.run(["git", "branch", "--format=%(refname:short)"],
                                  cwd=path, capture_output=True, text=True, timeout=5)
        return {"is_git": True,
                "branch": br.stdout.strip(),
                "branches": [b for b in branches.stdout.splitlines() if b]}
    except Exception:
        return {"is_git": False}


def checkout_branch(path: str, branch: str) -> bool:
    try:
        r = subprocess.run(["git", "checkout", branch], cwd=path,
                           capture_output=True, text=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


# ---------- 记忆 memory ----------
def load_memory(project: str = "default") -> dict:
    p = os.path.join(HOME, "projects", _safe(project), "memory.json")
    if not os.path.exists(p):
        return {"facts": [], "updated": 0}
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return {"facts": [], "updated": 0}


def add_memory(fact: str, project: str = "default", source: str = "unassigned") -> bool:
    data = load_memory(project)
    data.setdefault("facts", []).append({"fact": fact, "source": source, "time": time.time()})
    data["updated"] = time.time()
    p = os.path.join(HOME, "projects", _safe(project))
    os.makedirs(p, exist_ok=True)
    return _write(os.path.join(p, "memory.json"), data)


def list_memory(project: str = "default") -> List[dict]:
    return load_memory(project).get("facts", [])


def _write(path: str, data) -> bool:
    try:
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except OSError:
        return False


if __name__ == "__main__":
    ensure_root()
    print("projects:", list_projects())
    print("folders:", list_folders())
    print("sessions:", len(list_sessions()))
