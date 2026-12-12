# Meeting Transcriber

[中文说明](README.zh-CN.md)

A Mac app that turns a meeting recording into text: who said what, and when.
Transcription runs on your own Mac, so the recording never leaves it, and there is nothing to pay.

![The app showing a transcript on the left and an AI summary on the right](docs/screenshot.jpg)

## What it does

- **Transcribes** audio or video files (mp3, m4a, wav, mp4 and more). The language is detected automatically.
- **Labels speakers** as Speaker 1, Speaker 2 and so on. You can replace these with real names.
- **Summarizes** the transcript, or follows your own prompt, using your ChatGPT, Claude or Gemini account. No API key needed.
- **Translates** speech into English (optional, needs an extra 3 GB download).
- **Saves** each transcript as text (`.txt`) and subtitles (`.srt`).

On an M4 Pro, a 24-minute recording took 2 minutes. The app works on finished recordings; it does not record or transcribe live.

## What you need

- A Mac with Apple Silicon (M1 or later)
- About 4 GB of free disk space
- [Homebrew](https://brew.sh)

## Install

Open Terminal and run:

```bash
git clone https://github.com/qinwenshuo/meeting-transcriber.git
cd meeting-transcriber
./setup.sh
```

This installs Python 3.13 and ffmpeg if they are missing, then downloads the transcription model (1.5 GB).
When it finishes, double-click **Meeting Transcriber.app** in the folder. Keep the app in that folder; drag it to the Dock for quick access.

### Turn on speaker labels (once)

The speaker model is free, but its authors ask you to accept their terms first:

1. Create a free account at [huggingface.co](https://huggingface.co).
2. Accept the terms on the [model page](https://huggingface.co/pyannote/speaker-diarization-community-1).
3. [Create a token](https://huggingface.co/settings/tokens) of type **Read**.
4. Paste it into the setup box in the app.

To skip this, set **Number of speakers** to 1.

## Use

1. Drop in a recording, or click to choose one.
2. Choose the number of speakers if you know it. This makes the labels more accurate.
3. Click **Transcribe**. The transcript appears on the left.
4. Type real names for the speakers if you like, then click **Replace with these names**.
5. On the right, pick an AI service, pick **Summary** or **My own prompt**, and click **Send transcript to AI**.

Everything is saved in the `Meeting Transcripts` folder in your home folder.

### How the AI part connects

| Service | Answer appears in the app if | Otherwise |
|---|---|---|
| ChatGPT | The ChatGPT Mac app (with its built-in Codex tool) or the [Codex CLI](https://github.com/openai/codex) is installed and signed in | The prompt and transcript are copied and the website opens. Paste with ⌘V. |
| Claude | [Claude Code](https://claude.com/claude-code) is installed and signed in | Same |
| Gemini | Not available | Same |

## Privacy

- Recordings are processed on your Mac and are never uploaded.
- The transcript text goes to an AI service only when you click **Send transcript to AI**, and only to the one you picked.
- Check that everyone in the meeting has agreed to being recorded.

## Good to know

- When people interrupt each other quickly, a few words may go to the wrong speaker.
- Whisper sometimes invents a short phrase such as "Thank you" during silence.
- The interface is in Chinese if Chinese is your Mac's first language, and in English otherwise.

## If something goes wrong

- **The app doesn't open:** run `./setup.sh` again, then look at `~/.meeting-transcriber/app.log`.
- **macOS blocks the app:** this can happen if you downloaded a ZIP, because the app isn't signed. Install with `git clone` as shown above.
- **Uninstall:** delete this folder and `~/.meeting-transcriber`. Your transcripts stay in `~/Meeting Transcripts`.

## How it works

| File | Purpose |
|---|---|
| `app.py` | Window and interface (Gradio inside a pywebview window) |
| `engine.py` | Transcription ([mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper), large-v3-turbo), speaker detection ([pyannote](https://github.com/pyannote/pyannote-audio)), and merging the two |
| `assistant.py` | Sends the transcript to ChatGPT, Claude or Gemini |
| `worker.py` | Runs each heavy step in its own process; in one process the libraries crash each other |
| `i18n.py` | Chooses English or Chinese |
| `setup.sh`, `download_models.py` | Installation |

## License

[MIT](LICENSE). The models are downloaded separately and have their own licenses.
