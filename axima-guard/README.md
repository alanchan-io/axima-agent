# Axima Guard

隔离、安全与容错层 / Isolation, safety and fault-tolerance layer.

让 Agent 敢动工具又不炸专案：提供影子 Git 检查点、权限分级沙盒与模糊容错修补。
Lets an agent use tools boldly without blowing up the project: shadow Git checkpoints,
tiered permission sandboxing, and fuzzy patch tolerance.

纯 Python 3 标准库实现，无第三方依赖。Python 3 standard library only.

## 模块 / Modules

| 模块 | 说明 / Description |
|---|---|
| `shadow_git.py` | 隐藏 Git 仓库（`.axima-shadow-git`）检查点快照：init / checkpoint / list / restore / diff。不碰用户原本的 `.git` 提交历史。Hidden-repo checkpoints isolated from the user's real `.git`. |
| `permissions.py` | 三级权限 `READ_ONLY` / `SAFE_WRITE` / `HIGH_RISK`；classify / check / set_mode；路径沙箱、危险命令拦截、带超时的沙盒执行。Tiered permissions, path sandbox, dangerous-command blocking, timed execution. |
| `fuzzy_patch.py` | 用 `difflib.SequenceMatcher` 对空白/换行/缩排差异容错，唯一匹配才替换，歧义返回明确错误。Whitespace-tolerant unique-match replacement with explicit ambiguity errors. |

## 快速使用 / Quick start

```python
from shadow_git import ShadowGit
from permissions import PermissionGuard, HIGH_RISK
from fuzzy_patch import FuzzyPatcher

# 1) 影子 Git 检查点 / shadow checkpoint
sg = ShadowGit(); sg.init("/path/to/project")
cid = sg.checkpoint("before refactor")
sg.restore(cid)                       # 精准还原 / exact restore

# 2) 权限检查 / permission check
g = PermissionGuard()
g.classify("read_file", {"path": "a.txt"})        # -> READ_ONLY
g.check("shell", {"command": "rm -rf /"})         # -> (False, reason) 被拦截
g.check("shell", {"command": "rm -rf /"},
        mode=HIGH_RISK, confirm=True)              # 显式确认后允许
g.execute("python -c '...'", timeout=5)           # 超时强制中断

# 3) 模糊修补 / fuzzy patch
new, info = FuzzyPatcher().apply(original, search, replace)
if not info["ok"]:
    print(info["error"], info["message"])
```

## 测试 / Tests

测试全部在临时目录操作，不污染真实项目 / All tests run in temp dirs:

```bash
python test_guard.py
```
