# Security & Sixth-Law DLP Model

![Sixth-Law DLP & Loopback Sovereignty — Film Noir](assets/security_dlp_noir.png)

FolioBridge is engineered from first principles for builders handling proprietary codebases and local infrastructure.

## Five Defense-in-Depth Layers

1. **Loopback-Only Surface (`127.0.0.1`):** Local web servers never expose `0.0.0.0` by default and enforce strict `Host`, `Origin`, `Referer`, and `Sec-Fetch-Site` checks alongside `HttpOnly; SameSite=Strict` cookies.
2. **Sixth-Law Fail-Closed DLP (`foliobridge.dlp`):** Automatically detects and blocks:
   - Private key blocks (`BEGIN ... PRIVATE KEY`)
   - Cloud & VCS API tokens (`ghp_`, `github_pat_`, `sk-`, `AIza`, `AKIA`, `xox*`, Telegram tokens)
   - JWTs (`eyJ...`)
   - Raw OS user home paths (`C:\Users\<name>`, `/Users/<name>`, `/home/<name>`)
3. **Zero-CDN & Zero-`innerHTML` Frontend:** Every UI surface renders strictly via `createElement` and `textContent` under `default-src 'self'`.
4. **Anti-Poisoning UKS Memory:** LLMs and MCP agents write only to `uks_proposals`; inherited `requires_gate` edges are monotonic and non-overridable.
5. **Automated Public Hygiene Gate (`tests/test_public_hygiene.py`):** Runs on every CI commit across Windows, macOS, and Linux to guarantee `dependencies == []`, valid `Apache-2.0` licensing, and zero secret or personal path leaks.
