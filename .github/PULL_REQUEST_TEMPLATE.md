## Summary

- What changed and why?

## Verification Checklist

- [ ] `ruff check src tests` passes with 0 errors
- [ ] `PYTHONPATH=src pytest -v` passes (including `tests/test_public_hygiene.py`)
- [ ] Core `pyproject.toml` `dependencies` remains `[]`
- [ ] Zero secrets, tokens, or raw OS user home paths introduced
- [ ] Any mutating LLM/MCP path remains verifier-gated or proposal-confirmed
