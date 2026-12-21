# Axima Full Series Gap Analysis (English Edition)

> User asked: "Does our series still have anything missing?"
> Based on **GitHub live data** (2026-12-21) + source review of 12 Agent modules and 22 RT modules.
> Honest, no sugar-coating. Chinese version: `SERIES_GAPS_CN.md` (fully separate).
> Model capability excluded (user's own choice); only computer/engineering aspects.

---

## 0. Live Data First (Factual Basis)

I queried 11 main repos directly via GitHub API:

| Repo | CI workflows | Releases | License | Open Issues | Stars | README |
|---|---:|---:|---|---:|---:|---|
| axima-agent | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-flux | **1** | 0 | **MIT** | 0 | 0 | ✅ |
| axima-agent-wire | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-mem | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-kit | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-evolve | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-map | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-guard | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-bench | 0 | 0 | none | 0 | 0 | ✅ |
| axima-agent-spec | 0 | 0 | none | 0 | 0 | ✅ |
| Axima-RT | **1** | 0 | none | 0 | 1 | ✅ |

**Four hard facts directly from the data**:
1. **Only 2 of 11 repos have CI** (flux + RT); the other 9 have zero automated quality gates.
2. **Zero releases across all 11 repos** — no formal versions, no CHANGELOG, no semantic versioning.
3. **Only 1 of 11 repos has a License** (flux, MIT); the rest legally "all rights reserved" — others dare not use it.
4. **Stars are almost all 0** (RT has 1) — the series has technology but no community awareness; Issues are all 0 (possibly closed, no external feedback channel).

These are **adoption hard blockers**, unrelated to how good the code is.

---

## 1. Engineering Infrastructure Gaps (Most Adoption-Critical)

### 1. Missing License (★★★★★)
10/11 repos have no LICENSE file. Legally this means "all rights reserved" — others have **no right to legally use/modify/distribute**.
**Do**: add MIT (or Apache-2.0) LICENSE to every repo, state it in README.
**Cost**: very low (one file per repo). **Benefit**: removes adoption blocker. **Do first.**

### 2. Insufficient CI Coverage (★★★★★)
Only flux + RT have CI. The other 9 modules (wire/mem/kit/evolve/map/guard/bench/agent/spec) have no automated verification.
There are local tests (`test_all.py`, 52 items), but without CI it's "change and hope nothing broke".
**Do**: a unified CI workflow template, copied to every repo (running that module's test_*.py).

### 3. Missing Release / Version Management (★★★★☆)
Zero releases, no version numbers, no CHANGELOG. Users can't know "which version fixed what" nor lock a stable version.
**Do**: semantic versioning (v0.x.y) + tags + release notes + CHANGELOG.md.

### 4. Issues Closed / No Feedback Channel (★★★★☆)
All 0 open issues. If intentionally closed (like DSH), external users have nowhere to report bugs or request features.
**Do**: enable Issues + provide discussion / feedback templates.

### 5. Missing Unified Install Experience (★★★★☆)
Installing the full series means manually cloning multiple repos + manually adding `sys.path` (module names have hyphens, imports must be flat).
No `pip install axima`, no unified package, no dependency declarations (pyproject.toml).
**Do**:
- Short term: `install.sh` / `install.ps1` for one-command clone + PATH setup
- Mid term: unified PyPI package (namespace package `axima.*`) to solve hyphenated dir names
- Long term: decouple hyphenated naming, use legal package names

---

## 2. Quality Engineering Gaps

### 6. Coverage Gate (★★★★☆)
Tests exist but no coverage threshold. `test_all.py` says 52 items, `overview.md` says 80+ — inconsistent numbers reflect no unified coverage measurement.
**Do**: `coverage.py` + per-module minimum coverage (e.g. 70%), enforced in CI.

### 7. Performance Benchmark Gate (★★★☆☆)
The compression engine has benchmarks (Compact-Bench 81.6% data), but no CI performance regression detection.
**Do**: baseline record + fail on threshold breach (cf. DSH benchmark gate).

### 8. Missing Snapshot Tests (★★★☆☆)
Compression output relies on manual asserts; format changes can't be quickly verified.
**Caution**: DSH postmortem warns snapshots can freeze bugs as expected output — periodic manual review needed.
**Do**: golden tests + periodic review.

---

## 3. Reliability Gaps

### 9. Process-Level Crash Recovery (★★★★☆)
`SessionManager` has an interrupted flag + manual `--load` recovery; WebUI has no auto-recovery.
After a process crash and restart, the user must manually `--load` rather than having state rebuilt automatically.
**Do**: read `~/.axima/last_state.json` on startup for atomic restore.

### 10. Incremental Session Storage (★★★☆☆)
`save_session` rewrites the whole file every time. Long sessions (thousands of messages) waste I/O and are fragile on crash.
**Do**: append-only JSONL + periodic snapshots + atomic write (temp file + rename).

### 11. trace ID Propagation (★★★☆☆)
Telemetry records events but no trace ID links "one request → multiple model/tool calls".
Debugging complex Agent execution paths is hard.
**Do**: generate trace_id at `/api/chat` entry, propagate to all events.

---

## 4. Ecosystem & Architecture Gaps

### 12. Plugin Sandbox Isolation (★★★★☆)
`PluginMarket` supports JSON-declared plugins + hot reload, but only executes built-in actions (echo), no third-party code execution.
Opening third-party plugins requires isolation (subprocess / WASM), otherwise security risk.

### 13. Cross-Language Contract Auto-Verification (★★★☆☆)
`axima-spec` defines 5 format contracts, but whether Python / JS implementations satisfy them is not automatically verified.
**Do**: contract tests that read the spec and generate test cases across module implementations.

### 14. RT Modules Disconnected from Agent Ecosystem (★★★☆☆)
The 22 RT modules are standalone JS rendering libraries, with no integration with the Agent / compression ecosystem.
The "compression as a service" vision includes rendering-scene context management, but currently the two lines are unrelated.
**Do**: connect RT scene state to compression/memory (e.g. compress scene descriptions, remember render params).

### 15. Missing Module Composition API (★★★☆☆)
Modules work standalone, but composing them requires hand-written glue code (as in Part 8 of the tutorial).
No unified `AximaClient` / facade to initialize all modules in one shot.
**Do**: provide a facade API — one-line init + injection.

### 16. Plugin Dependency Resolution (★★☆☆☆)
Plugins are independent JSON, no `depends` field, no load order / version resolution. Needed for ecosystem scale.

---

## 5. Community & Adoption Gaps

### 17. Near-Zero Industry Awareness (★★★★☆)
Almost zero stars, no benchmark paper, no adoption cases. There's real technical innovation but "nobody knows".
**Do**: public reproducible benchmark (scripts + data), tech blog, GitHub Discussions.

### 18. Docs Complete but Scattered (★★★☆☆)
Tutorials are done (full-series CN/EN, 769 lines each), but spread across repos, no unified docs site.
No auto-generated API reference, no ADR (architecture decision records).
**Do**: mkdocs / docsify site + pdoc API reference + `docs/adr/`.

### 19. Benchmark Reproducibility (★★★☆☆)
81.6% detail retention is official data, but outsiders can't reproduce it with one command.
**Do**: `make benchmark` one-command run + publish result JSON.

---

## 6. ROI-Ranked Action Plan

| Priority | Item | Cost | Benefit |
|---|---|---|---|
| 1 | Add MIT License to 10 repos | very low | remove adoption blocker |
| 2 | Unified CI to 9 repos | low | quality gates |
| 3 | Release + CHANGELOG | low | version traceability |
| 4 | Enable Issues + docs site | low | community entry |
| 5 | Unified install script | medium | lower barrier |
| 6 | Crash recovery + incremental storage | medium | user experience |
| 7 | Coverage gate + perf gate | medium | regression prevention |
| 8 | trace ID + facade API | medium | observability / usability |
| 9 | Plugin sandbox + contract tests | high | ecosystem foundation |
| 10 | RT + Agent integration | high | series closed loop |

---

## 7. Honest Conclusion

The Axima series has a **solid technical foundation**:
- compression has real innovation (verifiable, zero-cost, accurate CJK)
- 12 Agent modules + 22 RT modules cover a wide range
- tutorials are now complete (full-series CN/EN)

But the **"engineering periphery" is clearly lacking**: License / CI / Release / Issues — the "non-code but important" things — are almost all missing.
These are **adoption barriers**, not technical depth problems — fix them and it goes from "tech project" to "usable product".

> Best to do first: **items 1-4** (License / CI / Release / Issues) — low cost, high benefit, all batch-automatable.
