# Axima Complete User Tutorial (English Edition)

> This is a detailed step-by-step tutorial. Every step works on Windows 11 / macOS / Linux.
> This tutorial is English-only; for the Chinese version see `TUTORIAL_CN.md`.
> Applies to: Axima-Flux (compression engine) + Axima-agent (three-scenario agents) + WebUI.

---

## Table of Contents

1. [Understanding the Axima Series](#1-understanding-the-axima-series)
2. [Installation and Setup](#2-installation-and-setup)
3. [First Launch: The 3-Step Wizard](#3-first-launch-the-3-step-wizard)
4. [CLI Complete Guide](#4-cli-complete-guide)
5. [WebUI Complete Guide](#5-webui-complete-guide)
6. [Three Independent Agents](#6-three-independent-agents)
7. [Context Compression](#7-context-compression)
8. [Plugin Market and Hot Reload](#8-plugin-market-and-hot-reload)
9. [Multi-Agent Collaboration and Task Board](#9-multi-agent-collaboration-and-task-board)
10. [Systems Engineering Capabilities](#10-systems-engineering-capabilities)
11. [Observability and Telemetry](#11-observability-and-telemetry)
12. [Desktop Tray](#12-desktop-tray)
13. [Session Format and Migration](#13-session-format-and-migration)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Understanding the Axima Series

Axima is a "verifiable context compression engine + lightweight agent" series. Core components:

| Component | Path | Purpose |
|---|---|---|
| Axima-Flux | `context-compress/` | Rust compression engine + Python wrapper + WebUI + Agent |
| Axima-agent | `axima/axima-agent/` | Planning / hooks / routing for the three-scenario agents |
| axima-rt-* | 22 GitHub repos | Real-time rendering modules (BVH, path tracing, etc.) |
| Other modules | `axima/` | mem/evolve/flux/guard/kit/map/bench/wire/sim/term/spec |

**Core advantage**: zero-model, zero-cost, verifiable deterministic compression. Decisions/todos/facts are preserved as `[Decision]/[Todo]/[Fact]` structures.

**Positioning**: not a Claude Code replacement, but a "compression kernel + lightweight agent". Model capability is determined by the model you choose.

---

## 2. Installation and Setup

### 2.1 Prerequisites

- Python 3.10+ (3.12 recommended)
- Optional: Rust (build the Rust engine); Ollama (local models); API key (cloud models)

Check Python:

```bash
python --version
```

### 2.2 Get the Code

```bash
git clone https://github.com/alanchan-io/axima-agent-flux.git
cd axima-agent-flux
```

### 2.3 Install the CLI Launcher

The project provides Bash / CMD / PowerShell launchers in `~/.local/bin/`:

```bash
# macOS / Linux / WSL: add to ~/.bashrc or ~/.zshrc
export PATH="$HOME/.local/bin:$PATH"

# Verify
axima --help
```

Windows users use `axima.cmd` (CMD) or `axima.ps1` (PowerShell).

### 2.4 Configure the Model

Config file: `agent/config.json`:

```json
{
  "backend": "api",
  "api_base_url": "https://api.pateway.ai/v1",
  "api_key": "your-key",
  "api_model": "deepseek-v4.1-flash",
  "compress_threshold": 8000,
  "thinking_level": "high"
}
```

- `backend: "api"` → cloud API (requires api_key)
- `backend: "ollama"` → local Ollama (zero cost, no key)

Interactive setup:

```bash
python agent/offline_agent.py --api-setup
```

**Security**: api_key is stored locally only, automatically redacted in telemetry, never uploaded.

---

## 3. First Launch: The 3-Step Wizard

On first launch WebUI shows a 3-step wizard:

**Step 1: Language** — Traditional Chinese / Simplified Chinese / English.

**Step 2: API** — Base URL, API Key, model name.
- Leave API Key blank → automatically switch to local Ollama
- Note: key is stored locally only, never uploaded

**Step 3: Default Agent** — Coding / Daily / Office assistant.

Click "Start" to finish. The wizard writes config and remembers your choice. It won't show again.

Skip the wizard:

```bash
# URL parameter
http://127.0.0.1:8765/?skip=1
```

---

## 4. CLI Complete Guide

List all commands:

```bash
axima --help
```

8 subcommands: `agent` `web` `skill` `mem` `compress` `bench` `tool` `gui`.

### 4.1 agent — Start a Conversation Agent

```bash
axima agent coding     # coding assistant
axima agent daily      # daily assistant
axima agent office     # office assistant
```

Type messages directly. `quit` exits. Special commands: `save` (save session), `stats` (statistics), `scenario daily|coding|office` (switch scenario).

### 4.2 web — Web Access

```bash
axima web fetch https://example.com
axima web search "Rust B+ tree"
```

### 4.3 skill — Skill Management

```bash
axima skill list     # list skills
axima skill add      # add a skill
axima skill match    # match a skill
axima skill stats    # statistics
```

### 4.4 mem — Memory Store

```bash
axima mem add "user prefers Rust"    # add memory
axima mem search "Rust"             # search
axima mem list                      # list
axima mem stats                     # statistics
```

### 4.5 compress — Context Compression

Read from stdin and compress:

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

### 4.6 bench — Evaluation

```bash
axima bench --file prompts.txt
```

### 4.7 tool — Tool List

```bash
axima tool list
```

### 4.8 gui — Graphical Interface

```bash
axima gui
```

Note: tkinter GUI may be unavailable under WSL; it will suggest using Windows CMD/PowerShell.

---

## 5. WebUI Complete Guide

### 5.1 Start

```bash
python webui/axima-webui.py
```

Default address `http://127.0.0.1:8765`, browser opens automatically. Change port:

```bash
AXIMA_WEBUI_PORT=9000 python webui/axima-webui.py
```

### 5.2 Layout

- **Sidebar**: Agent switch (coding/daily/office), projects, history, settings
- **Top bar**: current agent, token count, context progress bar, compress button
- **Chat area**: message bubbles, execution timeline, collapsible reasoning block
- **Input box**: slash commands, model/effort/permission/folder dropdowns, attach button

### 5.3 Send a Message

1. Type a message in the input box
2. Press `Ctrl+Enter` to send (or click the ↑ button)
3. While waiting, staged status shows (thinking → running tools → integrating)
4. When done, an execution timeline (tool calls, args, results, duration) and the final reply appear

### 5.4 Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+Enter` | Send message |
| `Ctrl+K` | Focus input box |
| `↑` / `↓` | Browse sent-message history |
| `Esc` | Close dialogs/dropdowns |
| `/` | Trigger slash command completion |
| `Tab` | Complete selected slash command |

### 5.5 Slash Commands

Type `/` in the input box to see the command list:

- `/compact` — compress current conversation
- `/undo` — undo the last turn
- `/new` — new session
- `/agent daily|coding|office` — switch scenario
- `/model` — model selection
- `/parallel q1|q2` — parallel questions
- `/modules` — list modules
- `/moduletest` — test all modules
- `/help` — all commands

### 5.6 Execution Timeline and Reasoning

When the agent runs tools, an "AGENT execution" card appears in the chat. Expand it to see each step:
- Tool name and arguments
- Returned result (truncated to 400 chars)
- Duration
- Whether pruned / overflow-recovered

If the model returns reasoning content, a "◇ Reasoning" collapsible block appears; click to expand.

---

## 6. Three Independent Agents

The three agents have independent system prompts, workflows, and rules, assembled by `agents/loader.py`.

### 6.1 Coding Assistant

- Tools: `read_file` `write_file` `append_file` `list_dir` `search_files` `run_cmd` `web_fetch` `web_search` `web_api`
- Workflow: understand requirements → decide if tools needed → plan → apply changes → verify → report
- Rules: read before write, minimal changes, no guessing, always verify, local execution
- Temperature: 0.2 (more deterministic)

### 6.2 Daily Assistant

- Tools: file tools + `web_note` + web tools (no `run_cmd`)
- Workflow: understand intent → check memory → take action → reply concisely
- Rules: friendly and concise, no fabrication, **memory continuity** (proactively save preferences), privacy boundary
- Temperature: 0.4 (more natural)

### 6.3 Office Assistant

- Tools: file tools + `web_note` + web tools
- Workflow: understand requirements → gather information → draft → format → save
- Rules: structured output, no fabricated data (use placeholders), ask when incomplete, professional tone
- Temperature: 0.3

Switch by clicking the agent tab or using `/agent`.

---

## 7. Context Compression

### 7.1 What is Verifiable Compression

Traditional compression uses a model to generate a summary — paid every time, no fidelity guarantee. Axima uses a deterministic algorithm:
- Score competition + dual-channel retention + dedup + revoke detection
- Structured output `[Decision]/[Todo]/[Fact]`
- Verifiable report: dropped_count / compression_ratio

### 7.2 Manual Compression

WebUI: click the ▤ button in the top bar, or type `/compact`.

CLI: `echo "..." | axima compress`.

### 7.3 Automatic Compression

Automatic compression triggers when tokens exceed `compress_threshold` (default 8000). Config:

```json
"compress_threshold": 8000
```

### 7.4 Tool Result Pruning

Oversized tool results (>8192 chars) are pruned head/middle/tail first: keep first 4096 + last 1024, elide the middle. Often enough to skip compression entirely.

### 7.5 Overflow Recovery

If the model returns a `CONTEXT_WINDOW_EXCEEDED`-type error, the system automatically compresses and retries once. The execution timeline shows an "overflow recovery" step.

---

## 8. Plugin Market and Hot Reload

### 8.1 Plugin Format

A plugin is a `plugins/<name>.json` file:

```json
{
  "cmd": "/hello",
  "desc": "Example plugin",
  "action": "echo",
  "params": {"text": "Hello!"},
  "enabled": true
}
```

### 8.2 Built-in Plugins

The catalog has three examples: `hello` / `wordcount` / `timestamp`.

### 8.3 Manage via API

```bash
# List plugins
curl http://127.0.0.1:8765/api/plugins

# Install
curl -X POST http://127.0.0.1:8765/api/plugin \
  -H "Content-Type: application/json" \
  -d '{"action":"install","name":"hello"}'

# Disable / enable / uninstall
curl -X POST http://127.0.0.1:8765/api/plugin \
  -H "Content-Type: application/json" -d '{"action":"disable","name":"hello"}'
```

### 8.4 Hot Reload

File changes in the plugin directory are detected automatically (mtime signature), no restart needed. Disabling only marks `enabled: false` — the file is kept and can be restored any time.

---

## 9. Multi-Agent Collaboration and Task Board

### 9.1 Parallel Dispatch

`agent/multi_agent.py` dispatches a task to three scenario agents in parallel, then synthesizes:

```bash
python agent/multi_agent.py "analyze this task from daily, coding, and office perspectives"
```

### 9.2 Plan-Act Planning

`axima/axima-agent/plan_act.py` provides a DAG task graph: read-only planning first, then step-by-step execution.

### 9.3 Shared Task Board (TeamBoard)

`agent_engine.TeamBoard` provides a shared task DAG with owner / blockedBy / CAS revision:

```bash
# View the board
curl http://127.0.0.1:8765/api/team

# Add a task
curl -X POST http://127.0.0.1:8765/api/team/task \
  -H "Content-Type: application/json" \
  -d '{"id":"t1","title":"read file","owner":"coding"}'
```

CAS revision prevents lost concurrent updates: claim/complete operations carry `expected_revision`; mismatches are rejected.

---

## 10. Systems Engineering Capabilities

`agent/agent_engine.py` provides 5+1 capabilities, wired into WebUI:

| Capability | Purpose |
|---|---|
| EventLog | Append-only log, compaction checkpoints, replay/rewind (reversibility) |
| ToolPruner | Tool-result head/middle/tail pruning |
| OverflowGuard | Overflow recovery loop |
| RepeatGuard | Repeated tool-call reminder (loop hygiene) |
| HookBus | Priority + waterfall veto/rewrite + revocation |
| TeamBoard | Shared task DAG + CAS |

Run self-test:

```bash
python agent/agent_engine.py
```

---

## 11. Observability and Telemetry

`webui/telemetry.py` provides otel-style telemetry:

- **Batch event channel**: structured events, auto-flush at 50 events
- **Byte-capped log channel**: `.telemetry.jsonl`, 1MB cap, newest kept on overflow
- **Redaction**: API keys / tokens / passwords automatically masked
- **Environment snapshot**: platform, Python version, shell, sandbox flag

Check status:

```bash
curl http://127.0.0.1:8765/api/telemetry
```

Telemetry is stored locally only, never uploaded.

---

## 12. Desktop Tray

The tray keeps running even after you close the browser:

```bash
python webui/axima_tray.py
```

Menu: Open WebUI / Copy URL / Quit.

Requires pystray + Pillow:

```bash
pip install pystray Pillow
```

If not installed, it gracefully degrades to tray-less mode, still starts the service, and prints the install hint.

Start WebUI only (no tray):

```bash
python webui/axima_tray.py --no-tray
```

---

## 13. Session Format and Migration

Session format versioning (`webui/session_format.py`):

- Current version: `SESSION_FORMAT_VERSION = 2`
- Legacy format (V1, no version field) auto-migrates to V2 on load
- Migration keeps provenance: `migrated_from` / `migrated_at`

V2 adds: unified meta structure, turn field on messages, evidence_tag.

Run self-test:

```bash
python webui/session_format.py
```

---

## 14. Troubleshooting

### Q1: Model returns empty reply

Reasoning models (e.g. deepseek-v4.1-flash) may put content in reasoning_content. The system has a fallback extraction, so this is rare. If it still happens, check the `disable_thinking` setting.

### Q2: Ollama connection failed

Make sure Ollama is running:

```bash
ollama serve
```

Or switch to `backend: "api"` in config.

### Q3: Tests fail

`test_scenarios.py` / `test_agents.py` call real models — start Ollama first. Other tests don't need a model.

### Q4: `axima` command not found

Make sure `~/.local/bin` is in PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

### Q5: WebUI won't open

Check if the port is occupied:

```bash
AXIMA_WEBUI_PORT=9000 python webui/axima-webui.py
```

### Q6: Plugin changes not taking effect

The plugin directory hot-reloads, but if there's a cache delay, call `/api/plugins` to trigger a reload.

---

## Appendix: Testing

```bash
# Systems engineering self-test
python agent/agent_engine.py

# Plugin market self-test
python agent/plugin_market.py

# Telemetry self-test
python webui/telemetry.py

# Session format self-test
python webui/session_format.py

# WebUI API tests (no real model needed)
python webui/test_new_api.py

# Agent core tests
python agent/test_agent.py
python agent/test_p1.py
python agent/test_p2.py

# Rust engine tests
cargo test --release
```

---

**For the complete Chinese tutorial, see `TUTORIAL_CN.md`.**
