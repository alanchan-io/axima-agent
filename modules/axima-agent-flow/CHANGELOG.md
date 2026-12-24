# Changelog

All notable changes to this project will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- `StepState` with status, attempts and last error.
- `Flow.run()` with failure stop and resume (skip done steps).
- Checkpoint persistence (`save_checkpoint`, `load_checkpoint`).
- `complete` / `failed_step` queries.
- Zero-dependency test suite in `test_flow.py`.
