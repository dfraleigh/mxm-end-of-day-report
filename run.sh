#!/bin/sh
# Cron entry point: run from the repo dir (so config.json resolves) and append to eod.log.
cd "$(dirname "$0")" || exit 1
PY=python3
[ -x .venv/bin/python ] && PY=.venv/bin/python
echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') ===" >> eod.log
exec "$PY" eod_report.py "$@" >> eod.log 2>&1
