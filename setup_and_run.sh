#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

APP_NAME="Calder AI Automation System"
PYTHON_CMD=""
PORT="8000"
CALDER_DISABLE_EMBEDDINGS="false"

echo "============================================================"
echo "  ${APP_NAME} - Mac/Linux Auto Setup"
echo "============================================================"
echo

find_python() {
  if command -v python3.11 >/dev/null 2>&1; then
    PYTHON_CMD="python3.11"
  elif command -v python3 >/dev/null 2>&1; then
    PYTHON_CMD="python3"
  else
    echo "ERROR: Python was not found. Install Python 3.11 and rerun this script."
    exit 1
  fi
}

retry() {
  local cmd="$1"
  local max="${2:-3}"
  local attempt=1
  until eval "$cmd"; do
    if [ "$attempt" -ge "$max" ]; then
      echo "ERROR: Command failed after ${max} attempts: ${cmd}"
      return 1
    fi
    attempt=$((attempt + 1))
    echo "Retrying in 5 seconds (${attempt}/${max}) ..."
    sleep 5
  done
}

find_python
echo "Using Python command: ${PYTHON_CMD}"
"${PYTHON_CMD}" -c "import sys; print('Python', sys.version)"
"${PYTHON_CMD}" -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 11) else 1)" || {
  echo "ERROR: Python 3.11 is required for the pinned torch==2.1.0 dependency."
  echo "Install Python 3.11 and rerun this script."
  exit 1
}

if [ ! -f ".venv/bin/python" ]; then
  echo "Creating virtual environment in .venv ..."
  "${PYTHON_CMD}" -m venv .venv
else
  echo "Virtual environment already exists."
fi

source .venv/bin/activate

echo "Upgrading pip, setuptools, and wheel ..."
python -m pip install --upgrade pip setuptools wheel

echo "Installing CPU PyTorch first for a smaller, reliable setup ..."
if [ "$(uname -s)" = "Darwin" ]; then
  retry "python -m pip install torch==2.1.0" 3
else
  retry "python -m pip install torch==2.1.0 --index-url https://download.pytorch.org/whl/cpu" 3
fi

echo "Installing project dependencies ..."
retry "python -m pip install -r backend/requirements.txt" 3

echo "Downloading NLTK data ..."
python -c "import nltk; [nltk.download(pkg, quiet=True) for pkg in ('punkt','stopwords','vader_lexicon')]; print('NLTK data ready')"

echo "Checking optional spaCy model ..."
python -c "import importlib.util, subprocess, sys; spec=importlib.util.find_spec('spacy'); print('spaCy not installed; skipping optional model download') if spec is None else subprocess.call([sys.executable, '-m', 'spacy', 'download', 'en_core_web_sm'])"

echo "Prewarming sentence-transformers model ..."
if ! python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2'); print('Sentence transformer model ready')"; then
  echo "WARNING: Model download failed. The app will use the built-in fallback classifier for this run."
  CALDER_DISABLE_EMBEDDINGS="true"
fi

echo "Initializing and seeding SQLite database ..."
export CALDER_DISABLE_EMBEDDINGS
python -m backend.seed_data --reset

echo "Running automated test suite ..."
CALDER_DISABLE_EMBEDDINGS=true CALDER_SKIP_SCREENSHOTS=true python tests/test_comprehensive.py

PORT="$(python - <<'PY'
import socket
for port in range(8000, 8010):
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", port))
        print(port)
        break
    except OSError:
        pass
    finally:
        sock.close()
else:
    print(8000)
PY
)"

echo
echo "Setup complete."
echo "Starting server at http://127.0.0.1:${PORT}"

export CALDER_DISABLE_EMBEDDINGS
python -m uvicorn backend.main:app --host 127.0.0.1 --port "${PORT}" &
SERVER_PID="$!"
echo "${SERVER_PID}" > .server.pid

sleep 5
if command -v open >/dev/null 2>&1; then
  open "http://127.0.0.1:${PORT}"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true
fi

echo "Browser opened. Press Ctrl+C to stop the server."
wait "${SERVER_PID}"
