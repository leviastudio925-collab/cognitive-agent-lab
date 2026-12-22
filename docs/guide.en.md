# Cognitive Agent Lab user guide

[Project home](../README.md) · [Watch the 67-second walkthrough](../README.md#walkthrough) · [中文手册](guide.zh-CN.md)

The Windows interface is in Chinese. The steps below include the labels you will see on screen.

## Install on Windows

1. Download `CognitiveAgentLab-0.5.3-Lite-Setup.exe` and the matching `.sha256` file from the [v0.5.3 release](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/tag/v0.5.3). Open PowerShell in your download folder and compare the hash printed by this command with the one in the checksum file.

   ```powershell
   Get-FileHash .\CognitiveAgentLab-0.5.3-Lite-Setup.exe -Algorithm SHA256
   ```

2. Run the installer. Choose the destination, whether to create a desktop shortcut and an optional custom `.ico` file. The default location is `%LOCALAPPDATA%\Programs\CognitiveAgentLabLite`. The desktop app uses WebView2 on Windows 11 x64.
3. Start Lite. If the full edition is running, close it first. Both editions share the same database and `127.0.0.1:8765`. Lite ships without model weights and can reuse components from an existing installation.

## Choose a local model

Open **设置** (Settings) → **模型管理** (Model Manager) → **对话与视觉** (Chat & Vision). Under **推理服务** (Provider), choose **本机 · Ollama**. Click **下载** (Download) on a model card, then **使用** (Use). Click the model name at the top of the workspace to switch later. The app manages the Ollama runtime for you.

| Task | Suggested model | Download |
| --- | --- | ---: |
| Interview a persona by text or voice | `qwen3:1.7b` | 1.4 GB |
| Ask about a camera frame | `qwen3-vl:2b` | 1.9 GB |
| Ask follow-up questions about images | `qwen3.5:4b` | 3.3 GB |
| Read and explain code | `qwen2.5-coder:3b` | 1.8 GB |

If needed, the app downloads the Ollama runtime first, about 715 MB including CPU and CUDA 13 libraries. Search the [14 presets](../app/static/model-catalog.json) by name or tag, filter by task, or select **已安装** (Installed). You can also enter a Qwen tag manually. Download sizes are approximate. GPU memory use depends on the model and context length.

![Local model cards with download sizes and model selection controls](images/models.png)

- Downloads continue when you close Settings. Interrupted runtime and speech downloads can resume. The app checks their SHA-256 hashes before activation. Initial setup requires access to GitHub, Hugging Face and the relevant model registry. Once your models are ready, you can use local chat and speech offline.
- To check GPU use, open **设置 → 设备与语音** (Settings → Devices & Voice), enable **CUDA 加速**, send a local message, then reopen Settings. Check the loaded model’s actual GPU memory use. The runtime allocates layers according to available memory. Turn CUDA off to use the CPU on the next local request. Zipformer, Whisper and Kokoro run on the CPU. Cloud models run on the provider’s servers.

## Check a persona’s answers against an interview

1. Open **会话工具 → 新建人物** (Session tools → New persona). Enter a name and background information you have permission to use. Click **创建人物** (Create). Identify the persona as a simulation when sharing results.
2. Select the persona. Expand **人物记忆条目** (Memory notes), choose **参与者陈述** (Participant statement) for a direct quotation and click **保存记忆** (Save memory). Use **原始人物资料** for original records and **待验证的模型推测** for unverified model inferences.
3. Keep the same mode and persona. Ask an open question first and then change the wording. Here is an English version of the example in the walkthrough.

   > **Participant** — I started working out in my second year of university and kept going until graduation, almost three years.
   >
   > **First question** — When did you start working out? How long did you keep it up?
   >
   > **Follow-up** — Is this a hobby you took up recently?

4. Mark which details match the note, which lack evidence and which contradict an earlier answer. In the walkthrough, the two answers conflict. Try asking “What calendar year did you start?” to see how the model handles a detail missing from the note.
5. Press **Ctrl+K** to search recent inputs. Select an entry to return to its mode and persona. **导出记录** (Export) saves conversation events from the entire database, including other personas. Review and redact the JSON before sharing it.

## Speak and listen

Open **设置 → 模型管理 → 语音模型** (Settings → Model Manager → Speech models). You can skip this for text chat. For live transcription and spoken replies, start with Zipformer and Kokoro.

| Component | Download | What it does |
| --- | ---: | --- |
| [Zipformer](https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20) | 198 MB | **本地流式 · 中英文** streams Chinese and English audio in 80 ms chunks over a local WebSocket. Partial transcripts appear above the input box. |
| Whisper small | 487 MB | **整段识别 · Whisper 多语言** transcribes a complete utterance in multiple languages. Continuous mode waits for about 0.8 seconds of silence. |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) | 151 MB | Plays replies phrase by phrase. Choose from eight Mandarin voices. The default is 晓晓 (Xiaoxiao). |

1. In **设置 → 设备与语音** (Devices & Voice), click **授权并列出全部设备** (Allow and list all devices). You can grant access individually or reset permissions. Choose a microphone, speakers or headphones, and a camera. Refresh the list after connecting a device. If device names are missing, check microphone access.
2. Choose a recognition mode, voice and speed. Click **播放测试语音** to test the output and **试听音色** to preview the voice. Windows system voices use installed language packs and the system playback path. Switching output stops the current playback. A microphone change takes effect on the next recording.
3. Click the red microphone to record a single turn. Stop to edit the transcript before sending. For hands-free turns, select **连续语音对话** (Continuous voice chat). A pause submits the utterance, with a limit of 20 seconds per turn. Listening resumes after playback ends.
4. **朗读回复** (Read replies aloud) is on by default. Click **停止朗读** to interrupt or **重听** to replay. **首声** measures time from model submission to playback, excluding silence detection and transcription. The app removes low-frequency drift from Kokoro audio and attenuates tones at 4.8 and 9.6 kHz.

Under **对话风格** (Conversation style), **小智式自然聊天** encourages short conversational replies starting with the next turn. It keeps your selected model and voice. Switch back to **标准助手** (Standard assistant) at any time. The style draws on [Xiaozhi’s community setup](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/docs/Deployment.md). This desktop app uses the PC microphone and does not implement the Xiaozhi ESP32 device protocol. Xiaozhi’s [console voices](https://docs.xiaozhi.me/zh/console/) and [community server voice settings](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/main/xiaozhi-server/config.yaml) are managed separately.

## Ask about a camera frame

Select a vision model, open **会话工具 → 开启摄像头** (Session tools → Start camera) and check the preview. Switch cameras in device settings while the preview is open. For a virtual camera, check that its driver and source application are active.

- Click **分析画面** (Analyze frame) for a description of a single frame. To ask a specific question, select **附带画面** (Attach frame), then type or speak.
- **每 15 秒观察一次环境** checks for changes every 15 seconds while the window is visible, the app is idle and continuous voice chat is off. With a cloud provider, each observation sends an image and may incur a charge. Turn off observation and close the camera when finished.

## Connect a cloud provider

Under **设置 → 模型管理 → 对话与视觉 → 推理服务**, choose a service marked **联网** (Online). Enter an API key and click **保存** (Save). Cloud chat works without a local chat model or Ollama. Speech recognition and playback still run locally. Keys saved in Windows Credential Manager take precedence over environment variables set before launch.

| Provider | App presets | Credentials and configuration |
| --- | --- | --- |
| Qwen (通义千问) | Qwen3.5 Flash by default, Qwen3.5 Plus, Qwen3 VL Plus | [Create a Model Studio key](https://help.aliyun.com/zh/model-studio/get-api-key/) and match the [region](https://help.aliyun.com/zh/model-studio/base-url). Use `DASHSCOPE_API_KEY` for Beijing or this app’s `DASHSCOPE_INTL_API_KEY` for Singapore. The app stores the two credentials separately. |
| Doubao (豆包) | Seed 2.1 Lite, 2.1 Pro, 2.0 Mini | Use the [Ark console](https://ark.volcengine.com/region:cn-beijing/apikey) and [key guide](https://docs.volcengine.com/docs/ark/api-key?lang=zh) or set `ARK_API_KEY`. Enter a custom [model ID](https://docs.volcengine.com/docs/ark/model-list?lang=zh) starting with `doubao-` or an endpoint ID starting with `ep-`. Camera requests require image support. |
| OpenAI | `gpt-5.4-mini` by default | Set `OPENAI_API_KEY` or save your key in the app. Choose a GPT model available to your project that supports the Responses API and [image inputs](https://developers.openai.com/api/docs/guides/images-vision). |

- For Qwen and Doubao, **测试连接** (Test connection) sends a fixed short message without history, profile or images. Tests and regular requests may incur charges. For a Qwen 401 error, check the key’s region and billing plan.
- Qwen uses [streaming chat](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions) and [single-frame vision](https://help.aliyun.com/zh/model-studio/vision). Doubao uses the [Ark Chat API](https://docs.volcengine.com/docs/ark/chat-api?lang=zh). The app disables deep thinking for its Qwen and Doubao presets. Custom Doubao endpoints follow the [server configuration](https://docs.volcengine.com/docs/ark/deep-thinking?lang=zh).
- Each request includes your text or final transcript, any attached frame, extra instructions, the selected persona’s profile and up to 12 recent notes. It can also include up to 12 recent messages for the same provider, mode and persona. Qwen history is further separated by region. Switching models within a provider can retain matching history. Microphone audio and partial transcripts stay on your computer.

## Find and migrate data

| Data | Location |
| --- | --- |
| Installed desktop database | `%LOCALAPPDATA%\CognitiveAgentLab\lab.sqlite3` |
| Source checkout database | `data\lab.sqlite3` |
| Runtime and speech components downloaded by Lite | `%LOCALAPPDATA%\CognitiveAgentLab\components` |
| Chat and vision models | Existing Ollama model directory, including `OLLAMA_MODELS` overrides |

The SQLite `agents` table stores persona backgrounds. The `events` table records roles, sources, models, persona IDs and timestamps. Raw recordings and images are excluded from the database. Unassigned v0.1 events remain available in exports. Uninstalling the app preserves user data.

Before migrating, close all editions and back up the databases. If the destination is empty, copy your old database there before the first launch. If a file already exists, preserve both copies separately.

## Run and build from source

Install Python 3.11 on Windows. Double-click `start_windows.bat` for a basic setup. For voice support and tests, run these commands from the repository root.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-voice.txt pytest "httpx<0.29" pyinstaller
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python desktop.py
```

- **Lite build** — Install Inno Setup 6 and run `.\build_windows.ps1 -Lite`. See the [component manifest](../app/static/component-catalog.json) for downloadable resources.
- **Full build** — Prepare the Ollama Windows runtime including `lib\ollama\cuda_v13`. Run `.\prepare_voice.ps1` and `.\prepare_stream_asr.ps1`. Extract [Kokoro INT8 v1.0](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2) under `%LOCALAPPDATA%\CognitiveAgentLab\models` alongside `whisper-small`. Run `.\build_windows.ps1`. Use `CAL_ENGINE_DIR` and `CAL_ASR_MODEL` to override the runtime and Whisper build paths. Download Qwen weights in the app.
- **Local development** — Set `OLLAMA_URL` to use an existing loopback service. The app stops only processes it starts.

The layout draws on [Meetily Community](https://github.com/Zackriya-Solutions/meetily/tree/2166bc6fe3ba585580f3f94b79cda7e7b91deb76/frontend) and the icons come from Lucide. See [third-party notices](../licenses/).
