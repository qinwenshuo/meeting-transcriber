"""Runs one heavy step in its own process, so native-library crashes can't take down the UI.

python worker.py diarize    audio.npy out.json [num_speakers]
python worker.py transcribe audio.npy out.json translate|transcribe [lang]
"""
import json
import sys

import numpy as np

import engine


def main():
    step, audio_path, out_path, *rest = sys.argv[1:]
    audio = np.load(audio_path)
    if step == "diarize":
        n = int(rest[0]) if rest and rest[0] != "0" else None
        result = engine.diarize(audio, engine.load_token(), n)
    elif step == "transcribe":
        translate = rest[0] == "translate"
        lang = rest[1] if len(rest) > 1 and rest[1] != "auto" else None
        result = engine.transcribe(audio, translate, lang)
    else:
        raise SystemExit(f"unknown step {step}")
    with open(out_path, "w") as f:
        json.dump(result, f)


if __name__ == "__main__":
    main()
