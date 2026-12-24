# Changelog

All notable changes to this project will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- `EvalResult` with passed / issues / score.
- `QualityGate` with rule registration and evaluation.
- Built-in rules: min_length, max_length, must_contain, must_not_contain, valid_json, non_empty.
- Zero-dependency test suite in `test_eval.py`.
