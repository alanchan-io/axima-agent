# Changelog

All notable changes to this project will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- `TraceEvent` dataclass for LLM / tool call events.
- `Trace` with `record_llm`, `record_tool`, `add`, token / duration / success summaries.
- JSONL export (`write_jsonl`, `iter_jsonl`) and load (`read_jsonl`).
- `Timer` context manager for timing tool calls.
- Zero-dependency test suite in `test_trace.py`.
