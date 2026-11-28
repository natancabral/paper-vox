#!/usr/bin/env bash
# Makes PDFs smaller (no translation). Accepts the same options as pdf_translate.compress.
# Examples:
#   ./pdf-compress.sh                       # every PDF in pdf/, asks how small
#   ./pdf-compress.sh pdf/livro.pdf -r 0.5  # half the size (also: -r 50, -r 50%)
#   ./pdf-compress.sh pdf/livro.pdf -r 0.3 --in-place
set -euo pipefail
cd "$(dirname "$0")"
[ -x .venv/bin/python ] || { echo "Run ./install.sh first."; exit 1; }
exec .venv/bin/python -m pdf_translate.compress "$@"
