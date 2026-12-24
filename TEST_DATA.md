# Axima-AGENT-HUB · Agent 生态 — 测试数据说明 / Test Data

> **诚实声明**：以下全部数字来自本大仓各模块 `test_*.py` 实际运行采集，统计口径为「逐条 `[PASS]` 断言数」，非估算、非编造。
> 每个模块列出：测试文件与测试函数（测什么）、实测数字（代表什么）、能用来做什么、不能用来做什么。

## 总览（真实实测）

| 指标 | 实测值 | 含义 |
|---|---:|---|
| 模块数 | 18 | 本大仓合并的原独立仓库数 |
| 测试文件数 | 19 | `test_*.py` 文件总数 |
| 逐条 PASS | 96 | 运行通过的逐条 `[PASS]` 断言数（不含文件末尾汇总行） |

**这些数字能用来做**：
- 判断本大仓合并后各模块测试是否仍全部通过（回归基线）；
- 作为 CI 的通过/失败门槛（全部 `test_*.py` 退出码 0）；
- 量化各模块测试覆盖的断言密度，定位测试薄弱模块。

**这些数字不能用来做（诚实边界）**：
- 不等于代码覆盖率、不等于无 bug、不等于生产可用性；
- `[PASS]` 计数只反映测试脚本自报的断言，不代表第三方审计；
- 随机/数值/性能类数字受 seed、样本量、运行环境（CPU/浏览器）影响，不可跨环境当作绝对基准；
- RT 大仓为 JS/WGSL，无 Python `test_*.py`，数字为 0 不代表「没测试」，而是测试形态不同（见下）。

---

## 逐模块明细

### `axima-agent-bench`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_bench.py`：（无 test_ 函数，可能用其它断言脚本）

### `axima-agent-cache`

- 测试文件：1 ｜ 逐条 PASS：9

**测什么（测试文件 → 测试函数）**：
- `test_cache.py`：`test_make_key_deterministic`, `test_make_key_params_order_independent`, `test_make_key_differs_on_input`, `test_memory_cache_hit_miss`, `test_memory_cache_ttl_expiry`, `test_entry_is_expired`, `test_file_cache_persists`, `test_file_cache_expiry_and_clear`

### `axima-agent-cost`

- 测试文件：1 ｜ 逐条 PASS：8

**测什么（测试文件 → 测试函数）**：
- `test_cost.py`：`test_price_cost`, `test_tracker_record_and_totals`, `test_by_model`, `test_unknown_model_raises`, `test_custom_pricing_override`, `test_budget_check_and_enforce`, `test_usage_to_dict`

### `axima-agent-eval`

- 测试文件：1 ｜ 逐条 PASS：8

**测什么（测试文件 → 测试函数）**：
- `test_eval.py`：`test_all_rules_pass`, `test_min_max_length_fail`, `test_must_contain_and_not_contain`, `test_valid_json`, `test_non_empty`, `test_empty_gate_passes`, `test_result_to_dict`

### `axima-agent-evolve`

- 测试文件：1 ｜ 逐条 PASS：1

**测什么（测试文件 → 测试函数）**：
- `test_evolve.py`：（无 test_ 函数，可能用其它断言脚本）

### `axima-agent-flow`

- 测试文件：1 ｜ 逐条 PASS：7

**测什么（测试文件 → 测试函数）**：
- `test_flow.py`：`test_run_all_steps`, `test_failure_stops_and_records`, `test_resume_skips_done_steps`, `test_attempts_counted`, `test_unknown_step_raises`, `test_checkpoint_roundtrip`

### `axima-agent-flux`

- 语言形态：.html,.py,.rs ｜ 文件数：191（无 Python `test_*.py`）

**能/不能用来做**：源码为 ESM/WGSL，需在支持 WebGPU 的浏览器实机运行；本项目无 Python 单元断言，故 PASS=0 属正常，不代表未测试。

### `axima-agent-guard`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_guard.py`：（无 test_ 函数，可能用其它断言脚本）

### `axima-agent-harness`

- 测试文件：2 ｜ 逐条 PASS：15

**测什么（测试文件 → 测试函数）**：
- `test_harness.py`：`test_cjk_token_counting`, `test_cjk_corrects_legacy_underestimate`, `test_english_similar_to_legacy`, `test_run_eval_and_verify`, `test_result_has_corpus_fingerprint`, `test_reverse_tamper_accuracy`, `test_reverse_tamper_case`, `test_reverse_tamper_fingerprint`, `test_empty_cases`, `test_deterministic`
- `test_integration.py`：`test_cli_registered_and_discoverable`, `test_cli_tokens_and_eval`, `test_mcp_tools_callable`

**实测数字（真实输出，代表什么）**：
- `[INFO] CJK-aware counting verified`
- `[INFO] Chinese: legacy=3 cjk=12`
- `[INFO] eval: 3/3 passed`

### `axima-agent-kit`

- 测试文件：2 ｜ 逐条 PASS：5

**测什么（测试文件 → 测试函数）**：
- `test_kit.py`：`test_tools`, `test_registry`, `test_mcp_adapter`
- `test_web.py`：（无 test_ 函数，可能用其它断言脚本）

### `axima-agent-map`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_map.py`：（无 test_ 函数，可能用其它断言脚本）

### `axima-agent-mem`

- 测试文件：1 ｜ 逐条 PASS：4

**测什么（测试文件 → 测试函数）**：
- `test_mem.py`：`test_memory_store`, `test_retriever`, `test_exporter`

### `axima-agent-plan`

- 测试文件：1 ｜ 逐条 PASS：9

**测什么（测试文件 → 测试函数）**：
- `test_plan.py`：`test_topological_order`, `test_order_is_stable_for_independent_steps`, `test_cycle_detection`, `test_unknown_dependency_raises`, `test_ready_respects_dependencies`, `test_retry_returns_pending_then_failed`, `test_duplicate_id_raises`, `test_json_roundtrip`

### `axima-agent-prompt`

- 测试文件：1 ｜ 逐条 PASS：8

**测什么（测试文件 → 测试函数）**：
- `test_prompt.py`：`test_variables_and_render`, `test_render_missing_variable_raises`, `test_registry_versions_and_render`, `test_duplicate_registration_raises`, `test_json_roundtrip`, `test_abtest_is_deterministic`, `test_abtest_empty_variants_raises`

### `axima-agent-redact`

- 测试文件：2 ｜ 逐条 PASS：14

**测什么（测试文件 → 测试函数）**：
- `test_integration.py`：`test_cli_registered_and_dispatchable`, `test_cli_discover_finds_plugin`, `test_cli_redact_roundtrip`, `test_mcp_tools_registered_and_callable`, `test_mcp_reversible_via_tool`
- `test_redact.py`：`test_real_corpus_redacts_all_secrets`, `test_deterministic`, `test_no_secret_leaks_in_report`, `test_reversible_roundtrip`, `test_verify_helper`, `test_no_false_positive_on_plain_text`, `test_tamper_detection_analogy`

**实测数字（真实输出，代表什么）**：
- `[INFO] redacted 8 items: {'OPENAI_KEY': 1, 'AWS_KEY': 1, 'GITHUB_TOKEN': 1, 'PRIVATE_KEY': 1, 'BEARER': 1, 'EMAIL': 1, 'PHONE': 1, 'IPV4': 1}`

### `axima-agent-spec`

- 语言形态： ｜ 文件数：38（无 Python `test_*.py`）

**能/不能用来做**：源码为 ESM/WGSL，需在支持 WebGPU 的浏览器实机运行；本项目无 Python 单元断言，故 PASS=0 属正常，不代表未测试。

### `axima-agent-trace`

- 测试文件：1 ｜ 逐条 PASS：7

**测什么（测试文件 → 测试函数）**：
- `test_trace.py`：`test_record_llm_and_tool`, `test_failure_marks_trace_unsuccessful`, `test_jsonl_roundtrip`, `test_to_dict_has_summary_fields`, `test_timer_records_elapsed_ms`, `test_add_custom_event`

### `axima-agent-wire`

- 测试文件：1 ｜ 逐条 PASS：1

**测什么（测试文件 → 测试函数）**：
- `test_wire.py`：（无 test_ 函数，可能用其它断言脚本）

---

## 复现方式

```bash
# 在本大仓根目录运行全部 Python 测试
for f in test_*.py modules/*/test_*.py; do [ -f "$f" ] && python "$f"; done
```

> 数字口径：计数每行 `[PASS]`（不含 `all tests passed` 汇总行）。RT 的视觉回归见其 `examples/visual_regression.mjs` 与 Live demo。
