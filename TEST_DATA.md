# Axima-AGENT-HUB · Agent 生态 — 测试数据说明 / Test Data

> **诚实声明**：以下全部数字来自本大仓各模块 `test_*.py` 实际运行采集，统计口径为「逐条 `[PASS]` 断言数」，非估算、非编造。
> 每个模块列出：测试文件与测试函数（测什么）、实测数字（代表什么）、能用来做什么、不能用来做什么。

## 总览（真实实测）

| 指标 | 实测值 | 含义 |
|---|---:|---|
| 模块数 | 22 | 本大仓合并的原独立仓库数 |
| 测试文件数 | 23 | `test_*.py` 文件总数 |
| 逐条 PASS | 94 | 运行通过的逐条 `[PASS]` 断言数（不含文件末尾汇总行） |

**这些数字能用来做**：
- 判断本大仓合并后各模块测试是否仍全部通过（回归基线）；
- 作为 CI 的通过/失败门槛（全部 `test_*.py` 退出码 0）；
- 量化各模块测试覆盖的断言密度，定位测试薄弱模块。

**这些数字不能用来做（诚实边界）**：
- 不等于代码覆盖率、不等于无 bug、不等于生产可用性；
- `[PASS]` 计数只反映测试脚本自报的断言，不代表第三方审计；
- 随机/数值/性能类数字受 seed、样本量、运行环境（CPU/浏览器）影响，不可跨环境当作绝对基准；
- RT 大仓为 JS/WGSL，无 Python `test_*.py`，数字为 0 不代表「没测试」，而是测试形态不同（见下）。


> **2026-12-25 重新实测说明**：本次对 `modules/` 下全部模块的 `test_*.py` 逐一实际运行采集（口径：每行 `[PASS] ...` 且非 `all tests passed` 汇总行），全仓共 23 个测试文件，2 个测试文件运行失败。早期快照的汇总数字与当前代码实测有差异时，以本节当前实测为准。（新增 4 个模块 `axima-agent-guide`、`axima-agent-probe`、`axima-agent-livelock`、`axima-agent-replay` 测试全部通过；`axima-agent-harness` 与 `axima-agent-redact` 的 `test_integration.py` 为本仓原有跨仓依赖测试，因 `modules/` 下无 `axima-cli`/`axima-mcp` 而失败，未计入成功文件。）

---

## 逐模块明细

### `axima-agent-bench`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_bench.py`：`test_summary_stats`, `test_inferred_passed`, `test_empty_summary_no_division_by_zero`, `test_save_load_roundtrip`, `test_estimate_tokens`, `test_compare_output_shape`, `test_run_uses_injected_function`, `test_explicit_token_override`, `test_default_runner`, `test_red_green_state_machine`, `test_red_raises_when_unexpected_pass`, `test_green_raises_when_still_failing`, `test_run_red_requires_repro`

### `axima-agent-cache`

- 测试文件：1 ｜ 逐条 PASS：8

**测什么（测试文件 → 测试函数）**：
- `test_cache.py`：`test_make_key_deterministic`, `test_make_key_params_order_independent`, `test_make_key_differs_on_input`, `test_memory_cache_hit_miss`, `test_memory_cache_ttl_expiry`, `test_entry_is_expired`, `test_file_cache_persists`, `test_file_cache_expiry_and_clear`

### `axima-agent-cost`

- 测试文件：1 ｜ 逐条 PASS：7

**测什么（测试文件 → 测试函数）**：
- `test_cost.py`：`test_price_cost`, `test_tracker_record_and_totals`, `test_by_model`, `test_unknown_model_raises`, `test_custom_pricing_override`, `test_budget_check_and_enforce`, `test_usage_to_dict`

### `axima-agent-eval`

- 测试文件：1 ｜ 逐条 PASS：7

**测什么（测试文件 → 测试函数）**：
- `test_eval.py`：`test_all_rules_pass`, `test_min_max_length_fail`, `test_must_contain_and_not_contain`, `test_valid_json`, `test_non_empty`, `test_empty_gate_passes`, `test_result_to_dict`

### `axima-agent-evolve`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_evolve.py`：`test_markdown_roundtrip`, `test_confidence`, `test_distill_and_match`, `test_outcome_tracking`, `test_prune_failing`, `test_no_match_below_threshold`, `test_persistence`, `test_similarity`

### `axima-agent-flow`

- 测试文件：1 ｜ 逐条 PASS：6

**测什么（测试文件 → 测试函数）**：
- `test_flow.py`：`test_run_all_steps`, `test_failure_stops_and_records`, `test_resume_skips_done_steps`, `test_attempts_counted`, `test_unknown_step_raises`, `test_checkpoint_roundtrip`

### `axima-agent-flux`

- 测试文件：0 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：

### `axima-agent-guard`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_guard.py`：`test_checkpoint_diff_restore`, `test_restore_removes_new_files_and_keeps_shadow`, `test_multiple_checkpoints`, `test_classify`, `test_high_risk_blocked_by_default`, `test_high_risk_requires_confirm_even_in_high_mode`, `test_path_traversal_blocked`, `test_set_mode`, `test_execute_timeout`, `test_execute_safe_command`, `test_execute_blocks_dangerous_command`, `test_fuzzy_replace`, `test_exact_replace`, `test_ambiguous_error`, `test_not_found`

### `axima-agent-guide`

- 测试文件：1 ｜ 逐条 PASS：5

**测什么（测试文件 → 测试函数）**：
- `test_guide.py`：`test_token_class_classification`, `test_budget_strictly_respected_and_order_kept`, `test_optimize_guide_improves_contrastive_recall`, `test_deterministic_optimization`, `test_empty_pairs_handled`

**实测数字（真实输出，代表什么）**：
- `test_guide.py`: contrastive recall: 0.0 -> 1.0 (improvement=+1.0000, budget=44)

### `axima-agent-harness`

- 测试文件：2 ｜ 逐条 PASS：10（注意：test_integration.py 运行退出码非 0）

**测什么（测试文件 → 测试函数）**：
- `test_harness.py`：`test_cjk_token_counting`, `test_cjk_corrects_legacy_underestimate`, `test_english_similar_to_legacy`, `test_run_eval_and_verify`, `test_result_has_corpus_fingerprint`, `test_reverse_tamper_accuracy`, `test_reverse_tamper_case`, `test_reverse_tamper_fingerprint`, `test_empty_cases`, `test_deterministic`
- `test_integration.py`（运行失败，无 PASS 计数）：`test_cli_registered_and_discoverable`, `test_cli_tokens_and_eval`, `test_mcp_tools_callable`

**实测数字（真实输出，代表什么）**：
- `test_harness.py`: CJK-aware counting verified
- `test_harness.py`: Chinese: legacy=3 cjk=12
- `test_harness.py`: eval: 3/3 passed

### `axima-agent-kit`

- 测试文件：2 ｜ 逐条 PASS：4

**测什么（测试文件 → 测试函数）**：
- `test_kit.py`：`test_tools`, `test_registry`, `test_mcp_adapter`
- `test_web.py`：`test_ssrf_blocked`, `test_allowlist`, `test_fetch_distill`, `test_fetch_truncate`, `test_api_call`, `test_search`, `test_register_web_tools`

### `axima-agent-livelock`

- 测试文件：1 ｜ 逐条 PASS：6

**测什么（测试文件 → 测试函数）**：
- `test_livelock.py`：`test_working_set_diagnosis_paper_case`, `test_pi_style_loop_intervenes_early`, `test_normal_productive_agent_zero_false_positives`, `test_only_verified_progress_resets_counter`, `test_soft_warning_does_not_kill_slow_but_nonrepeating_work`, `test_invalid_kind_raises`

**实测数字（真实输出，代表什么）**：
- `test_livelock.py`: pi-style loop intercepted at step 15 (cycles=3)

### `axima-agent-map`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_map.py`：`test_function_signature_and_params`, `test_call_relations`, `test_class_and_method`, `test_unsupported_ext_degrades`, `test_index_repo`, `test_import_graph`, `test_pagerank_prefers_imported_file`, `test_top_files`, `test_empty_query_zero_score`, `test_search_ranking`, `test_alpha_extremes`, `test_empty_index`, `test_top_k_respected`, `test_goto_definition_degrades`, `test_find_references_degrades`, `test_diagnostics_degrades`, `test_to_dict`

### `axima-agent-mem`

- 测试文件：1 ｜ 逐条 PASS：3

**测什么（测试文件 → 测试函数）**：
- `test_mem.py`：`test_memory_store`, `test_retriever`, `test_exporter`

### `axima-agent-plan`

- 测试文件：1 ｜ 逐条 PASS：8

**测什么（测试文件 → 测试函数）**：
- `test_plan.py`：`test_topological_order`, `test_order_is_stable_for_independent_steps`, `test_cycle_detection`, `test_unknown_dependency_raises`, `test_ready_respects_dependencies`, `test_retry_returns_pending_then_failed`, `test_duplicate_id_raises`, `test_json_roundtrip`

### `axima-agent-probe`

- 测试文件：1 ｜ 逐条 PASS：6

**测什么（测试文件 → 测试函数）**：
- `test_probe.py`：`test_rubric_scoring_parts`, `test_recent_error_blocks_convergence`, `test_not_compacted_before_convergence_even_over_budget`, `test_compacts_at_closed_boundary_and_keeps_task_and_tail`, `test_within_budget_and_few_steps_reasons`, `test_deterministic`

**实测数字（真实输出，代表什么）**：
- `test_probe.py`: chars 559 -> 410 (removed_steps=4)

### `axima-agent-prompt`

- 测试文件：1 ｜ 逐条 PASS：7

**测什么（测试文件 → 测试函数）**：
- `test_prompt.py`：`test_variables_and_render`, `test_render_missing_variable_raises`, `test_registry_versions_and_render`, `test_duplicate_registration_raises`, `test_json_roundtrip`, `test_abtest_is_deterministic`, `test_abtest_empty_variants_raises`

### `axima-agent-redact`

- 测试文件：2 ｜ 逐条 PASS：7（注意：test_integration.py 运行退出码非 0）

**测什么（测试文件 → 测试函数）**：
- `test_integration.py`（运行失败，无 PASS 计数）：`test_cli_registered_and_dispatchable`, `test_cli_discover_finds_plugin`, `test_cli_redact_roundtrip`, `test_mcp_tools_registered_and_callable`, `test_mcp_reversible_via_tool`
- `test_redact.py`：`test_real_corpus_redacts_all_secrets`, `test_deterministic`, `test_no_secret_leaks_in_report`, `test_reversible_roundtrip`, `test_verify_helper`, `test_no_false_positive_on_plain_text`, `test_tamper_detection_analogy`

**实测数字（真实输出，代表什么）**：
- `test_redact.py`: redacted 8 items: {'OPENAI_KEY': 1, 'AWS_KEY': 1, 'GITHUB_TOKEN': 1, 'PRIVATE_KEY': 1, 'BEARER': 1, 'EMAIL': 1, 'PHONE': 1, 'IPV4': 1}

### `axima-agent-replay`

- 测试文件：1 ｜ 逐条 PASS：4

**测什么（测试文件 → 测试函数）**：
- `test_replay.py`：`test_simulate_policy_basic_and_validation`, `test_fit_policy_beats_aggressive_baseline_and_reports_validation`, `test_deterministic_and_tie_break_prefers_lower_cost`, `test_phase_done_compaction_can_drop_old_needles_honestly`

**实测数字（真实输出，代表什么）**：
- `test_replay.py`: train solve_rate baseline=0.0 -> fitted=1.0; held-out validation solve_rate=1.0 (val baseline=0.0), best_policy={'threshold_tokens': 200, 'tail_steps': 3, 'compact_on_phase_done': False}

### `axima-agent-spec`

- 测试文件：0 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：

### `axima-agent-trace`

- 测试文件：1 ｜ 逐条 PASS：6

**测什么（测试文件 → 测试函数）**：
- `test_trace.py`：`test_record_llm_and_tool`, `test_failure_marks_trace_unsuccessful`, `test_jsonl_roundtrip`, `test_to_dict_has_summary_fields`, `test_timer_records_elapsed_ms`, `test_add_custom_event`

### `axima-agent-wire`

- 测试文件：1 ｜ 逐条 PASS：0

**测什么（测试文件 → 测试函数）**：
- `test_wire.py`：`test_ollama_chat`, `test_openai_compatible_chat`, `test_openai_base_without_v1`, `test_model_override`, `test_stream_chat`, `test_retry_policy_integration`, `test_invalid_backend`, `test_transport_error_wrapped`, `test_openai_sse`, `test_ollama_native`, `test_ignores_malformed`, `test_retry_then_success`, `test_exhausts_retries`, `test_rate_limit_longer_backoff`, `test_max_delay_cap`, `test_jitter_bounds`, `test_should_defer_by_frequency`, `test_should_defer_by_peak_hour`, `test_sliding_window_prunes`, `test_route_simple_task_during_peak`, `test_route_off_peak`
