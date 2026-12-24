# -*- coding: utf-8 -*-
"""批量生成 Axima 技术仓库双语 README（图标 + 用途 + 用法 + MCP）"""
import base64, json, subprocess, sys

ICON = '<div align="center"><img src="https://raw.githubusercontent.com/alanchan-io/Axima/main/assets/axima-logo.png" width="100" alt="Axima"></div>'

AGENT = {
 'axima-agent': ('Axima Agent 主仓库', 'Main Agent repo — 三独立场景 daily/coding/office、工具循环、MCP、可验证压缩、WebUI。',
   'Cloning: `git clone https://github.com/alanchan-io/axima-agent`. 双击 `Axima-GUI.exe` 开界面，或 `axima <agent>` 命令行。配置 API 见 AGENT_GUIDE.md。',
   'Clone and run `Axima-GUI.exe` (GUI) or `axima <agent>` (CLI). Configure API in AGENT_GUIDE.md.',
   '支持 MCP：把 `compress_mcp_server.py` 加入 MCP 配置即可让 Claude/DSH 共用 Axima 压缩。',
   'Supports MCP: add `compress_mcp_server.py` to share Axima compression with Claude/DSH.'),
 'axima-agent-flux': ('Axima Flux 压缩引擎', '可验证零模型上下文压缩引擎。评分竞争+双通道保留+去重+撤销检测，Compact-Bench 官方数据默认配置下 63.1% 细节保留（实测 5888/9330）。',
   'Rust: `cargo build --release`. CLI: `axima-flux compress <file>`. Python: `from py_compress import compress`.',
   'Rust: `cargo build --release`. CLI: `axima-flux compress <file>`. Python: `from py_compress import compress`.',
   '作为 MCP server：`axima-flux mcp`，暴露 `compress` 工具。',
   'As MCP server: `axima-flux mcp`, exposes `compress` tool.'),
}
# 通用模板（其余仓库）
GENERIC = {
 'axima-agent-kit': ('通用工具与 MCP 插槽', '工具注册表、SSRF 防护、并发调度，供 Agent 调用。', 'Import `ToolRegistry` from `registry.py`; register tools with `register(name, fn, schema)`.', 'Import `ToolRegistry` from `registry.py`; register tools with `register(name, fn, schema)`.', 'MCP slot: `mcp_adapter.py` exposes registry as stdio MCP server.', 'MCP slot: `mcp_adapter.py` exposes registry as stdio MCP server.'),
 'axima-agent-wire': ('模型 API 统一封装', '统一不同模型 API 的格式差异、串流解析、超时重试、速率限制。', 'Import `chat` from `model_provider.py`; call with config dict.', 'Import `chat` from `model_provider.py`; call with config dict.', 'Works as provider backend for MCP tools.', 'Works as provider backend for MCP tools.'),
 'axima-agent-guard': ('隔离、安全与容错', '路径沙箱、命令黑名单、权限确认、白名单。', 'Use `safe_command()`, `is_path_safe()` from `security.py`.', 'Use `safe_command()`, `is_path_safe()` from `security.py`.', 'Permission confirm integrates with agent tool calls.', 'Permission confirm integrates with agent tool calls.'),
 'axima-agent-mem': ('跨项目长期记忆', '语义搜索、分层记忆、JSON 持久化。', 'Use `MemoryStore` from `memory.py`; `add()` / `search()`.', 'Use `MemoryStore` from `memory.py`; `add()` / `search()`.', 'Can be exposed as MCP memory tool.', 'Can be exposed as MCP memory tool.'),
 'axima-agent-map': ('代码理解层', '让 Agent 看懂代码结构与依赖关系。', 'Import `RepoMap` / `ast_index` to parse a repo.', 'Import `RepoMap` / `ast_index` to parse a repo.', 'Use as MCP tool for code context.', 'Use as MCP tool for code context.'),
 'axima-agent-evolve': ('AI 自动进化与 Skill 自创建', '从成功轨迹沉淀可复用 Skill。', 'Use `EvolutionEngine` from `engine.py`; `distill()`.', 'Use `EvolutionEngine` from `engine.py`; `distill()`.', 'Skills consumable by agent via MCP.', 'Skills consumable by agent via MCP.'),
 'axima-agent-bench': ('可重放轨迹评测', 'Token/正确率基准，证明压缩真的有效。', 'Run `py test_bench.py` or import `TraceRecorder` to replay.', 'Run `py test_bench.py` or import `TraceRecorder` to replay.', 'N/A (evaluation tool).', 'N/A (evaluation tool).'),
 'axima-agent-spec': ('跨语言规格书', '纯文档零代码，定义 Axima 系列行为契约。', 'Read the SPEC markdown files; no code to run.', 'Read the SPEC markdown files; no code to run.', 'N/A (specification).', 'N/A (specification).'),
}

def gh(args):
    r = subprocess.run(['gh'] + args, capture_output=True, text=True)
    if r.returncode != 0:
        print('ERR', r.stderr[:120])
        return None
    return r.stdout.strip()

def make_readme(name, cn_name, intro_cn, use_cn, use_en, mcp_cn, mcp_en):
    return f'''{ICON}

# {name} · {cn_name}

{intro_cn}

## 这是什么 / What is it

**中文**：{intro_cn} 这是 Axima 系列中的技术模块，可单独使用，也可与其他 Axima 模块组合。

**English**: {use_en} This is a technology module in the Axima series. It can be used standalone or composed with other Axima modules.

## 如何使用 / How to use

**中文**：{use_cn}

**English**: {use_en}

## 单独使用 / Standalone use

**中文**：克隆本仓库，按上面「如何使用」安装依赖即可，不依赖其他 Axima 模块。

**English**: Clone this repo and install dependencies per "How to use" above; no other Axima modules required.

## 接入 MCP / MCP integration

**中文**：{mcp_cn}

**English**: {mcp_en}

## 与其他 Axima 技术的关系 / Relation

本模块属于 Axima Agent 技术栈。系列总览见 https://github.com/alanchan-io/Axima
Part of the Axima Agent stack. Overview: https://github.com/alanchan-io/Axima

## License

见仓库 LICENSE / See repo LICENSE.
'''

def write_repo(repo, content):
    branch = gh(['api', f'repos/alanchan-io/{repo}', '--jq', '.default_branch'])
    if not branch:
        return False
    sha = gh(['api', f'repos/alanchan-io/{repo}/contents/README.md', '--jq', '.sha'])
    b64 = base64.b64encode(content.encode('utf-8')).decode('ascii')
    args = ['api', f'repos/alanchan-io/{repo}/contents/README.md', '-X', 'PUT',
            '-f', 'message=Add bilingual README with series logo', '-f', f'content={b64}', '-f', f'branch={branch}']
    if sha:
        args += ['-f', f'sha={sha}']
    r = subprocess.run(['gh'] + args, capture_output=True, text=True)
    if r.returncode != 0:
        print('FAIL', repo, r.stderr[:100])
        return False
    print('OK  ', repo)
    return True

RT_MODULES = {
 'axima-rt-asset-io': ('资产 IO', 'glTF GLB/OBJ 解析，纹理、动画、骨骼、变形目标（零依赖 JS）。', 'ESM import from `asset-io`; parse glTF/OBJ.', 'ESM import from `asset-io`; parse glTF/OBJ.'),
 'axima-rt-atrous-denoiser': ('À-Trous 降噪', '路径追踪图像的边缘保持 À-Trous 小波降噪（WGSL compute）。', 'WGSL compute shader; feed normal+depth+albedo+variance.', 'WGSL compute shader; feed normal+depth+albedo+variance.'),
 'axima-rt-blue-noise': ('蓝噪声', 'Ulichney void-and-cluster 可平铺蓝噪声抖动图（纯 CPU ESM）。', 'Import generator; call `generateTile(size)`.', 'Import generator; call `generateTile(size)`.'),
 'axima-rt-bvh': ('BVH 加速结构', 'CPU binned-SAH BVH + TLAS，GPU 同构节点布局与 WGSL 栈遍历。', 'Build BVH from mesh, upload nodes to GPU buffer.', 'Build BVH from mesh, upload nodes to GPU buffer.'),
 'axima-rt-catmull-clark': ('Catmull-Clark 细分', '三角网格 Catmull-Clark 细分曲面（纯 CPU）。', 'Import subdivider; `subdivide(mesh, iterations)`.', 'Import subdivider; `subdivide(mesh, iterations)`.'),
 'axima-rt-dual-mode-textures': ('双模纹理', '开发期加载外部图片、单文件构建内联 data URI。', 'Import loader; same API in dev and single-file build.', 'Import loader; same API in dev and single-file build.'),
 'axima-rt-fft-ocean': ('FFT 海洋', 'Phillips 谱 + 基2二维逆 FFT 海浪高度场（纯 CPU）。', 'Import `FFTOcean`; `update(time)` → height field.', 'Import `FFTOcean`; `update(time)` → height field.'),
 'axima-rt-gpu-contract': ('GPU 契约', 'CPU/WGSL 结构体字节级布局契约、BufferWriter。', 'Use `structLayout()` and `BufferWriter` for exact strides.', 'Use `structLayout()` and `BufferWriter` for exact strides.'),
 'axima-rt-hdri-environment': ('HDRI 环境', 'Radiance .hdr (RGBE) 解码 + 半精度转换，WebGPU HDRI 天空/IBL。', 'Import decoder; `decodeHDR(buffer)` → half-float texture.', 'Import decoder; `decodeHDR(buffer)` → half-float texture.'),
 'axima-rt-heterogeneous-fog': ('异质雾', '噪声调制异质雾，3D 噪声密度、数值透过率与自由飞行反演（WGSL）。', 'WGSL fog shader; plug density noise + transmittance.', 'WGSL fog shader; plug density noise + transmittance.'),
 'axima-rt-hybrid-renderer': ('混合渲染器', 'GPU 实例化前向 WebGPU 渲染：阴影、SSAO、视锥剔除、MSAA HDR。', 'Import renderer; `render(scene, camera)`.', 'Import renderer; `render(scene, camera)`.'),
 'axima-rt-ibl-prefilter': ('IBL 预滤波', '等距柱状 GGX 镜面预滤波（multi-mip）+ 解析天空余弦辐照（WGSL）。', 'Run compute prefilter on environment map.', 'Run compute prefilter on environment map.'),
 'axima-rt-light-cdf': ('光源 CDF', '功率加权光源 CDF，256 解析光源 O(log n) 二分选择（WGSL+JS）。', 'Build CDF from lights; sample in shader.', 'Build CDF from lights; sample in shader.'),
 'axima-rt-pathtracer': ('路径追踪', '渐进式 WebGPU compute 路径追踪：Uber BSDF、NEE+MIS、薄透镜 DOF。', 'Import tracer; `render(scene, camera, spp)`.', 'Import tracer; `render(scene, camera, spp)`.'),
 'axima-rt-postfx': ('后处理', 'AgX/PBR Neutral 色调映射 + sRGB、可调 bloom、镜头光斑（WGSL）。', 'Apply post chain to HDR texture.', 'Apply post chain to HDR texture.'),
 'axima-rt-procedural-builders': ('程序化构建', '建筑/植物/东方塔/城市/山水程序化场景构建器。', 'Call builders: `buildPagoda()`, `buildCity()` etc.', 'Call builders: `buildPagoda()`, `buildCity()` etc.'),
 'axima-rt-procedural-geometry': ('程序化几何', '倒角盒/车削/扫掠/挤出/地形等参数化几何生成器。', 'Import generators; `lathe(profile)`, `terrain(...)`.', 'Import generators; `lathe(profile)`, `terrain(...)`.'),
 'axima-rt-procedural-materials': ('程序化材质', 'Uber PBR 材质 + 13 程序化微纹理 WGSL shader + 3D 噪声。', 'Assign material shader; tune weathering params.', 'Assign material shader; tune weathering params.'),
 'axima-rt-scene-tools': ('场景工具', '场景图工具：raycaster(BVH)、视锥剔除、碰撞、LOD、OrbitControls。', 'Use `Raycaster`, `OrbitControls` etc.', 'Use `Raycaster`, `OrbitControls` etc.'),
 'axima-rt-single-file-bundler': ('单文件打包', '零依赖 WebGPU ES 模块单文件打包：import 拓扑排序、WGSL 内联、独立 HTML。', 'Run `node bundle.js src/index.js -o out.html`.', 'Run `node bundle.js src/index.js -o out.html`.'),
 'axima-rt-temporal-reprojection': ('时域重投影', '渐进路径追踪时域重投影：历史 UBO、世界坐标重投影、深度拒绝、启发式混合。', 'WGSL temporal pass; feed history + current.', 'WGSL temporal pass; feed history + current.'),
 'axima-rt-texture-atlas': ('纹理图集', 'RGBA8 货架装箱纹理图集 + CPU mip 链 + 手动 4-tap 双线性 WGSL 采样。', 'Pack textures into atlas; sample with manual bilinear.', 'Pack textures into atlas; sample with manual bilinear.'),
}

def make_rt(name, cn_name, intro, use_cn, use_en):
    return f'''{ICON}

# {name} · {cn_name}

{intro}

## 这是什么 / What is it

**中文**：{intro} 这是 Axima-RT 渲染管线的独立模块，可单独用于 WebGPU 项目。

**English**: {intro} A standalone module of the Axima-RT rendering pipeline, usable in any WebGPU project.

## 如何使用 / How to use

**中文**：{use_cn}

**English**: {use_en}

## 单独使用 / Standalone use

**中文**：克隆本仓库，作为 ES 模块 import 即可，无需其他 RT 模块（除非该模块明确依赖）。

**English**: Clone and import as an ES module; no other RT modules required unless stated.

## License

见仓库 LICENSE / See repo LICENSE.
'''

if __name__ == '__main__':
    data = dict(AGENT); data.update(GENERIC)
    for name, vals in data.items():
        write_repo(name, make_readme(name, *vals))
    for name, vals in RT_MODULES.items():
        write_repo(name, make_rt(name, *vals))
