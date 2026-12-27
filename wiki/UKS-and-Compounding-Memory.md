# UKS & Compounding Memory Architecture

![Zero-VRAM UKS Graph Memory — Film Noir](assets/arch_uks_noir.png)

## Why Compounding UKS + FTS5 Beats Vector-Only RAG

Traditional vector RAG burns 200–600 MB of VRAM on local embedding models, struggles to enforce hard structural rules, and suffers context poisoning when LLMs freely append unverified memories.

FolioBridge compounds **three zero-VRAM memory layers** inside one SQLite WAL database (`foliobridge.db`):

1. **Layer 1 — Deterministic Ground Truth:** `portfolio_snapshot.json`, `tasks.json`, git commits, test pass counts, and `hw_probe` outputs (`0%` hallucination).
2. **Layer 2 — UKS (Universal Knowledge Store Graph):** 6 node types (`project`, `task`, `gate`, `lesson`, `resource`, `milestone`) connected by 8 typed weighted relations (`is_a`, `part_of`, `depends_on`, `blocks`, `requires_gate`, `caused_outcome`, `uses_runtime`, `overrides`).
3. **Layer 3 — FTS5 BM25 Playbook Memory + LoRA Export:** Full-text searchable approved founder lessons + DLP-verified ChatML JSONL export for optional off-host QLoRA fine-tuning.

## Why UKS Powers Non-LLM Processes Too

- **Inherited Release Gates (`< 5 ms`, `0` LLM tokens):** Link `MySDK --is_a--> PublicRepo --requires_gate--> ZeroSecrets` once; every preflight check and CI run enforces it automatically.
- **Monotonic Safety Invariant:** Child `overrides` edges can never weaken inherited `requires_gate` or DLP safety constraints.
- **Anti-Poisoning Write Gate:** LLMs and MCP agents write *only* to `uks_proposals`. Only deterministic verifiers (`scanner`, `hw_probe`, `preflight`, tests) or explicit operator confirmation mutate active `uks_edges`.
- **Compact LLM Injection:** Supplies a verified 40–100 token subgraph alongside top-K FTS5 lessons — zero embedding VRAM required.
