# Hardware-Aware Local AI & Dynamic VRAM Budgeting

![Hardware-Aware Local AI — Film Noir](assets/hardware_silicon_noir.png)

Unlike cloud-only wrappers or heavyweight containers, FolioBridge profiles your real machine first via `foliobridge probe` (`foliobridge.hw_probe`) and automatically scales its AI strategy to fit your silicon safely.

## Automatic Local LLM Tier Table

| Safe Active GPU VRAM / RAM | Tier Classification | Recommended Quantized Models | Runtime Mode |
| :--- | :--- | :--- | :--- |
| **`>= 22,000 MiB` VRAM** | `workstation-24gb+` | `14B–32B Q4_K_M` (`qwen2.5-32b`, `14b`) | Full GPU offload |
| **`10,000–21,999 MiB` VRAM** | `enthusiast-12gb-16gb` | `7B–14B Q4_K_M` (`qwen2.5-14b`, `7b`) | Full GPU offload |
| **`5,500–9,999 MiB` VRAM** | `midrange-8gb` | `7B–8B Q4_K_M` (`qwen2.5-7b`, `llama3.1-8b`) | Full GPU offload |
| **`2,500–5,499 MiB` VRAM** | `compact-4gb-6gb` | `1.5B–3B Q4_K_M` (`qwen2.5-3b`, `1.5b`) | Capped GPU offload (`-fitt 1024`) |
| **`0` GPU / `>= 8 GiB` free RAM** | `cpu-only-ram` | `0.5B–1.5B Q4_K_M` CPU or Grounded Mode | CPU / Grounded |
| **Minimal Host** | `minimal-grounded` | Grounded Deterministic Mode (`0 MB` VRAM) | Grounded / BYOK Cloud |

*(On single-GPU Windows desktops, FolioBridge automatically reserves `1024 MiB` for WDDM display compositor stability.)*

## 4 Plug-and-Play AI Backends

1. **Grounded Deterministic Mode (Default Day 1):** Zero downloads, instant responses grounded directly in live tasks, tests, UKS gates, and FTS5 lessons.
2. **Local `llama.cpp`:** Ephemeral owner-ACL `.llama_api_key` bridge + dynamic VRAM cap enforcement.
3. **Local Ollama (`127.0.0.1:11434`):** Auto-detected with dual-VRAM collision warnings if `llama.cpp` is also active.
4. **BYOK Cloud / Remote OpenAI-Compatible Endpoint:** Stored exclusively in gitignored `.foliobridge/remote_llm.json` (owner-only ACL) with mandatory Sixth-Law DLP scrubbing on every outbound prompt.
