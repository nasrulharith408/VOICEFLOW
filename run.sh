#!/bin/sh
cd "$(dirname "$0")" || exit 1
[ -x venv/bin/python ] || python3 -m venv venv || exit 1
venv/bin/python -c "import flask" 2>/dev/null || venv/bin/python -m pip install -r requirements.txt || exit 1
exec venv/bin/python run.py
