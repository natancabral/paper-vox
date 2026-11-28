#!/usr/bin/env bash
# Translates the PDFs in pdf/ into output/. Accepts the same options as pdf_translate.
# Examples:
#   ./start.sh
#   ./start.sh pdf/artigo.pdf --pages 1-3
#   ./start.sh --backend ollama --model qwen2.5:7b
set -euo pipefail
cd "$(dirname "$0")"
# call the venv's python directly: "activate" hard-codes the folder the venv was created in
[ -x .venv/bin/python ] || { echo "Run ./install.sh first."; exit 1; }
exec .venv/bin/python -m pdf_translate "$@"
