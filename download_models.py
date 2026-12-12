"""Fetch models into ~/.meeting-transcriber/models (skips ones already there)."""
from huggingface_hub import snapshot_download

import engine

# Check for the weights, not just the config: an interrupted download leaves only small files.
if not list((engine.MODELS_DIR / "whisper-turbo").glob("weights.*")):
    snapshot_download("mlx-community/whisper-large-v3-turbo",
                      local_dir=engine.MODELS_DIR / "whisper-turbo")
if not (engine.MODELS_DIR / "diarization" / "config.yaml").exists():
    if token := engine.load_token():
        snapshot_download("pyannote/speaker-diarization-community-1",
                          local_dir=engine.MODELS_DIR / "diarization", token=token)
    else:
        print("Speaker labels: finish the one-time setup inside the app.")
