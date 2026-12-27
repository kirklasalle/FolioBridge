# Security Policy — FolioBridge

## Security Model

FolioBridge is engineered as a **strictly local-first** control plane:

1. **Loopback-Only Binding (`127.0.0.1`):** The local web server never binds `0.0.0.0` by default and enforces strict `Host`, `Origin`, `Referer`, and `Sec-Fetch-Site` validation alongside `HttpOnly; SameSite=Strict` session cookies.
2. **Sixth-Law DLP Fail-Closed Guard (`foliobridge.dlp`):** Every task, lesson, brief, UKS node/edge, and outbound BYOK prompt is scanned to block private key blocks, API tokens, JWTs, and raw OS user home paths (`C:\Users\...`, `/Users/...`, `/home/...`).
3. **Zero-CDN & Zero-`innerHTML` UI:** All browser surfaces render strictly via `createElement` + `textContent` under a zero-CDN Content Security Policy (`default-src 'self'`).
4. **Anti-Poisoning UKS Memory Invariant:** LLMs and external MCP agents may propose tasks or UKS graph links, but never mutate active knowledge graph weights without deterministic verifier proof or explicit operator approval.
5. **Owner-ACL Runtime Keys:** Ephemeral local LLM keys (`.llama_api_key`) and optional BYOK remote configs (`remote_llm.json`) live exclusively inside gitignored workspace directories and are never logged or committed.

## Reporting a Vulnerability

Please report security issues privately through GitHub Security Advisories on `kirklasalle/foliobridge` rather than opening a public issue. Include reproduction steps and affected commit/version.
