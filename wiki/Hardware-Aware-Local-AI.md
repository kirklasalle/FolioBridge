# Hardware-Aware Local AI & 4-Tier Engine Router

![Hardware-Aware Local AI — Film Noir](assets/hardware_silicon_noir.png)

FolioBridge **never** assumes you own a \$3,000 workstation GPU — and never crashes your desktop display by loading an oversized model. Instead, it probes your real hardware first and gives you a pluggable **4-Tier AI Engine Router** that works everywhere from a fanless laptop to a 24 GB+ rig.

---

## 1. Step 1: Probe Your Host Silicon (`foliobridge probe`)

![Preflight and Hardware Live Screenshot](assets/screenshot_preflight_hardware.png)

Run the read-only cross-platform hardware profiler before loading any local model:

```bash
# Clean Markdown report (great for pasting into audits)
foliobridge probe --markdown

# Structured JSON output
foliobridge probe
```
*(Or click **Control Center → Preflight & Hardware → `Probe Host Silicon`** in the Web UI!)*

### Dynamic Local LLM Tier Recommendations
On single-GPU Windows desktops, FolioBridge automatically reserves **1024 MiB** of VRAM headroom for WDDM compositor stability, then maps your machine to the exact safe tier:

| Detected Safe Hardware Envelope | Assigned Tier | Recommended Models | Mode |
| :--- | :--- | :--- | :--- |
| **>= 22,000 MiB safe VRAM** (24 GB+ GPU) | `workstation-24gb+` | `14B–32B Q4_K_M` (`qwen2.5-32b`, `qwen2.5-14b`) | Full GPU offload |
| **10,000 – 21,999 MiB safe VRAM** (12–16 GB GPU) | `enthusiast-12gb-16gb` | `7B–14B Q4_K_M` (`qwen2.5-14b`, `qwen2.5-7b`) | Full GPU offload |
| **5,500 – 9,999 MiB safe VRAM** (8 GB GPU) | `midrange-8gb` | `7B–8B Q4_K_M` (`qwen2.5-7b`, `llama3.1-8b`) | Full GPU offload |
| **2,500 – 5,499 MiB safe VRAM** (4–6 GB GPU) | `compact-4gb-6gb` | `1.5B–3B Q4_K_M` (`qwen2.5-3b`, `qwen2.5-1.5b`) | Capped GPU offload |
| **No discrete GPU, >= 8 GiB safe RAM** | `cpu-only-ram` | `0.5B–3B Q4_K_M` (CPU) or Grounded | CPU or Grounded |
| **Constrained / Air-gapped / Minimal RAM** | `minimal-grounded` | `grounded-deterministic` (`0 MB VRAM`) | Grounded default |

> **Privacy Note:** `foliobridge probe` automatically redacts serial numbers, MAC addresses, hostnames, and local OS user home paths before returning JSON or Markdown.

---

## 2. The 4-Tier AI Engine Router (`auto` Fallback Order)

Check live connectivity across all 4 tiers anytime with:
```bash
foliobridge engines
```

When you chat with Meridian (`mode="auto"`), FolioBridge tries your live tiers in priority order and **always falls back seamlessly to Tier 0 Grounded** if local engines are stopped — zero crashes, zero broken screens:

### Tier 0 — Grounded Deterministic (`0 MB VRAM`, Always Ready)
- **Zero downloads, zero GPU, instant response.**
- Synthesizes verified portfolio telemetry, `WIP <= 3` guard status, inherited UKS safety gates, matching FTS5 Playbook Memory lessons, top-ranked next moves, and confirmable `Add task:` action cards deterministically.
- Force it anytime: `foliobridge meridian "What should I finish first?" --mode grounded`.

### Tier 1 — Local `llama.cpp` (`http://127.0.0.1:8090`, Dynamic Keyfile Bridge)
- Connects directly to a local `llama-server` OpenAI-compatible SSE endpoint (`--host 127.0.0.1 --port 8090`) while bypassing system HTTP proxies and blocking redirects.
- **Zero-friction Auth Bridge:** If you start `llama-server` with `--api-key <key>`, FolioBridge automatically reads your key from:
  1. `FOLIOBRIDGE_LLAMA_API_KEY` (or `PM_LLAMA_API_KEY`) environment variable, **or**
  2. Your gitignored local keyfile `.foliobridge/.llama_api_key`!
- Example `llama-server` startup for a 4 GB GPU (`qwen2.5-3b-instruct-q4_k_m.gguf`):
  ```bash
  llama-server -m /path/to/qwen2.5-3b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8090 -c 4096 --api-key "$FOLIOBRIDGE_LLAMA_API_KEY"
  ```

### Tier 2 — Local Ollama (`http://127.0.0.1:11434`, Dual-VRAM Collision Guard)
- Auto-detects installed models (`/api/tags`) and currently loaded VRAM models (`/api/ps`), streaming live tokens via `/v1/chat/completions`.
- **Dual-VRAM Guard:** If both `llama.cpp` and Ollama hold active GPU models simultaneously on a `<= 6 GB` GPU, FolioBridge surfaces a clear **Dual-VRAM collision warning** so you can unload one before VRAM thrashes.
- Quick Ollama setup:
  ```bash
  ollama pull qwen2.5:3b
  foliobridge meridian "Review my active tasks" --mode ollama --model qwen2.5:3b
  ```

### Tier 3 — BYOK Remote / Cloud OpenAI-Compatible Endpoint (DLP & SSRF Hardened)
Want to bring your own API key (OpenAI, Gemini OpenAI-compat, OpenRouter, Together, Groq, or a private LAN vLLM box)? Configure it via environment variables **or** a gitignored `.foliobridge/remote_llm.json` file:

**Option A — Environment Variables:**
```bash
export FOLIOBRIDGE_REMOTE_PROVIDER="MyCloud"
export FOLIOBRIDGE_REMOTE_URL="https://api.example.com/v1"
export FOLIOBRIDGE_REMOTE_MODEL="your-model-name"
export FOLIOBRIDGE_REMOTE_API_KEY="your-key-here"
```

**Option B — Local `.foliobridge/remote_llm.json` (gitignored):**
```json
{
  "provider": "MyCloud",
  "base_url": "https://api.example.com/v1",
  "model": "your-model-name",
  "api_key": "your-key-here"
}
```

**Mandatory Safety Enforcements on Tier 3:**
1. **Outbound Sixth-Law DLP Scrubbing:** Every message passes `redact_user_home()` and `assert_dlp_clean()` *before* any HTTP socket is opened — secrets never leave your machine.
2. **HTTPS Enforcement:** Plaintext `http://` is strictly refused for public hosts (allowed only for loopback or RFC-1918 LAN IPs).
3. **SSRF & Redirect Defense:** Blocks link-local/cloud metadata IPs (`169.254.169.254`, `fe80::`, `0.0.0.0`, IPv4-mapped IPv6) and refuses HTTP `3xx` redirects so HTTPS can never downgrade silently.
4. **Zero Key Leakage:** Health probes and sanitized error messages never echo `api_key`.

**Next Step:** Connect Claude Code, Cursor, Windsurf, Antigravity, or Claude Desktop directly to FolioBridge in **[MCP Server Integration](MCP-Server-Integration)** →
