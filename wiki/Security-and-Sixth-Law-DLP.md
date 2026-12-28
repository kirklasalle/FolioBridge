# Security & Sixth-Law DLP

![Sixth-Law DLP & Loopback Sovereignty — Film Noir](assets/security_dlp_noir.png)

FolioBridge is designed from line 1 to stay private, safe, and trustworthy on your personal developer machine — even when you bridge multiple third-party AI coding agents into your workflow.

---

## 1. Loopback Sovereignty (Local HTTP/SSE Server)

When you run `foliobridge serve`, the server enforces strict loopback isolation:

- **Loopback-Only Binding:** Accepts only `127.0.0.1`, `localhost`, or `::1` (with automatic IPv6 `AF_INET6` support for `::1`). Explicitly refuses `0.0.0.0` and LAN IPs so your portfolio is never accidentally exposed on coffee-shop Wi-Fi or a corporate LAN.
- **Exact-Port CSRF & DNS-Rebinding Guard:** Every mutating route (`POST`, `PATCH`, `DELETE`) verifies:
  1. `Host` header resolves to loopback on the **exact bound port** of this FolioBridge instance.
  2. `Origin` header (when present) matches `http://<loopback>:<exact_port>` — blocking malicious local tabs or untrusted dev servers running on other ports (e.g., `localhost:3000`).
  3. `Sec-Fetch-Site` (when present) is strictly `same-origin` or `none`.
- **Zero-CDN Strict CSP & Browser Hardening:**
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`
  - `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` on API routes.
- **XSS-Safe Frontend & Reports:** All dynamic values in `control.js` and `overview.js` render strictly through `document.createElement` + `.textContent` (zero unsafe `innerHTML`), and standalone HTML reports escape every dynamic field with `html.escape(..., quote=True)`.
- **Body & Path Hardening:** Rejects chunked `Transfer-Encoding`, enforces a `256 KiB` JSON body cap, and confines static UI file serving strictly inside `src/foliobridge/ui/`.

---

## 2. Sixth-Law DLP (Fail-Closed Secret & Path Guard)

Every user input, agent tool call, task update, memory lesson, preflight check, and outbound Tier-3 remote LLM payload passes through `foliobridge.dlp`:

### What Sixth-Law DLP Detects & Blocks
- Private key blocks (`-----BEGIN ... PRIVATE KEY-----`)
- GitHub personal access tokens (`ghp_...`, `github_pat_...`, `gho_...`, `ghu_...`, `ghs_...`, `ghr_...`)
- AI/Cloud API keys (`sk-...`, `sk-proj-...`, `sk-ant-...`, `AIza...`, `AKIA...`, Slack `xox...`, bot tokens)
- Signed JWTs (`eyJ...`)
- Raw OS user home paths (`C:\Users\<name>`, `/Users/<name>`, `/home/<name>`)

### Defense-in-Depth Redaction
Even on non-blocking outputs (handoff prompts, conductor system prompts, hardware reports, HTML exports, and error messages), `redact_user_home()` neutralizes OS home directories into `<USER_HOME>`.

---

## 3. Outbound Remote LLM Hardening (Tier 3 BYOK)

If you opt into a BYOK remote/cloud endpoint:
- **Mandatory Outbound DLP Scrubbing:** Blocks secrets *before* any socket connects.
- **HTTPS Required for Public Hosts:** Plaintext `http://` is rejected for non-loopback/non-RFC-1918 hosts.
- **SSRF Protection:** Explicitly blocks link-local cloud metadata IPs (`169.254.169.254`, `fe80::/10`), unspecified (`0.0.0.0`, `::`), multicast, reserved, and IPv4-mapped IPv6 variants (`::ffff:169.254.169.254`).
- **No Automatic Redirects:** `_NoRedirectHandler` blocks HTTP `3xx` redirects on all engine HTTP openers so an HTTPS host cannot silently redirect to plaintext HTTP or internal metadata endpoints.

---

## 4. Anti-Poisoning Quarantine for AI Agents

- **UKS Graph:** External agents calling `uks_propose_link` write only into `uks_proposals` (`status='pending'`), never active `uks_edges`. Monotonic `requires_gate` safety rules cannot be weakened by child `overrides`.
- **Playbook Memory:** External agents calling `memory_record_lesson` always write into quarantine (`approved=0`) until you explicitly review and click **`Approve`** (or run `foliobridge memory --approve <id>`).

---

## 5. Safe Public-Repo Hygiene Rules

1. **Never commit `.foliobridge/` or `.foliobridge-demo/`** (both are already excluded in `.gitignore`).
2. **Never commit `.llama_api_key` or `remote_llm.json`** (also gitignored).
3. Run `foliobridge preflight` and `pytest tests/test_public_hygiene.py` before cutting public tags.

To report a security vulnerability privately, see [`SECURITY.md`](https://github.com/kirklasalle/FolioBridge/blob/main/SECURITY.md).
