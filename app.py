"""Meeting Transcriber — native Mac window around a local Gradio UI."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import gradio as gr
import numpy as np

import assistant
import engine
from i18n import tr

HERE = Path(__file__).resolve().parent
# Kept outside the project so recordings' content never syncs with the code.
OUT_DIR = Path.home() / "Meeting Transcripts"
MAX_SPEAKERS = 8
_jobs: set[subprocess.Popen] = set()  # running workers, stopped when the window closes

MODES = {tr("Don't translate", "不翻译"): False,
         tr("To English (3 GB download on first use)", "翻译成英文（首次需下载 3GB）"): True}
SPEAKERS = {tr("Detect automatically", "自动判断"): 0,
            **{tr(str(i), f"{i} 人"): i for i in range(1, MAX_SPEAKERS + 1)}}
SUMMARIZE = tr("Summary", "摘要")
OWN_PROMPT = tr("My own prompt", "自己写 prompt")
PROMPT_FILE = engine.CONFIG_DIR / "prompt.txt"
START = tr("Transcribe", "开始转写")

DROP_TEXT = tr("Drop a recording here, or click to choose a file", "把录音拖到这里，或点击选择文件")
CSS = """
footer { display: none !important; }
.gradio-container { width: 100% !important; max-width: 1200px !important; margin: 0 auto !important; }
/* Replace Gradio's drop-zone text with ours. */
#file button .wrap { font-size: 0 !important; }
#file button .wrap .or { display: none; }
#file button .wrap::after { content: "%s"; font-size: 16px; }
.gradio-container main, .gradio-container .wrap.sidebar-parent { width: 100% !important; }
#status { min-height: 1.6em; text-align: center; }
""".replace("%s", DROP_TEXT)


def can_label_speakers() -> bool:
    """The speaker model is stored locally, or a token is available to download it."""
    return Path(engine.DIARIZATION_MODEL).exists() or bool(engine.load_token())


# ---------- background work ----------

def _start(args: list[str], log: Path) -> subprocess.Popen:
    """Launch worker.py in a fresh process (isolates native-library crashes from the UI)."""
    with open(log, "w") as err:  # a file, not a pipe: a full pipe would block the worker
        proc = subprocess.Popen([sys.executable, str(HERE / "worker.py"), *args],
                                stdout=subprocess.DEVNULL, stderr=err, cwd=HERE)
    _jobs.add(proc)
    return proc


def _clock(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def _transcribe(path: str, translate: bool, n_speakers: int):
    """Yield progress messages, then the finished list of utterances."""
    yield tr("Reading the recording…", "正在读取录音…")
    audio = engine.load_audio(path)
    minutes = len(audio) / engine.SAMPLE_RATE / 60

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        np.save(tmp / "audio.npy", audio)
        # Both steps run at the same time, in separate processes.
        jobs = {tr("Transcription", "转写"): (_start(["transcribe", str(tmp / "audio.npy"), str(tmp / "text.json"),
                               "translate" if translate else "transcribe", "auto"],
                              tmp / "text.log"), tmp / "text.json", tmp / "text.log")}
        if n_speakers != 1:
            jobs[tr("Speaker detection", "区分说话人")] = (_start(["diarize", str(tmp / "audio.npy"), str(tmp / "turns.json"),
                                     str(n_speakers)], tmp / "turns.log"),
                             tmp / "turns.json", tmp / "turns.log")
        t0 = time.time()
        try:
            while any(proc.poll() is None for proc, _, _ in jobs.values()):
                if any(proc.poll() for proc, _, _ in jobs.values()):
                    break  # one failed: no point waiting for the other
                length, estimate = max(1, round(minutes)), max(1, round(minutes / 12))
                elapsed = _clock(time.time() - t0)
                yield tr(f"Transcribing {length} min of audio, about {estimate} min · {elapsed} elapsed",
                         f"正在转写 {length} 分钟的录音，大约需要 {estimate} 分钟 · 已用 {elapsed}")
                time.sleep(1)
            for what, (proc, out, log) in jobs.items():
                if proc.poll() or (proc.poll() == 0 and not out.exists()):
                    tail = log.read_text(errors="ignore").strip().splitlines()[-3:]
                    raise RuntimeError(tr(f"{what} failed (code {proc.returncode}): ",
                                          f"{what}失败（代码 {proc.returncode}）：") + " | ".join(tail))
            result = json.loads((tmp / "text.json").read_text())
            turns = [tuple(t) for t in json.loads((tmp / "turns.json").read_text())] \
                if n_speakers != 1 else []
        finally:
            for proc, _, _ in jobs.values():
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait()
                _jobs.discard(proc)
    yield engine.merge(result, turns)


def _save(utts, stem: str) -> str:
    OUT_DIR.mkdir(exist_ok=True)
    text = engine.to_text(utts)
    (OUT_DIR / f"{stem}.txt").write_text(text, encoding="utf-8")
    (OUT_DIR / f"{stem}.srt").write_text(engine.to_srt(utts), encoding="utf-8")
    return text


def _speakers(utts) -> list[str]:
    return sorted({u.speaker for u in utts if u.speaker}, key=lambda s: int(s.split()[-1]))


# ---------- button handlers ----------

def run(file, mode, people):
    """Outputs: status, start button, results group, transcript, names group, name boxes, state."""
    boxes = [gr.skip()] * MAX_SPEAKERS

    def step(message, busy=True):
        return (message, gr.update(interactive=not busy, value=tr("Transcribing…", "转写中…") if busy else START),
                gr.update(visible=False), gr.skip(), gr.skip(), *boxes, gr.skip())

    if not file:
        yield step(tr("Choose a recording first", "请先选择一个录音文件"), busy=False)
        return
    n = SPEAKERS[people]
    if n != 1 and not can_label_speakers():
        yield step(tr("To label speakers, finish the setup below, or set the number of speakers to 1",
                      "区分说话人还没设置好，请先完成下面的设置，或把人数选成“1 人”"), busy=False)
        return

    utts = None
    try:
        for item in _transcribe(file, MODES[mode], n):
            if isinstance(item, str):
                yield step(item)
            else:
                utts = item
    except Exception as e:  # noqa: BLE001 - show any failure in the window
        yield step(f"❌ {e}", busy=False)
        return
    if not utts:
        yield step(tr("No speech found in this recording", "这段录音里没有听到说话声"), busy=False)
        return

    stem = f"{Path(file).stem}_{datetime.now():%Y%m%d-%H%M%S}"
    text = _save(utts, stem)
    names = _speakers(utts)[:MAX_SPEAKERS]
    boxes = [gr.update(visible=i < len(names), value="",
                       label=names[i] if i < len(names) else "") for i in range(MAX_SPEAKERS)]
    yield (tr("✅ Done. Transcript saved.", "✅ 完成，文字稿已自动保存"), gr.update(interactive=True, value=START),
           gr.update(visible=True), text, gr.update(visible=bool(names)), *boxes, (utts, stem))


def rename(state, *names):
    """Put real names into the transcript and update the saved files."""
    utts, stem = state
    mapping = {old: new.strip() for old, new in zip(_speakers(utts), names) if new and new.strip()}
    return _save([replace(u, speaker=mapping.get(u.speaker, u.speaker)) for u in utts], stem)


def ask_ai(service, task, own_prompt, text, state):
    """Outputs: AI status, button, answer."""
    custom = task == OWN_PROMPT
    if custom and not (own_prompt or "").strip():
        yield tr("Write a prompt first", "请先写 prompt"), gr.skip(), gr.skip()
        return
    if custom:  # remembered for next time
        engine.CONFIG_DIR.mkdir(exist_ok=True)
        PROMPT_FILE.write_text(own_prompt, encoding="utf-8")
    request = own_prompt if custom else assistant.SUMMARY
    suffix = f"ai_{datetime.now():%H%M%S}" if custom else "summary"
    busy = gr.update(interactive=False)
    try:
        for message, answer in assistant.ask(service, request, text, _jobs):
            if answer is None:
                yield message, busy, gr.update(visible=False)
            else:
                (OUT_DIR / f"{state[1]}_{suffix}.md").write_text(answer + "\n", encoding="utf-8")
                yield message, busy, gr.update(visible=True, value=answer)
        yield gr.skip(), gr.update(interactive=True), gr.skip()
    except Exception as e:  # noqa: BLE001 - show any failure in the window
        yield f"❌ {e}", gr.update(interactive=True), gr.update(visible=False)


def last_prompt() -> str:
    return PROMPT_FILE.read_text(encoding="utf-8") if PROMPT_FILE.exists() else ""


def show_file(state):
    subprocess.run(["open", "-R", str(OUT_DIR / f"{state[1]}.txt")])


def open_folder():
    OUT_DIR.mkdir(exist_ok=True)
    subprocess.run(["open", str(OUT_DIR)])


def save_token(token):
    if not token or not token.strip().startswith("hf_"):
        return tr("The token should start with hf_", "token 应该以 hf_ 开头，请检查一下"), gr.skip()
    engine.save_token(token)
    return tr("✅ Speaker labels are ready", "✅ 设置好了，可以区分说话人"), gr.update(visible=False)


# ---------- layout ----------

with gr.Blocks(title="Meeting Transcriber") as demo:
    state = gr.State()

    # Top: the recording on the left, options on the right.
    with gr.Row(equal_height=True):
        file = gr.File(label=tr("Audio or video", "录音或视频"), type="filepath", height=170,
                       elem_id="file")
        with gr.Column():
            with gr.Row():
                people = gr.Dropdown(list(SPEAKERS), value=list(SPEAKERS)[0], filterable=False,
                                     label=tr("Number of speakers", "几个人说话"), min_width=140)
                mode = gr.Dropdown(list(MODES), value=list(MODES)[0], filterable=False,
                                   label=tr("Translation", "翻译"), min_width=140)
            go = gr.Button(START, variant="primary", size="lg")
    status = gr.Markdown(elem_id="status")

    with gr.Group(visible=not can_label_speakers()) as setup:
        gr.Markdown(tr(
            "**One-time setup:** labelling speakers needs a free Hugging Face token\n"
            "1. Sign in at [huggingface.co](https://huggingface.co) and accept the terms on the "
            "[model page](https://huggingface.co/pyannote/speaker-diarization-community-1)\n"
            "2. [Create a Read token](https://huggingface.co/settings/tokens) and paste it below",
            "**首次设置：** 区分说话人需要一个免费的 Hugging Face token\n"
            "1. 登录 [huggingface.co](https://huggingface.co)，在"
            "[模型页面](https://huggingface.co/pyannote/speaker-diarization-community-1)同意使用条款\n"
            "2. [新建一个 Read token](https://huggingface.co/settings/tokens)，粘贴到下面"
        ))
        token = gr.Textbox(show_label=False, type="password", placeholder="hf_...")
        gr.Button(tr("Save", "保存")).click(save_token, token, [status, setup])

    # After transcription: the transcript on the left, AI on the right.
    with gr.Row(visible=False) as results:
        with gr.Column():
            transcript = gr.Textbox(label=tr("Transcript", "文字稿"), lines=14, max_lines=14,
                                    interactive=False, buttons=["copy"])
            with gr.Group() as names_group:
                with gr.Row():
                    name_boxes = [gr.Textbox(visible=False, min_width=120,
                                             placeholder=tr("Enter name", "输入名字"))
                                  for _ in range(MAX_SPEAKERS)]
                apply_names = gr.Button(tr("Replace with these names", "替换成真实名字"), size="sm")
            reveal = gr.Button(tr("Show file in Finder", "在 Finder 中显示文件"), size="sm")
        with gr.Column():
            with gr.Group():
                service = gr.Radio(list(assistant.SITES), value="ChatGPT",
                                   label=tr("AI (your own account)", "AI（用你自己的账号）"))
                task = gr.Radio([SUMMARIZE, OWN_PROMPT], value=SUMMARIZE,
                                label=tr("What to do", "做什么"))
                own_prompt = gr.Textbox(
                    value=last_prompt, visible=False, lines=3, label="Prompt",
                    placeholder=tr("For example: Draft a follow-up email to everyone in the meeting",
                                   "例如：帮我写一封会后跟进邮件"))
                ask = gr.Button(tr("Send transcript to AI", "把文字稿发给 AI"))
            ai_status = gr.Markdown()
            answer = gr.Markdown(visible=False, container=True, max_height=420, buttons=["copy"])

    folder = gr.Button(tr("Open past transcripts", "打开以前的文字稿"), variant="secondary", size="sm")

    go.click(run, [file, mode, people],
             [status, go, results, transcript, names_group, *name_boxes, state],
             show_progress="hidden")
    go.click(lambda: ("", gr.update(visible=False)), None, [ai_status, answer],
             show_progress="hidden")  # clear the previous recording's answer
    task.change(lambda t: gr.update(visible=t == OWN_PROMPT), task, own_prompt,
                show_progress="hidden")
    ask.click(ask_ai, [service, task, own_prompt, transcript, state], [ai_status, ask, answer],
              show_progress="hidden")
    apply_names.click(rename, [state, *name_boxes], transcript, show_progress="hidden")
    reveal.click(show_file, state)
    folder.click(open_folder)


# ---------- native window ----------

def _brand_as_app():
    """Show our name and icon in the Dock/menu bar instead of Python's."""
    from AppKit import NSApplication, NSImage
    from Foundation import NSBundle
    NSBundle.mainBundle().infoDictionary()["CFBundleName"] = "Meeting Transcriber"
    icon = HERE / "Meeting Transcriber.app/Contents/Resources/AppIcon.icns"
    image = NSImage.alloc().initWithContentsOfFile_(str(icon))
    if image:
        NSApplication.sharedApplication().setApplicationIconImage_(image)


def main():
    import webview

    # Port is picked automatically; only this Mac can reach it.
    _, url, _ = demo.queue().launch(server_name="127.0.0.1", inbrowser=False, show_error=True,
                                    prevent_thread_lock=True, css=CSS,
                                    theme=gr.themes.Default(primary_hue="blue"))
    _brand_as_app()
    webview.create_window("Meeting Transcriber", url, width=1120, height=800, min_size=(760, 560))
    webview.start()  # returns when the window is closed

    for proc in list(_jobs):
        proc.terminate()
    os._exit(0)


if __name__ == "__main__":
    main()
