#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo "============================================================"
echo "  Calder AI Automation System - Emergency Fix"
echo "============================================================"
echo "This will remove the local virtual environment, logs, and SQLite databases."

rm -rf .venv venv logs
rm -f data/calder_tickets.db data/test_calder_tickets.db data/verify_calder_tickets.db

chmod +x setup_and_run.sh
./setup_and_run.sh
