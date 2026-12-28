#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
export PYTHONPATH="${REPO_DIR}/src${PYTHONPATH:+:${PYTHONPATH}}"
PY="${FOLIOBRIDGE_PYTHON:-python3}"
PORT="${FOLIOBRIDGE_PORT:-8765}"

if ! command -v "${PY}" >/dev/null 2>&1; then
  echo "[ERROR] ${PY} not found on PATH. Set FOLIOBRIDGE_PYTHON or install Python 3.11+." >&2
  exit 1
fi

while true; do
  echo ""
  echo "===================================================================="
  echo "  FolioBridge — Local-First AI Project Manager & Control Center"
  echo "  Zero Pip Deps | Zero-VRAM UKS | Loopback Sovereignty"
  echo "===================================================================="
  echo "  [1] Initialize 5-Repo Demo Portfolio (< 2s)"
  echo "  [2] Check 4-Tier AI Engines (Grounded / llama.cpp / Ollama / BYOK)"
  echo "  [3] Run Deterministic Preflight & Sixth-Law DLP Gate"
  echo "  [4] Launch Control Center (http://127.0.0.1:${PORT}/) + Browser"
  echo "  [5] Launch Executive Overview (http://127.0.0.1:${PORT}/overview/)"
  echo "  [6] Generate Standalone Printable HTML Project Report"
  echo "  [7] Probe Host Silicon & Local LLM Tier (--markdown)"
  echo "  [8] Start Native MCP 2025-11-25 Stdio Server"
  echo "  [0] Exit"
  echo ""
  read -r -p "Select an option [0-8]: " CHOICE
  case "${CHOICE}" in
    1) "${PY}" -B -m foliobridge demo ;;
    2) "${PY}" -B -m foliobridge engines ;;
    3) "${PY}" -B -m foliobridge preflight || true ;;
    4) "${PY}" -B -m foliobridge serve --host 127.0.0.1 --port "${PORT}" --open ;;
    5) "${PY}" -B -m foliobridge serve --host 127.0.0.1 --port "${PORT}" --open --overview ;;
    6) "${PY}" -B -m foliobridge report --out "${PWD}/FolioBridge_Project_Report.html" ;;
    7) "${PY}" -B -m foliobridge probe --markdown ;;
    8) "${PY}" -B -m foliobridge mcp ;;
    0) exit 0 ;;
    *) echo "Invalid selection: ${CHOICE}" ;;
  esac
done
