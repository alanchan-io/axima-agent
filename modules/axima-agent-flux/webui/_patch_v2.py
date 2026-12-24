# -*- coding: utf-8 -*-
import io, os
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'axima-webui.py')
s = io.open(p, encoding='utf-8').read()

repls = [
    ('WS.list_sessions(workspace=ws_filter, agent=agent_filter)',
     'WS.list_sessions(project=ws_filter, agent=agent_filter)'),
    ('"workspace": x["workspace"]', '"workspace": x.get("project", x.get("workspace", "default"))'),
    ('{"workspaces": WS.list_workspaces()}',
     '{"workspaces": WS.list_projects()}'),
    ('WS.create_workspace(ws)', 'WS.create_project(ws)'),
    ('WS.create_workspace(name)', 'WS.create_project(name)'),
    ('WS.add_memory(last, source="unassigned")',
     'WS.add_memory(last, project=ws, source="unassigned")'),
    ('WS.add_memory(body.get("fact", ""), body.get("source", "unassigned"))',
     'WS.add_memory(body.get("fact", ""), body.get("project", "default"), body.get("source", "unassigned"))'),
    ('{"facts": WS.list_memory()}',
     '{"facts": WS.list_memory(body.get("project", "default"))}'),
]
for a, b in repls:
    if a in s:
        s = s.replace(a, b)
    else:
        print('WARN missing:', a[:50])

# 新增文件夹/Git/项目管理 API —— 在 /api/modules 前插入 GET 端点
anchor = '        if path == "/api/modules":'
extra_get = '''        if path == "/api/folders":
            # 注册的文件夹（真实 OS 路径）+ Git 信息 / registered folders + git info
            self._send(200, {"folders": WS.list_folders()})
            return

        if path == "/api/projects":
            self._send(200, {"projects": WS.list_projects()})
            return

'''
if anchor in s and '/api/folders"' not in s:
    s = s.replace(anchor, extra_get + anchor, 1)

# POST 端点：文件夹管理/Git/项目操作 —— 在 /api/memory 前插入
anchor2 = '        if path == "/api/memory":'
extra_post = '''        if path == "/api/folder/add":
            pathv = body.get("path", "")
            ok = WS.add_folder(pathv, body.get("project", "default"))
            self._send(200, {"ok": ok, "folder": {"path": pathv, "git": WS._git_info(pathv)} if ok else None})
            return

        if path == "/api/folder/remove":
            self._send(200, {"ok": WS.remove_folder(body.get("path", ""))})
            return

        if path == "/api/git/branch":
            ok = WS.checkout_branch(body.get("path", ""), body.get("branch", ""))
            self._send(200, {"ok": ok, "info": WS._git_info(body.get("path", ""))})
            return

        if path == "/api/project/update":
            name = body.get("name", "")
            updates = {k: v for k, v in body.items() if k != "name"}
            self._send(200, {"ok": WS.update_project_meta(name, updates)})
            return

        if path == "/api/project/delete":
            self._send(200, {"ok": WS.delete_project(body.get("name", ""))})
            return

'''
if anchor2 in s and '/api/folder/add"' not in s:
    s = s.replace(anchor2, extra_post + anchor2, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('patched v2', len(s))
