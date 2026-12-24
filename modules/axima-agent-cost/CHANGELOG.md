# Changelog

All notable changes to this project will be documented in this file.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- `Price` with per-1M-token input/output rates and `cost()`.
- Built-in `PRICING` table (examples, overridable).
- `CostTracker` with record, totals, by-model aggregation.
- `Budget` with check / enforce and remaining.
- Zero-dependency test suite in `test_cost.py`.
