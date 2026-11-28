#!/usr/bin/env bash
# Creates the virtual environment and installs the dependencies.
# Usage: ./install.sh [--cpu] [--download-model[=pt,es,fr]]
set -euo pipefail
cd "$(dirname "$0")"

CPU=0; DL=0; DLLIST=pt
for a in "$@"; do
  case "$a" in
    --cpu) CPU=1 ;;
    --download-model) DL=1 ;;
    --download-model=*) DL=1; DLLIST="${a#*=}" ;;
    *) echo "Unknown option: $a"; exit 1 ;;
  esac
done

# torch may lack wheels for the newest Python versions: prefer 3.12/3.11/3.10 (3.10 is the minimum)
PY=""
for c in python3.12 python3.11 python3.10 python3.13 python3; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 10))" >/dev/null 2>&1; then PY="$c"; break; fi
done
[ -n "$PY" ] || { echo "Python 3.10+ with venv not found. On Ubuntu/Debian: sudo apt install python3-venv"; exit 1; }
echo "Using $($PY --version)"

# a venv copied or moved from another folder keeps the old paths: recreate it
if [ -d .venv ] && ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  echo "Recreating .venv (it was moved or is broken)"; rm -rf .venv
fi
[ -d .venv ] || "$PY" -m venv .venv
VPY=.venv/bin/python
"$VPY" -m pip install --upgrade pip

if [ "$CPU" = 1 ]; then
  "$VPY" -m pip install torch --index-url https://download.pytorch.org/whl/cpu
fi
"$VPY" -m pip install -r requirements.txt

mkdir -p pdf output fonts
[ -f .env ] || cp .env.example .env

if [ "$DL" = 1 ]; then
  DLLIST="$DLLIST" "$VPY" - <<'PYEOF'
import os
from transformers import MarianMTModel, MarianTokenizer
models = {"pt": "Helsinki-NLP/opus-mt-tc-big-en-pt", "es": "Helsinki-NLP/opus-mt-tc-big-en-es", "fr": "Helsinki-NLP/opus-mt-tc-big-en-fr"}
for k in os.environ["DLLIST"].split(","):
    n = models[k.strip()]
    MarianTokenizer.from_pretrained(n); MarianMTModel.from_pretrained(n)
    print("Downloaded", n)
PYEOF
fi
echo "Done. Put PDFs in ./pdf and run ./start.sh"
