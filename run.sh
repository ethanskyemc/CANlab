#!/bin/bash
# CANlab 0.4.1 - start Qt Quick
cd "$(dirname "$0")" || exit 1
export QT_QUICK_CONTROLS_STYLE=Basic
if [ -x .venv/bin/python ]; then exec .venv/bin/python app.py; fi
exec /usr/bin/python3 app.py
