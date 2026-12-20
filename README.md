# Cognitive Agent Lab 0.5.3

Windows 11 本地多模态实验工作台，沿用 V0.1 的 FastAPI、浏览器界面和 SQLite 数据库。

## 安装与启动

1. 从 [GitHub Releases](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/tag/v0.5.3) 下载 `CognitiveAgentLab-0.5.3-Lite-Setup.exe`（约 109 MB），运行安装程序。安装时可以修改目录、选择是否创建桌面快捷方式以及使用自己的 `.ico` 图标。默认目录是 `%LOCALAPPDATA%\Programs\CognitiveAgentLabLite`。完整版与轻量版有独立的启动入口，共用本机数据和 8765 端口，请一次打开一个版本。
2. 打开「设置 → 模型管理 → 对话与视觉」。点选模型卡片上的「下载」，软件会先获取缺少的 Ollama 推理引擎（含 CUDA 13 和 CPU 运行库，约 715 MB），再获取所选模型。已有的 Ollama 模型目录和 `OLLAMA_MODELS` 设置可直接使用。文字对话可选 `qwen3:1.7b`，摄像头识图可选 `qwen3-vl:2b`。
3. 打开「语音模型」。实时中英文转写选 Zipformer，整段多语言转写选 Whisper small。下载 Kokoro 后可在「设置音色」选择 8 种普通话音色。只使用文字对话时可跳过语音模型。Windows 系统语音取决于已安装的语言包。
4. 引擎和语音资源由用户发起下载，保存到 `%LOCALAPPDATA%\CognitiveAgentLab\components`。下载期间可关闭设置面板。下载中断后可继续，文件通过 SHA-256 校验后才启用。首次下载需能访问 GitHub、Hugging Face 或相应的模型仓库。模型备齐后，本地推理可断网运行。若机器上已安装完整版，轻量版可以复用其现有资源。
5. 完整版安装包可通过 `build_windows.ps1` 单独构建，随包提供引擎、Zipformer、Whisper 和 Kokoro。两个版本的桌面界面均使用 Windows 的 WebView2。

## 工作台界面

浅色工作台采用可折叠侧栏、对话记录和悬浮麦克风控制条。按 Ctrl+K 搜索最近的输入记录，点击记录可返回对应模式及人物。单击红色麦克风录入一段语音；侧栏「连续语音对话」启动免手动提交的语音交互。「会话工具」包含摄像头、人物与实验指令，顶部模型名称可直接打开模型管理。界面布局参考采用 MIT 许可证的 [Meetily Community](https://github.com/Zackriya-Solutions/meetily/tree/2166bc6fe3ba585580f3f94b79cda7e7b91deb76/frontend)，图标使用本地 Lucide 字体。许可证随安装包提供。

## 模型管理

打开左侧「设置 → 模型管理」。按名称或标签搜索，按文字对话、摄像头识图、代码助手筛选，或点「已安装」查看本机模型。模型库提供 14 个预设，包括 Qwen3、Qwen3-VL、Qwen3.5、Qwen2.5-Coder、Gemma 3 及 Llama 3.2。卡片容量为下载文件大小。RTX 4060 8 GB 可先选 Qwen3 1.7B 做语音对话、Qwen3-VL 2B 做摄像头识图。主界面与设置共享同一选择。点「下载」可查看当前文件进度，关闭设置后下载会继续。完成后点「使用」即可切换，也可手动输入其他本地 Qwen 标签。麦克风转写可选择实时 Zipformer 或整段 Whisper，朗读音色在「设备与语音」中调整。

## 在线千问（阿里云百炼）

1. 在「设置 → 模型管理 → 对话与视觉 → 推理服务」选择「联网 · 通义千问 Qwen（阿里云百炼）」。无需安装 Ollama 或下载对话模型。默认使用北京地域的 Qwen3.5 Flash，可选 Qwen3.5 Plus 和 Qwen3 VL Plus。
2. 按[百炼官方指南](https://help.aliyun.com/zh/model-studio/get-api-key/)创建按量付费服务的 API Key。选择与密钥匹配的[地域](https://help.aliyun.com/zh/model-studio/base-url)，粘贴到软件内并保存。Windows 凭据管理器按地域分别保存密钥。也可以在启动软件前设置环境变量，北京使用 `DASHSCOPE_API_KEY`，新加坡使用本软件的 `DASHSCOPE_INTL_API_KEY`。已保存的凭据优先。
3. 点击「测试连接」会向所选模型发送一条固定短消息，不附带对话历史、人物资料或画面。测试和正式请求都可能产生费用。如果提示 401，请核对密钥所属地域和计费方案。
4. 对话采用[百炼流式接口](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions)，关闭深度思考，支持[摄像头单帧识图](https://help.aliyun.com/zh/model-studio/vision)。选择在线服务后，工作区会标明「联网」。语音转写和朗读仍需本地语音组件。

发送消息时，百炼会收到本轮文字、附带画面、附加指令、所选人物资料与记忆，以及同地域、同人物、同模式最近的千问对话（最多 12 条消息）。本地模型和 GPT 的历史不会自动发送到百炼。切换推理服务或地域会停止自动观察和连续录音。

## 在线豆包（火山方舟）

1. 打开「设置 → 模型管理 → 对话与视觉 → 推理服务」，选择「联网 · 豆包（火山方舟）」。默认选择 Seed 2.1 Lite，也可以切换到 Seed 2.1 Pro 或 Seed 2.0 Mini。无需安装 Ollama 或下载对话模型。[方舟模型列表](https://docs.volcengine.com/docs/ark/model-list?lang=zh)
2. 在[方舟控制台](https://ark.volcengine.com/region:cn-beijing/apikey)为对应项目创建 API Key，在软件中输入并保存。Windows 凭据管理器单独保存豆包密钥，也可以在启动前设置环境变量 `ARK_API_KEY`。已保存的凭据优先。[方舟 API Key 指南](https://docs.volcengine.com/docs/ark/api-key?lang=zh)
3. 使用自己的接入点时，请选择「自定义模型或接入点」，填写以 `doubao-` 开头的模型 ID 或以 `ep-` 开头的接入点 ID。识图需接入点支持图片输入。点击「测试连接」只发送一条固定短消息，不包含历史、人物资料或图片。测试和正式调用都可能产生费用。
4. 工作台通过[方舟 Chat API](https://docs.volcengine.com/docs/ark/chat-api?lang=zh)接收流式文字。为方便连续语音对话，三个预设都[关闭深度思考](https://docs.volcengine.com/docs/ark/deep-thinking?lang=zh)。自定义接入点沿用服务端设置。

发送时，方舟会收到本轮文字、附带的摄像头单帧、附加指令、所选人物资料与记忆，以及同模式同人物最近的豆包对话（最多 12 条消息）。模型之间切换会保留同一服务的近期对话。工作台不会把本地模型、千问或 GPT 的对话记录自动发给豆包。语音转写和朗读在本机完成。

## 可选 OpenAI 多模态对话

在「设置 → 模型管理 → 推理服务」选择「联网 · OpenAI API」。在本机输入 API Key 后保存，或在启动工作台前设置环境变量 `OPENAI_API_KEY`。Windows 凭据管理器中保存的密钥优先。默认模型为 `gpt-5.4-mini`，可改为你的项目可用、支持图像输入和 Responses API 的 GPT 模型 ID。

文字和摄像头单帧通过 HTTPS 发送给 OpenAI。连续语音先在本机转写，回答流式返回并由本地 Kokoro 朗读。请求会携带用户填写的附加指令、当前选中人物的资料，以及同人物同模式最近的 GPT 对话，最多 12 条消息。费用由所用 OpenAI API 项目承担。切回「本机 · Ollama」可使用离线推理和本地 CUDA 加速。[OpenAI 图像输入指南](https://developers.openai.com/api/docs/guides/images-vision)

## 设备设置

点击「授权并列出全部设备」，在本地确认框中授权。工作台可以直接列出 WebView2 可用的设备，无需先打开系统默认麦克风或摄像头；可以分别授权，也可以重置授权。虚拟摄像源是否有画面取决于对应驱动及发送端。

从左侧打开 **设置 → 设备与语音**，分别选择麦克风、扬声器或耳机、摄像机。每项都可以选「系统默认」。第一次使用可点击授权按钮以显示设备名称。在 Edge 中，授权麦克风也能让更多播放设备出现在列表中。点击「播放测试语音」试听当前选择，插拔外设后可刷新列表。

设置按本机浏览器配置保存。摄像机在预览中可直接切换，麦克风从下一段录音起生效。切换扬声器会停止当前朗读，下一次朗读使用新设备。

设置中的「CUDA 加速」适用于下一次本地模型对话或识图。关闭时强制 CPU 推理，开启时交由引擎按可用显存安排 GPU 加载。重新打开设置可看到当前加载模型的实际显存用量。Zipformer、Whisper 和 Kokoro 在 CPU 上运行。

## 离线中文音色

Kokoro-82M 提供 8 种普通话预设。试听、对话朗读和重听会在本机去除合成波形中的低频漂移，并衰减 4.8 kHz 和 9.6 kHz 的固定尖音。默认「晓晓」，可在设备设置中切换、试听并调整语速，也可选择 Windows 系统语音。音色和语速保存在本地工作台配置中。安装包构建使用当前用户模型目录中的 [sherpa-onnx Kokoro INT8 v1.0 压缩包](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2)，解压至与 whisper-small 并列的目录，轻量版通过软件内下载。

小智官方控制台在「智能体 → 配置 → 角色音色」中提供音色选择和试听。[小智控制台指南](https://docs.xiaozhi.me/zh/console/)

小智开源社区服务端在配置文件的 `selected_module.TTS` 中指定提供方，`TTS.EdgeTTS.voice` 对应微软线上音色 `zh-CN-XiaoxiaoNeural`。本工作台使用 Kokoro 自带的普通话音色在本机合成。[小智社区配置文件](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/main/xiaozhi-server/config.yaml) · [Kokoro 音色表](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md)

## 对话风格

在实时对话页顶部的「对话风格」选择「小智式自然聊天」，下一条文字或语音就会采用这个风格。闲聊时用简短口语接着上下文回答，遇到需要解释的问题仍可展开。朗读时会尽量把短语连起来。随时可切回「标准助手」。应用会记住选择，首次使用默认为标准助手。

该选项借鉴小智社区服务端的角色提示方式，使用当前选择的模型和朗读音色。本机模型可以离线使用，选择在线千问、豆包或 OpenAI 时沿用相应的 API 设置。[小智社区部署文档](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/docs/Deployment.md)

## 流式语音

「设置 → 设备与语音 → 语音处理模式」默认选择「本地流式 · 中英文」。麦克风音频每 80 毫秒经本机 WebSocket 送入 Zipformer，临时识别结果显示在输入框上方。单次录音按停止后可以编辑，连续对话在句末自动提交。录音与朗读轮流进行，可点「停止朗读」。

模型逐步生成文字，Kokoro 音色按短语合成。播放器收到第一段 PCM 就开始播放，并为接下来的音频安排连续的播放时间。支持的浏览器使用所选输出设备，Windows 系统音色沿用原有播放方式。选择本机对话模型时可全程离线。选择在线千问、豆包或 OpenAI 时依照当前设置发送最终文本和选定的图像，临时转写和麦克风音频均在本机处理。

开发环境先运行 `prepare_stream_asr.ps1` 准备校验过的权重。完整版自带这些文件，轻量版可在软件内下载。[Zipformer 模型来源](https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20)

## 回复朗读

开启「自动朗读回复」时，工作台预加载本地音色。Qwen 开始输出后，首个短句即可进入语音合成；播放时会提前合成下一段。回复下方的「首声」从提交给 Qwen 算到播放器开始播放，麦克风停顿检测及转写耗时另计。文字和麦克风对话都默认自动朗读 AI 回复。点「停止朗读」可随时打断，回复下方的「重听」可再次播放。关闭「自动朗读回复」后会记住静音偏好。音频输出可在设备设置里选择扬声器或耳机。

## 实验操作

- **连续语音对话**：选择模型并勾选连续语音，允许麦克风权限。本地流式模式实时显示临时转写，检测到句末停顿后提交一次最终文本，每段最长 20 秒。整段模式在停顿约 0.8 秒后交给 Whisper 转写。转写、回答与朗读完成后恢复监听。可手动停止朗读或结束对话。Mic 按钮仍支持单次录音后编辑文字。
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

构建轻量版时，准备项目 Python 环境与 Inno Setup 6，运行 `.\build_windows.ps1 -Lite`。资源清单位于 `app/static/component-catalog.json`。

构建 Windows 完整版时，准备 Inno Setup 6、Ollama Windows 命令行运行库（含 lib/ollama/cuda_v13）和完整的 Whisper-small 权重，运行 `prepare_stream_asr.ps1` 准备流式模型，然后运行 `.\build_windows.ps1`。默认从当前用户的 Ollama 安装目录和本应用的语音模型目录打包，也可用 `CAL_ENGINE_DIR` 和 `CAL_ASR_MODEL` 指定构建输入。Qwen 权重可在工作台内下载。

Windows 源码版通过同一个入口管理开发机上的引擎。开发调试时显式设置 `OLLAMA_URL` 可切换到已有的回环地址服务；应用只负责关闭自己创建的进程。
