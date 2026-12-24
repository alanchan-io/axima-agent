# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.1.0] - 2026-12-22

### Added

- Deterministic redaction rules for OpenAI/AWS/GitHub keys, Bearer, private key, email, phone, IPv4.
- `redact()` / `restore()` / `verify()` with stats-only `RedactionReport`.
- Real integration: `cli.py` plugin and `mcp_tool.py` tools for axima-cli / axima-mcp.
- Real-data tests (`test_redact.py`) and real-host integration tests (`test_integration.py`).
