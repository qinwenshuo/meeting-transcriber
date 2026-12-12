# Meeting Transcriber 会议转写

[English](README.md)

一个 Mac 应用，把会议录音转成文字，并标出谁在什么时候说了什么。
转写全部在你自己的 Mac 上完成，录音不会上传，也不收费。

![左边是文字稿，右边是 AI 摘要](docs/screenshot.jpg)

## 能做什么

- **转写**音频或视频（mp3、m4a、wav、mp4 等），自动识别语言。
- **区分说话人**，标成 Speaker 1、Speaker 2，可以换成真实名字。
- **AI 摘要**，也可以自己写 prompt。用你自己的 ChatGPT、Claude 或 Gemini 账号，不需要 API key。
- **翻译成英文**（可选，需要另外下载 3GB）。
- **自动保存**为文字稿（`.txt`）和字幕（`.srt`）。

在 M4 Pro 上，24 分钟的录音用了 2 分钟。它处理已经录好的文件，不能录音，也不能实时转写。

## 需要什么

- Apple Silicon 的 Mac（M1 或更新）
- 约 4GB 可用空间
- [Homebrew](https://brew.sh/zh-cn/)

## 安装

打开"终端"，运行：

```bash
git clone https://github.com/qinwenshuo/meeting-transcriber.git
cd meeting-transcriber
./setup.sh
```

脚本会安装缺少的 Python 3.13 和 ffmpeg，并下载转写模型（1.5GB）。
完成后，双击文件夹里的 **Meeting Transcriber.app**。请把它留在这个文件夹里，想方便打开可以拖到 Dock。

### 开启说话人区分（只需一次）

说话人模型是免费的，但作者要求先同意使用条款：

1. 在 [huggingface.co](https://huggingface.co) 注册一个免费账号。
2. 在[模型页面](https://huggingface.co/pyannote/speaker-diarization-community-1)同意使用条款。
3. [新建一个 token](https://huggingface.co/settings/tokens)，类型选 **Read**。
4. 粘贴到 app 里的设置框。

不想设置的话，把**几个人说话**选成"1 人"即可。

## 使用

1. 把录音拖进来，或点击选择文件。
2. 知道有几个人说话就选上，会更准。
3. 点**开始转写**，文字稿会出现在左边。
4. 可以填上说话人的真实名字，再点**替换成真实名字**。
5. 在右边选一个 AI，选**摘要**或**自己写 prompt**，再点**把文字稿发给 AI**。

所有结果都保存在个人文件夹下的 `Meeting Transcripts` 里。

### AI 怎么连接

| 服务 | 满足条件时，结果直接显示在 app 里 | 否则 |
|---|---|---|
| ChatGPT | 装了 ChatGPT Mac 应用（自带 Codex 工具）或 [Codex CLI](https://github.com/openai/codex)，并已登录 | 自动复制 prompt 和文字稿并打开网站，按 ⌘V 粘贴即可 |
| Claude | 装了 [Claude Code](https://claude.com/claude-code) 并已登录 | 同上 |
| Gemini | 不支持 | 同上 |

## 隐私

- 录音只在你的 Mac 上处理，不会上传。
- 只有点了**把文字稿发给 AI**，文字稿内容才会发给你选的那个服务。
- 录音前请确认参会的人都同意。

## 已知情况

- 几个人快速抢话时，个别字可能分到别人名下。
- 录音里安静的地方，Whisper 偶尔会凭空写出 "Thank you" 这样的短句。
- Mac 的首选语言是中文时，界面显示中文，否则显示英文。

## 遇到问题

- **打不开：** 重新运行 `./setup.sh`，再看 `~/.meeting-transcriber/app.log`。
- **被 macOS 拦截：** 下载 ZIP 时可能出现，因为 app 没有签名。请按上面的方法用 `git clone` 安装。
- **卸载：** 删除这个文件夹和 `~/.meeting-transcriber`。文字稿仍在 `~/Meeting Transcripts`。

## 许可证

[MIT](LICENSE)。模型是另外下载的，各自有自己的许可证。
