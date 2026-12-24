# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- CJK-aware `count_tokens` correcting legacy 4-chars-per-token underestimate.
- `run_eval` / `VerifiableResult` / `verify_result` with hash commitment + corpus fingerprint.
- Real-data tests (3 tamper-reverse tests) and integration tests.
- CLI plugins (`harness-tokens` / `harness-eval`) and MCP tools.
