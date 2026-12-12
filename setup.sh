#!/bin/bash
# One-time setup for Meeting Transcriber. Safe to re-run.
# Environment and models go to ~/.meeting-transcriber, outside this folder.
set -e
cd "$(dirname "$0")"
DATA="$HOME/.meeting-transcriber"
export PATH="/opt/homebrew/bin:$PATH"

if [ "$(uname -s)-$(uname -m)" != "Darwin-arm64" ]; then
  echo "This app needs a Mac with Apple Silicon (M1 or later)."; exit 1
fi
if ! command -v brew >/dev/null; then
  echo "Homebrew is required. Install it from https://brew.sh, then run this again."; exit 1
fi
command -v ffmpeg >/dev/null || { echo "Installing ffmpeg..."; brew install ffmpeg; }

if [ ! -x "$DATA/venv/bin/python" ]; then
  # macOS ships Python 3.9, which is too old; the pinned packages are tested on 3.13.
  PY="${PYTHON:-$(command -v python3.13 || true)}"
  if [ -z "$PY" ]; then
    echo "Installing Python 3.13..."; brew install python@3.13
    PY="$(brew --prefix python@3.13)/bin/python3.13"
  fi
  mkdir -p "$DATA"
  "$PY" -m venv "$DATA/venv"
fi
echo "Installing Python packages (about 1.7 GB)..."
"$DATA/venv/bin/python" -m pip install -q --disable-pip-version-check -r requirements.txt
echo "Downloading the transcription model (1.5 GB, first time only)..."
"$DATA/venv/bin/python" download_models.py
echo
echo "Done. Open 'Meeting Transcriber.app' in this folder."
