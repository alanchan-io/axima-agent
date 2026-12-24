# Changelog

All notable changes to this project will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- `make_key()` deterministic cache keys via sorted JSON + sha256.
- `MemoryCache` and `FileCache` with TTL expiry.
- JSON-only persistence (no pickle, no code execution on load).
- Zero-dependency test suite in `test_cache.py`.
