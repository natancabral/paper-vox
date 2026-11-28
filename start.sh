#!/usr/bin/env bash
# Translates the PDFs in pdf/ into output/. Accepts the same options as pdf_translate.
# Examples:
#   ./start.sh
#   ./start.sh pdf/artigo.pdf --pages 1-3
#   ./start.sh --backend ollama --model qwen2.5:7b
set -euo pipefail
cd "$(dirname "$0")"
[ -d .venv ] || { echo "Run ./install.sh first."; exit 1; }
. .venv/bin/activate
exec python -m pdf_translate "$@"
