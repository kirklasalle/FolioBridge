# Contributing to FolioBridge

Thank you for helping build **FolioBridge**!

## Core Engineering Invariants

Every pull request must preserve five non-negotiable guarantees:

1. **Zero Core Runtime Dependencies:** `pyproject.toml` `dependencies` stays `[]` (pure Python 3.10+ stdlib). Optional integrations belong in plug-in adapters.
2. **Zero External Frontend CDNs & Zero `innerHTML`:** UI code must run 100% offline/air-gapped using `createElement` + `textContent`.
3. **Sixth-Law DLP & Hygiene Gate:** Never commit real secrets, tokens, private keys, or personal home paths. Run `pytest tests/test_public_hygiene.py`.
4. **Verifier-Gated UKS Integrity:** LLMs and MCP agents never directly mutate active UKS graph edges — proposals must pass deterministic verifiers or human confirmation.
5. **Cross-Platform Parity:** Code must run cleanly on Windows, macOS, and Linux without assuming hardcoded drive letters or fixed GPU SKUs.

## Local Development Checks

```bash
pytest
ruff check src tests
```
