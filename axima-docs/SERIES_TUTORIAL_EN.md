# Axima Complete Series Tutorial (English Edition)

> Covers the **entire Axima series**: 1 core technology + 12 Agent modules + 22 RT rendering modules.
> Step-by-step from zero, with runnable copy-paste examples for every module.
> Chinese version: `SERIES_TUTORIAL_CN.md` (fully separate, no line-by-line bilingual).
> Date 2026-12-21.

---

## Table of Contents

- [Part 1: Understanding the Series](#part-1-understanding-the-series)
- [Part 2: Quick Start](#part-2-quick-start)
- [Part 3: Unified CLI](#part-3-unified-cli)
- [Part 4: AI Base Layer (4 modules)](#part-4-ai-base-layer-4-modules)
- [Part 5: Core Capabilities (5 modules)](#part-5-core-capabilities-5-modules)
- [Part 6: Specs & Incubator](#part-6-specs--incubator)
- [Part 7: RT Rendering Modules (22)](#part-7-rt-rendering-modules-22)
- [Part 8: Module Composition in Practice](#part-8-module-composition-in-practice)
- [Part 9: Installation, Deployment & Testing](#part-9-installation-deployment--testing)
- [Part 10: FAQ](#part-10-faq)

---

# Part 1: Understanding the Series

## 1.1 Series Overview

Axima is a "verifiable context compression stack + agent ecosystem + WebGPU hybrid rendering engine".

```
Axima Series
├── Core technology (1)
│   └── Axima-Flux       verifiable deterministic compression engine
├── Agent technologies (12)
│   ├── AI base: wire / mem / kit / evolve
│   ├── Core: flux(map) / guard / bench / agent
│   └── Specs & incubator: spec / term / sim / lab / docs
└── Rendering (22 + main repo)
    └── Axima-RT (Axima-RT) — WebGPU hybrid raster + path tracing
```

## 1.2 Module List

| Module | Role | Key capability |
|---|---|---|
| **Axima-Flux** | Compression engine | Score competition + dual-channel + dedup + revoke detection, zero-model |
| **Axima-SPEC** | Specifications | 5 docs defining cross-language behavior contracts |
| **Axima-Agent** | Main agent | 3 scenarios with independent workflows/rules, tool loop, WebUI |
| **Axima-KIT** | Tool building blocks | Tool registry, SSRF protection, MCP slot |
| **Axima-WIRE** | Model wrapper | Format differences, stream parsing, retry backoff, rate limiting |
| **Axima-GUARD** | Safety layer | Shadow Git, 3-tier permissions, sandbox, fuzzy patch |
| **Axima-MEM** | Long-term memory | SQLite cross-project memory, semantic retrieval, JSON backup |
| **Axima-MAP** | Code understanding | AST, Repo Map, hybrid search, LSP bridge |
| **Axima-EVOLVE** | Auto evolution | Skill self-distillation, success tracking, pruning |
| **Axima-BENCH** | Replayable evaluation | Trace replay, token/accuracy benchmarks, TDD loop |
| **Axima-TERM** | CLI visuals | Diff view, streaming print, progress display |
| **Axima-SIM** | Numeric simulation | Physics sandbox, particles, algorithm visualization |
| **Axima-LAB** | Incubator | New tech prototypes |
| **Axima-DOCS** | Series docs | Overview, reports, RFCs |
| **Axima-RT \*** | Rendering | 22 WebGPU rendering modules |

## 1.3 Design Principles

1. **No heavy deps**: standard library at core, optional deps loaded on demand
2. **Verifiable**: every technology backed by tests and evaluation
3. **Local-first**: supports local Ollama and paid APIs
4. **Modular**: each module usable standalone, agent layer integrates them

---

# Part 2: Quick Start

## 2.1 Get the Code

```bash
# Main repo (all technologies integrated)
git clone https://github.com/alanchan-io/Axima-Agent.git

# Or just the compression engine
git clone https://github.com/alanchan-io/axima-agent-flux.git

# Rendering engine
git clone https://github.com/alanchan-io/Axima-RT.git
```

## 2.2 Requirements

- Python 3.10+ (3.12 recommended)
- Optional: Rust (build compression engine), Ollama (local models), Node.js (RT modules)

```bash
python --version
```

## 2.3 Choose Your Path

| Your goal | Start here |
|---|---|
| Compress long conversations, save tokens | Axima-Flux (Part 4/5 flux) |
| Get a working Agent | Axima-Agent + WebUI (Part 3) |
| Make the Agent understand your codebase | Axima-MAP (Part 5) |
| Make the Agent remember cross-project experience | Axima-MEM (Part 4) |
| Do 3D rendering | Axima-RT (Part 7) |
| Verify compression really works | Axima-BENCH (Part 5) |

## 2.4 Important: Module Import Style (Read First)

Module directories have hyphens (e.g. `axima-mem`), which are **not valid Python package names**.
The source uses "flat imports" (`from memory import MemoryStore`), so you must add the module
directory to `sys.path` first:

```python
import sys
sys.path.insert(0, "/path/to/axima/axima-mem")
from memory import MemoryStore
```

Note: `axima-map/README.md` shows `from axima_map import ...`, which requires renaming the
directory to underscores or a symlink; flat import (as the test files do) is the safe route.
The unified CLI (`axima_cli.py`) already adds all module paths to `sys.path` at the top, so
calling via the `axima` command needs no manual handling.

---

# Part 3: Unified CLI

## 3.1 Install the Launcher

Launchers are in `~/.local/bin/` (Bash / CMD / PowerShell):

```bash
export PATH="$HOME/.local/bin:$PATH"
axima --help
```

## 3.2 Eight Commands

```bash
axima agent       # launch agent
axima web         # web fetch / search
axima skill       # skill management
axima mem         # cross-project memory
axima compress    # context compression
axima bench       # evaluation
axima tool        # tool list / MCP
axima gui         # graphical interface
```

## 3.3 Usage

### agent

```bash
axima agent coding     # coding assistant
axima agent daily      # daily assistant
axima agent office     # office assistant
```

Type messages directly. Special commands: `save` / `stats` / `scenario daily|coding|office` / `quit`.

### web

```bash
axima web fetch https://example.com
axima web search "Rust B+ tree"
```

### skill

```bash
axima skill list      # list
axima skill add       # add
axima skill match     # match
axima skill stats     # stats
```

### mem

```bash
axima mem add "user prefers Rust"
axima mem search "Rust"
axima mem list
axima mem stats
```

### compress

```bash
echo "We decided to use Rust. Todo: test. Fact: X." | axima compress
```

Output:

```
[Decision] We decided to use Rust
[Todo] Todo: test
[Fact] Fact: X
```

Compress a file:

```bash
python axima_cli.py compress --file conversation.txt
```

### bench

```bash
axima bench --file prompts.txt
```

### tool

```bash
axima tool list
```

### gui

```bash
axima gui
```

On Windows you can also double-click `release/axima.exe` or install `installer/Axima-Setup.exe`.

---

# Part 4: AI Base Layer (4 modules)

## 4.1 Axima-WIRE (Model API Wrapper)

**Role**: unify local Ollama and OpenAI-compatible APIs; handle format differences, streaming, retries, rate limits.

**Modules**: `provider.py` (unified call), `retry.py` (backoff), `scheduler.py` (off-peak scheduling), `stream.py` (stream parsing).

**Usage**:

```python
from provider import chat
from config import load_config

cfg = load_config()
reply = chat(cfg, [
    {"role": "system", "content": "You are an assistant"},
    {"role": "user", "content": "Hello"},
], num_predict=1024, temperature=0.3)
print(reply)
```

**Config**: `backend: "api"` (cloud) or `"ollama"` (local).

**Integration**: called by Agent and KIT; the single exit for all model calls.

**Test**: `python test_wire.py`

## 4.2 Axima-MEM (Cross-Project Memory)

**Role**: extract memory from a single conversation into a long-lived SQLite file storing cross-project pitfalls, architecture decisions, and coding habits.

**Modules**: `memory.py` (MemoryStore), `retriever.py` (MemoryRetriever), `exporter.py` (import/export).

**Schema**: `id, category, project, content, tags, created_at, accessed_at, access_count`
- `category` ∈ `pitfall | decision | habit | note`
- Retrieval covers `content + tags + project`; hits refresh `accessed_at` and increment `access_count`

**Usage**:

```python
from memory import MemoryStore
from retriever import MemoryRetriever
from exporter import export_json, import_json

store = MemoryStore()  # default ~/.axima/mem.db
store.add("pitfall", "Use forward slashes on Windows", project="axima", tags=["windows", "path"])

text = MemoryRetriever(store).retrieve_for_task("handle Windows paths", max_chars=1500)
# inject text into prompt

export_json(store, "backup.json")
import_json(MemoryStore("/new/path/mem.db"), "backup.json")
```

**Config**: default `~/.axima/mem.db`, path configurable.

**Integration**: Agent uses it for cross-project memory; complements axima-flux layered memory.

**Test**: `py test_mem.py` (temp DB, never touches real `~/.axima`)

## 4.3 Axima-KIT (Tool Building Blocks + MCP)

**Role**: standardized tool blocks, tool registry, SSRF protection, concurrency scheduling.

**Modules**: `tools.py` (built-in tools), `registry.py` (registry), `mcp_adapter.py` (MCP slot), `web.py` (web access).

**Usage**:

```python
from tools import read_file, write_file
from registry import ToolRegistry

reg = ToolRegistry()
reg.register("read_file", read_file)
print(reg.discover())
```

**Built-in tools**: `read_file` `write_file` `append_file` `list_dir` `search_files` `run_command` `web_fetch` `web_search` `web_note` `web_api`

**Integration**: source of Agent tools; GUARD checks permissions on tool calls.

**Test**: `py test_kit.py` / `py test_web.py`

## 4.4 Axima-EVOLVE (Skill Self-Creation)

**Role**: AI auto-evolution; distill reusable skills from successful trajectories, auto-match them, prune failing ones.

**Core loop**:

```
encounter scenario → execute workflow → success → distill SKILL.md
→ next similar scenario → auto-match & reuse → track success → prune failures
```

**Usage**:

```python
from engine import EvolutionEngine

e = EvolutionEngine()  # default ~/.axima/skills

# distill a skill after success
e.distill("fix Python import error",
          ["read error", "search module", "fix path", "test"],
          ["read_file", "search_files", "run_command"])

# auto-match next time
skill = e.match("code reports ModuleNotFoundError")
if skill:
    print(skill.steps)  # reuse directly

# track / prune
e.record_outcome(skill.name, success=True)
e.prune()
```

**Skill format**: SKILL.md with YAML frontmatter + Markdown, Claude Code skill compatible.

**Test**: `py test_evolve.py` (8 tests)

---

# Part 5: Core Capabilities (5 modules)

## 5.1 Axima-Flux (Compression Engine, Core Technology)

**Role**: verifiable zero-model context compression. Score competition + dual-channel retention + dedup + revoke detection, 81.6% detail retention on Compact-Bench official data.

**Two versions**:
- Rust engine (original repo Axima-Flux): `cargo build --release`
- Python wrapper (context-compress): `from py_compress import compress`

**Python usage**:

```python
from py_compress import compress

messages = [
    {"role": "user", "content": "We decided to rewrite the compression core in Rust."},
    {"role": "assistant", "content": "OK, I will read the existing code first."},
    # ... more messages
]
result = compress(messages, max_sentences=20)
print(result["summary"])       # [Decision]/[Todo]/[Fact] structured summary
print(result["dropped_count"]) # verifiable report
```

**Rust usage**:

```bash
cargo build --release
axima-flux compress <file>
```

**Integration** (four approaches, see HOW_TO_USE.md): Rust library / CLI / Python / MCP server.

**Subsystems**: `layered_memory.py` (layered memory), `prompt_cache.py` (prefix cache alignment), `tool_pruning.py` (tool output distillation).

**Test**: `cargo test --release` (23 tests) + `python test_flux.py`

## 5.2 Axima-MAP (Code Understanding)

**Role**: let the Agent understand code *structure*, not just search text.

**Modules**: `ast_index.py` (AST index), `repo_map.py` (repo map), `hybrid_search.py` (hybrid search), `lsp_bridge.py` (LSP bridge).

**Usage**:

```python
from axima_map import ASTIndex, RepoMap, HybridSearch, LSPBridge

# AST: who calls login
idx = ASTIndex(); idx.index_repo("myproject")
print(idx.get_function("login"))
print(idx.get_callers("helper"))

# Repo map: pick most relevant files
rm = RepoMap().build("myproject")
print(rm.top_files("login retry", k=3))

# Hybrid search: BM25 + bigram Jaccard
hs = HybridSearch().index(["def login(): retry ...", "def render(): ..."])
print(hs.search("login retry", top_k=2, alpha=0.6))

# LSP: safe degradation without a server
print(LSPBridge().diagnostics("a.py").status)  # "unavailable"
```

**Design**: no heavy deps (tree-sitter/LSP optional with degradation), structure first, swappable semantics (bigram Jaccard can be replaced with embeddings).

**Test**: `python test_map.py`

## 5.3 Axima-GUARD (Safety & Fault Tolerance)

**Role**: let the Agent use tools boldly without blowing up the project. Shadow Git checkpoints, 3-tier permission sandbox, fuzzy patch.

**Modules**:
- `shadow_git.py`: hidden Git repo (`.axima-shadow-git`) checkpoints, isolated from user's real `.git`
- `permissions.py`: 3 tiers `READ_ONLY` / `SAFE_WRITE` / `HIGH_RISK`
- `fuzzy_patch.py`: whitespace/newline/indent-tolerant unique-match replacement

**Usage**:

```python
from shadow_git import ShadowGit
from permissions import PermissionGuard, HIGH_RISK
from fuzzy_patch import FuzzyPatcher

# 1) Shadow Git checkpoint
sg = ShadowGit(); sg.init("/path/to/project")
cid = sg.checkpoint("before refactor")
sg.restore(cid)                       # exact restore

# 2) Permission check
g = PermissionGuard()
g.classify("read_file", {"path": "a.txt"})        # -> READ_ONLY
g.check("shell", {"command": "rm -rf /"})         # -> (False, reason) blocked
g.check("shell", {"command": "rm -rf /"},
        mode=HIGH_RISK, confirm=True)              # allowed after explicit confirm
g.execute("python -c '...'", timeout=5)           # timeout kills execution

# 3) Fuzzy patch
new, info = FuzzyPatcher().apply(original, search, replace)
if not info["ok"]:
    print(info["error"], info["message"])
```

**Test**: `python test_guard.py` (temp dirs, never touches real projects)

## 5.4 Axima-BENCH (Replayable Evaluation)

**Role**: verify compression/reasoning really works with replayable traces, token/accuracy benchmarks, TDD loop.

**Modules**: `eval_harness.py` (evaluation framework), `trace.py` (trace record/replay), `tdd_loop.py` (TDD loop).

**Usage**:

```python
from trace import TraceRecorder

rec = TraceRecorder()
rec.record_call(model="m", messages=[...], response="...", tokens_in=100, tokens_out=50)
rec.save("trace.json")
# restore from disk and compute stats / replay
```

**Evaluation**: `axima bench --file prompts.txt`

**Test**: `python test_bench.py`

## 5.5 Axima-Agent (Main Agent, Integration Layer)

**Role**: integrates all modules above; 3 scenarios with independent workflows/rules, tool loop, MCP, compression, WebUI.

**Modules**: `plan_act.py` (Plan-Act DAG), `model_router.py` (model routing), `hooks.py` (hooks).

**Three scenarios**: `daily` / `coding` / `office`, each with independent system prompt, workflow, rules (see `agents/`).

**WebUI**: `python webui/axima-webui.py` — 3-step wizard, execution timeline, collapsible reasoning, keyboard nav, plugin market, telemetry.

**CLI launch**:

```bash
axima agent coding
# or WebUI
python webui/axima-webui.py
# or tray resident
python webui/axima_tray.py
```

---

# Part 6: Specs & Incubator

## 6.1 Axima-SPEC (Specifications)

5 docs defining cross-language behavior contracts:

- `compression-format.md` — compression format
- `memory-record.md` — memory record
- `skill-format.md` — skill format
- `task-state-card.md` — task state card
- `tool-call-format.md` — tool call format

**Usage**: contract reference when implementing modules; zero code.

## 6.2 Axima-TERM (CLI Visuals)

**Role**: shared CLI visual library: diff view, streaming print, progress display, themes.

**Modules**: `prompt.py` / `render.py` / `theme.py`

**Test**: `python test_term.py`

## 6.3 Axima-SIM (Numeric Simulation)

**Role**: physics and numeric simulation sandbox: particles, mechanics, algorithm visualization.

**Modules**: `mechanics.py` / `particles.py` / `algorithm_viz.py`

**Example**:

```python
from particles import ParticleSystem
ps = ParticleSystem()
ps.step(dt=0.016)
```

**Test**: `python test_sim.py`

## 6.4 Axima-LAB (Incubator)

**Role**: prototype incubator with `experiments/` / `graduated/` / `ideas/`.

## 6.5 Axima-DOCS (Series Docs)

**Role**: series documentation and technical journal: `overview.md` / `reports/` / `rfc/` / this tutorial.

---

# Part 7: RT Rendering Modules (22)

## 7.1 Axima-RT Main Repo

**Role**: zero-dependency WebGPU hybrid raster + path tracing 3D rendering library (Axima-RT).

```bash
git clone https://github.com/alanchan-io/Axima-RT.git
```

## 7.2 The 22 Modules

| Module | Function |
|---|---|
| axima-rt-bvh | BVH acceleration structure |
| axima-rt-pathtracer | Path tracer |
| axima-rt-hybrid-renderer | Hybrid raster + ray tracing |
| axima-rt-blue-noise | Blue noise sampling |
| axima-rt-dual-mode-textures | Dual-mode textures |
| axima-rt-fft-ocean | FFT ocean simulation |
| axima-rt-gpu-contract | GPU resource contract |
| axima-rt-hdri-environment | HDRI environment light |
| axima-rt-heterogeneous-fog | Heterogeneous fog |
| axima-rt-ibl-prefilter | IBL prefilter |
| axima-rt-light-cdf | Light CDF sampling |
| axima-rt-postfx | Post-processing effects |
| axima-rt-procedural-builders | Procedural builders |
| axima-rt-procedural-geometry | Procedural geometry |
| axima-rt-procedural-materials | Procedural materials |
| axima-rt-scene-tools | Scene tools |
| axima-rt-single-file-bundler | Single-file bundler |
| axima-rt-temporal-reprojection | Temporal reprojection |
| axima-rt-texture-atlas | Texture atlas |
| axima-rt-catmull-clark | Catmull-Clark subdivision |
| axima-rt-atrous-denoiser | À-Trous denoiser |
| axima-rt-asset-io | Asset IO |

## 7.3 Common Usage

RT modules are **JavaScript ES Modules, zero external deps**, tested with Node.js:

```bash
node tests/smoke.mjs
```

Example with `axima-rt-asset-io`:

```javascript
import { parseGLB, exportGLB } from './src/importers/glb_loader.js';
const scene = parseGLB(buffer);  // parse GLB
```

Modules compose: procedural geometry → materials → BVH → path tracing → denoising → post-FX → single-file bundling.

## 7.4 Detailed API per Module

Each module README has the full API (tech stack / contents / use cases / pros & cons / quick start).
All 22 READMEs are aggregated in `axima-rt-facts/all_facts.txt`.

---

# Part 8: Module Composition in Practice

## 8.1 Practice 1: Code-Aware Agent

Combine **AGENT + MAP + MEM + GUARD**:

```python
# 1. Understand the codebase with MAP
from axima_map import RepoMap
files = RepoMap().build("myproject").top_files("login retry", k=5)

# 2. Get cross-project experience with MEM
from axima_mem import MemoryStore, MemoryRetriever
hints = MemoryRetriever(MemoryStore()).retrieve_for_task("login retry")

# 3. Safety checkpoint with GUARD
from axima_guard import ShadowGit
sg = ShadowGit(); sg.init("myproject")
cid = sg.checkpoint("before agent edit")

# 4. Let the Agent work (WebUI or CLI)
axima agent coding
```

## 8.2 Practice 2: Verify Compression

Combine **FLUX + BENCH**:

```bash
# 1. Compress with FLUX
echo "long conversation..." | axima compress > compressed.txt

# 2. Verify with BENCH
axima bench --file prompts.txt
```

## 8.3 Practice 3: Skill Self-Distillation

Combine **AGENT + EVOLVE + MEM**:

```python
from evolve import EvolutionEngine
e = EvolutionEngine()
e.distill("fix import error", ["read error", "search", "fix", "test"],
          ["read_file", "search_files", "run_command"])
skill = e.match("ModuleNotFoundError")
```

## 8.4 Practice 4: 3D Rendering Pipeline

Compose RT modules: `procedural-geometry` → `procedural-materials` → `bvh` → `pathtracer` → `atrous-denoiser` → `postfx` → `single-file-bundler`.

---

# Part 9: Installation, Deployment & Testing

## 9.1 All-Module Test

```bash
cd axima
py test_all.py    # all-module integration test (52 items)
```

## 9.2 Per-Module Test Entry

```bash
python test_wire.py     # wire
py test_mem.py          # mem
py test_kit.py          # kit
py test_evolve.py       # evolve
python test_flux.py     # flux
python test_map.py      # map
python test_guard.py    # guard
python test_bench.py    # bench
python test_term.py     # term
python test_sim.py      # sim
```

## 9.3 Compression Engine Test

```bash
cd context-compress
cargo test --release    # Rust 23 tests
```

## 9.4 CI

`.github/workflows/ci.yml` runs: Python syntax + systems-engineering self-test + session format + webui API + agent core + Rust.

## 9.5 Deployment

```bash
# Single EXE (Windows)
release/axima.exe

# Installer
installer/Axima-Setup.exe

# WebUI
python webui/axima-webui.py

# Tray resident
python webui/axima_tray.py
```

---

# Part 10: FAQ

### Q1: `axima` command not found
```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Q2: Ollama connection failed
```bash
ollama serve
```
Or set `backend: "api"` in config.

### Q3: Tests fail
Tests involving real models (test_scenarios/test_agents) need Ollama running first; other tests don't.

### Q4: Module import fails
Confirm `axima_cli.py` adds all module paths to `sys.path` (top for-loop).

### Q5: WebUI won't open
Change port: `AXIMA_WEBUI_PORT=9000 python webui/axima-webui.py`

### Q6: Want to go deeper on a module
See that module's README; RT modules see `axima-rt-facts/all_facts.txt`; specs see `axima-spec/`.

---

## Appendix: Command Cheat Sheet

```bash
# Main entry
axima --help

# Compression
echo "..." | axima compress

# Memory
axima mem add "..." && axima mem search "..."

# Skill
axima skill list

# Evaluation
axima bench --file prompts.txt

# All tests
cd axima && py test_all.py
```

---

**Chinese version: `SERIES_TUTORIAL_CN.md` (fully independent Chinese document).**
