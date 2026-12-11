# Cognitive Agent Lab 0.3.4

Windows 11 本地多模态实验工作台，沿用 V0.1 的 FastAPI、浏览器界面和 SQLite 数据库。

## 安装与启动

1. 运行 `release/CognitiveAgentLab-0.3.4-Setup.exe`，在「Select Destination Location」输入安装路径或点击 Browse。首次安装和升级时均可编辑路径。在附加任务页勾选「创建桌面快捷方式」后，可使用默认图标或浏览选择自己的 `.ico` 文件。从开始菜单或桌面打开 Cognitive Agent Lab。工作台在独立桌面窗口中打开。关闭窗口会退出本次启动的推理引擎并释放显存。
2. Windows 安装包含 Ollama 命令行引擎、NVIDIA CUDA 13 与 CPU 运行库，以及 Whisper-small 语音识别模型。界面使用 Windows 的 Microsoft Edge WebView2 Runtime。本机 Qwen 权重自动从原 Ollama 模型目录读取，也支持已有的 `OLLAMA_MODELS` 设置。
3. 在 Local Model 中输入 `qwen3-vl:2b` 并点 Pull，完成后选择该模型。它支持文字和摄像头。文字对话可切换 `qwen3:1.7b` 或 `qwen3:4b`。模型权重由 Ollama 管理。8 GB 显存机器可先用一个视觉模型完成两项任务。
4. 选择麦克风或摄像机后即可进入语音或视觉对话。Whisper 在 CPU 上转写语音。朗读默认使用安装包内置的 Kokoro 普通话音色，也可选择 Windows 系统语音。
5. 已备好的模型可以断网运行。首次在新电脑获取 Qwen 权重，可在应用内点 Pull，或从已有机器复制完整的 Ollama 模型目录。升级自旧版时，人物与实验数据继续使用原 SQLite 库；窗口使用独立的 WebView2 配置，首次打开时请核对设备选择及摄像头、麦克风权限。

## 模型管理

打开左侧「设置 → 模型管理」。在「当前对话与视觉模型」中切换已安装的 Qwen，主界面和设置共享同一选择。列表显示常用文字、视觉模型的用途和大小。点「下载」可查看当前文件进度，关闭设置后下载会继续。完成后点「使用」即可切换，也可手动输入其他本地 Qwen 标签。麦克风转写使用内置 Whisper，朗读音色在「设备与语音」中调整。

## 可选 OpenAI 多模态对话

在「设置 → 模型管理 → 推理服务」选择「联网 · OpenAI API」。在本机输入 API Key 后保存，或在启动工作台前设置环境变量 `OPENAI_API_KEY`。Windows 凭据管理器中保存的密钥优先。默认模型为 `gpt-5.4-mini`，可改为你的项目可用、支持图像输入和 Responses API 的 GPT 模型 ID。

文字和摄像头单帧通过 HTTPS 发送给 OpenAI。连续语音先由本地 Whisper 转写，回答流式返回并由本地 Kokoro 朗读。请求会携带用户填写的附加指令、当前选中人物的资料，以及同人物同模式最近的 GPT 对话，最多 12 条消息。费用由所用 OpenAI API 项目承担。切回「本机 · Qwen」可使用离线推理和本地 CUDA 加速。[OpenAI 图像输入指南](https://developers.openai.com/api/docs/guides/images-vision)

## 设备设置

点击「授权并列出全部设备」，在本地确认框中授权。工作台可以直接列出 WebView2 可用的设备，无需先打开系统默认麦克风或摄像头；可以分别授权，也可以重置授权。虚拟摄像源是否有画面取决于对应驱动及发送端。

从左侧打开 **设置 → 设备与语音**，分别选择麦克风、扬声器或耳机、摄像机。每项都可以选「系统默认」。第一次使用可点击授权按钮以显示设备名称。在 Edge 中，授权麦克风也能让更多播放设备出现在列表中。点击「播放测试语音」试听当前选择，插拔外设后可刷新列表。

设置按本机浏览器配置保存。摄像机在预览中可直接切换，麦克风从下一段录音起生效。切换扬声器会停止当前朗读，下一次朗读使用新设备。

设置中的「CUDA 加速」适用于下一次 Qwen 对话或识图。关闭时强制 CPU 推理，开启时交由引擎按可用显存安排 GPU 加载。重新打开设置可看到当前加载模型的实际显存用量。Whisper 和 Kokoro 均在 CPU 上运行。

## 离线中文音色

内置 Kokoro-82M 的 8 种普通话预设。默认「晓晓」，可在设备设置中切换、试听并调整语速，也可选择 Windows 系统语音。音色和语速保存在本地工作台配置中。安装包构建使用当前用户模型目录中的 [sherpa-onnx Kokoro INT8 v1.0 压缩包](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2)，解压至与 whisper-small 并列的目录，终端用户由安装程序自动安装。

小智官方控制台在「智能体 → 配置 → 角色音色」中提供音色选择和试听。[小智控制台指南](https://docs.xiaozhi.me/zh/console/)

小智开源社区服务端在配置文件的 `selected_module.TTS` 中指定提供方，`TTS.EdgeTTS.voice` 对应微软线上音色 `zh-CN-XiaoxiaoNeural`。本工作台使用 Kokoro 自带的普通话音色在本机合成。[小智社区配置文件](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/main/xiaozhi-server/config.yaml) · [Kokoro 音色表](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)

## 回复朗读

开启「自动朗读回复」时，工作台预加载本地音色。Qwen 开始输出后，首个短句即可进入语音合成；播放时会提前合成下一段。回复下方的「首声」从提交给 Qwen 算到播放器开始播放，麦克风停顿检测及转写耗时另计。文字和麦克风对话都默认自动朗读 AI 回复。点「停止朗读」可随时打断，回复下方的「重听」可再次播放。关闭「自动朗读回复」后会记住静音偏好。音频输出可在设备设置里选择扬声器或耳机。

## 实验操作

- **连续语音对话**：选择模型并勾选连续语音，允许麦克风权限。检测到声音后，停顿约 0.8 秒即提交，每段最长 20 秒。转写、回答与朗读完成后恢复监听。可手动停止朗读或结束对话。Mic 按钮仍支持单次录音后编辑文字。
- **环境观察**：开启摄像头并选择具备 vision 能力的模型。用 Analyze frame 抓取一帧，或勾选每 15 秒观察。窗口在前台、空闲且未开启连续语音时才会自动分析。语音对话也可手动勾选附带摄像头画面。
- **人物记忆**：Manage Agents 中创建人物并录入授权资料。在右侧选择人物后，对话按模式和人物分别读取最近 12 条记录。选择人物后可展开「人物记忆条目」补充原始资料、参与者陈述或待验证的模型推测。最近 12 条记忆按来源加入该人物的提示。人物背景保存在 agents 表，人类输入和模型回复按角色及来源写入 events 表。导出 JSON 可查看每条记录的模型、人物 ID、时间和来源。图片及录音不写入实验库。
- **旧数据**：源码版继续使用项目的 `data/lab.sqlite3`。安装版使用 `%LOCALAPPDATA%\CognitiveAgentLab\lab.sqlite3`；首次启动安装版前可将旧库复制到此位置。若目标已有数据库，先备份并保留两个库。V0.1 缺少人物归属的历史保留在导出中。卸载程序保留用户数据。
- **桌面与装置**：当前入口使用电脑的麦克风和摄像头。连续语音采用分轮对话；小智 ESP32 的 WebSocket/Opus 设备协议属于后续硬件接入工作。

## 源码运行与打包

安装 Python 3.11 后双击 `start_windows.bat`。也可以从项目根目录运行：

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-voice.txt pytest "httpx<0.29" pyinstaller
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python desktop.py
```

构建 Windows 安装包时，准备 Inno Setup 6、Ollama Windows 命令行运行库（含 lib/ollama/cuda_v13）和完整的 Whisper-small 权重，然后运行 `.\build_windows.ps1`。默认从当前用户的 Ollama 安装目录和本应用的语音模型目录打包，也可用 `CAL_ENGINE_DIR` 和 `CAL_ASR_MODEL` 指定构建输入。Qwen 权重可在工作台内下载。

Windows 源码版通过同一个入口管理开发机上的引擎。开发调试时显式设置 `OLLAMA_URL` 可切换到已有的回环地址服务；应用只负责关闭自己创建的进程。
