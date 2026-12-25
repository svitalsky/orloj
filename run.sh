#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
if [[ ! -x .venv/bin/python ]]; then
    python3 -m venv .venv
fi
qtlib=$(.venv/bin/python -c 'import sysconfig; print(sysconfig.get_path("platlib"))')/PySide6/Qt/lib
export LD_LIBRARY_PATH="$qtlib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
if ! .venv/bin/python -c 'import ephem, PySide6.QtWidgets, sys, importlib.metadata; import astronomy; importlib.metadata.version("astronomy-engine") == "2.1.19" or sys.exit(1); sys.platform != "linux" or __import__("Xlib")' 2>/dev/null; then
    .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python orloj.py "$@"
