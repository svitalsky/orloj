#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import ephem, PySide6.QtWidgets' 2>/dev/null; then
    .venv/bin/python -m pip install -r requirements.txt
fi

WRK_DIR="$( dirname "$0" )"
export LD_LIBRARY_PATH="$WRK_DIR/.venv/lib/python3.14/site-packages/PySide6/Qt/lib"
exec .venv/bin/python orloj.py
