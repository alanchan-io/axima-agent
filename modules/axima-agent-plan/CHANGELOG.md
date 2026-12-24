# Changelog

All notable changes to this project will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- `Step` dataclass with dependencies, retries and status.
- `Plan` with topological `order()` (Kahn, stable), cycle and unknown-dependency detection.
- `ready()`, `complete()`, `fail()` for execution tracking.
- JSON persistence (`write_json`, `read_json`).
- Zero-dependency test suite in `test_plan.py`.
