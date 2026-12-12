"""Transcription engine: mlx-whisper (speech -> text) + pyannote (who spoke when)."""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from i18n import tr

SAMPLE_RATE = 16000
CONFIG_DIR = Path.home() / ".meeting-transcriber"
TOKEN_FILE = CONFIG_DIR / "hf_token"

MODELS_DIR = CONFIG_DIR / "models"


def _local_or_hub(folder: str, repo: str) -> str:
    """Prefer the copy in ~/.meeting-transcriber/models (works offline); fall back to Hugging Face."""
    p = MODELS_DIR / folder
    return str(p) if (p / "config.json").exists() or (p / "config.yaml").exists() else repo


# turbo is fast but was not trained to translate; large-v3 handles "translate to English".
MODEL_TRANSCRIBE = _local_or_hub("whisper-turbo", "mlx-community/whisper-large-v3-turbo")
MODEL_TRANSLATE = _local_or_hub("whisper-large-v3", "mlx-community/whisper-large-v3-mlx")
DIARIZATION_MODEL = _local_or_hub("diarization", "pyannote/speaker-diarization-community-1")

os.environ["PATH"] = "/opt/homebrew/bin:/usr/local/bin:" + os.environ.get("PATH", "")


@dataclass
class Utterance:
    start: float
    end: float
    speaker: str | None
    text: str


# ---------- token ----------

def load_token() -> str | None:
    tok = os.environ.get("HF_TOKEN")
    if tok:
        return tok.strip()
    if TOKEN_FILE.exists():
        return TOKEN_FILE.read_text().strip() or None
    return None


def save_token(token: str) -> None:
    CONFIG_DIR.mkdir(exist_ok=True)
    TOKEN_FILE.write_text(token.strip())
    TOKEN_FILE.chmod(0o600)


# ---------- audio ----------

def load_audio(path: str) -> np.ndarray:
    """Decode any audio/video file to 16 kHz mono float32 with ffmpeg."""
    cmd = ["ffmpeg", "-nostdin", "-i", path, "-vn", "-ac", "1", "-ar", str(SAMPLE_RATE),
           "-f", "f32le", "-loglevel", "error", "-"]
    out = subprocess.run(cmd, capture_output=True)
    if out.returncode != 0:
        raise RuntimeError(tr("Can't read this file: ", "无法读取这个文件：") + out.stderr.decode(errors="ignore")[-500:])
    audio = np.frombuffer(out.stdout, np.float32).copy()
    if audio.size == 0:
        raise RuntimeError(tr("No audio found in this file.", "文件里没有找到音频。"))
    return audio


# ---------- whisper ----------

def transcribe(audio: np.ndarray, translate: bool, language: str | None) -> dict:
    import mlx_whisper
    return mlx_whisper.transcribe(
        audio,
        path_or_hf_repo=MODEL_TRANSLATE if translate else MODEL_TRANSCRIBE,
        task="translate" if translate else "transcribe",
        language=language,
        word_timestamps=not translate,  # word timing is unreliable when translating
        condition_on_previous_text=False,  # reduces repetition loops on long meetings
        hallucination_silence_threshold=2.0 if not translate else None,
        verbose=None,
    )


# ---------- diarization ----------

_pipeline = None


def diarize(audio: np.ndarray, token: str, num_speakers: int | None):
    """Return list of (start, end, speaker_label)."""
    global _pipeline
    import torch
    from pyannote.audio import Pipeline

    if _pipeline is None:
        _pipeline = Pipeline.from_pretrained(DIARIZATION_MODEL, token=token)
        if _pipeline is None:
            raise RuntimeError(tr(
                "Can't load the speaker model. Check your Hugging Face token and that you accepted its terms.",
                "无法加载说话人模型，请检查 Hugging Face token 和模型授权。"))
        if torch.backends.mps.is_available():
            _pipeline.to(torch.device("mps"))

    kwargs = {"num_speakers": num_speakers} if num_speakers else {}
    waveform = torch.from_numpy(audio).unsqueeze(0)
    out = _pipeline({"waveform": waveform, "sample_rate": SAMPLE_RATE}, **kwargs)
    ann = getattr(out, "exclusive_speaker_diarization", out)

    # Rename SPEAKER_00 -> Speaker 1, in order of first appearance.
    names: dict[str, str] = {}
    turns = []
    for seg, _, label in ann.itertracks(yield_label=True):
        if label not in names:
            names[label] = f"Speaker {len(names) + 1}"
        turns.append((seg.start, seg.end, names[label]))
    return turns


def _speaker_at(start: float, end: float, turns) -> str | None:
    """Speaker with the most overlap with [start, end]; nearest turn if none overlap."""
    if not turns:
        return None
    best, best_ov = None, 0.0
    for s, e, spk in turns:
        ov = min(end, e) - max(start, s)
        if ov > best_ov:
            best, best_ov = spk, ov
    if best:
        return best
    mid = (start + end) / 2
    return min(turns, key=lambda t: min(abs(mid - t[0]), abs(mid - t[1])))[2]


def merge(result: dict, turns) -> list[Utterance]:
    """Attach speakers to words (or segments), then join consecutive same-speaker pieces."""
    if not turns:  # no speaker info: one line per Whisper segment
        return [Utterance(s["start"], s["end"], None, s["text"].strip())
                for s in result["segments"] if s["text"].strip()]

    pieces = []
    for seg in result["segments"]:
        words = seg.get("words")
        if words:
            for w in words:
                pieces.append((w["start"], w["end"], w["word"]))
        else:
            pieces.append((seg["start"], seg["end"], " " + seg["text"].strip()))

    utts: list[Utterance] = []
    for start, end, text in pieces:
        spk = _speaker_at(start, end, turns)
        if utts and utts[-1].speaker == spk and start - utts[-1].end < 3.0:
            utts[-1].end = end
            utts[-1].text += text
        else:
            utts.append(Utterance(start, end, spk, text))
    for u in utts:
        u.text = u.text.strip()
    return [u for u in utts if u.text]


# ---------- output ----------

def _ts(sec: float, srt: bool = False) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    if srt:
        return f"{h:02d}:{m:02d}:{s:02d},{int((sec % 1) * 1000):03d}"
    return f"{h:02d}:{m:02d}:{s:02d}"


def to_text(utts: list[Utterance]) -> str:
    lines = []
    for u in utts:
        who = f"{u.speaker}: " if u.speaker else ""
        lines.append(f"[{_ts(u.start)}] {who}{u.text}")
    return "\n\n".join(lines)


def to_srt(utts: list[Utterance]) -> str:
    blocks = []
    for i, u in enumerate(utts, 1):
        who = f"{u.speaker}: " if u.speaker else ""
        blocks.append(f"{i}\n{_ts(u.start, True)} --> {_ts(u.end, True)}\n{who}{u.text}\n")
    return "\n".join(blocks)
