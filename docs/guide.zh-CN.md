# Cognitive Agent Lab 中文手册

[返回项目首页](../README.md) · [观看 67 秒操作演示](../README.md#walkthrough) · [English guide](guide.en.md)

## 安装 Windows 版

1. 在 [v0.5.3 发布页](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/tag/v0.5.3) 下载 `CognitiveAgentLab-0.5.3-Lite-Setup.exe` 和同名的 `.sha256` 文件。在下载目录打开 PowerShell，运行以下命令，核对输出的哈希值与校验文件中的值是否相同。

   ```powershell
   Get-FileHash .\CognitiveAgentLab-0.5.3-Lite-Setup.exe -Algorithm SHA256
   ```

2. 运行安装程序，选择安装位置、是否创建桌面快捷方式，以及是否使用自定义 `.ico` 图标。默认目录为 `%LOCALAPPDATA%\Programs\CognitiveAgentLabLite`。桌面界面使用 Windows 11 x64 和 WebView2。
3. 启动 Lite 版。若已安装完整版，请先退出完整版。两个入口共用本机数据库和 `127.0.0.1:8765`。Lite 可以复用已有资源，安装包本身不含模型权重。

## 选择本地模型

打开 **设置 → 模型管理 → 对话与视觉**，在 **推理服务** 选择 **本机 · Ollama**。点模型卡片上的 **下载**，完成后点 **使用**。日后点工作台顶部的模型名即可切换。软件会管理本机推理引擎，无需另开 Ollama 窗口。

| 想做什么 | 建议先试 | 约需下载 |
| --- | --- | ---: |
| 用文字或语音访谈 | `qwen3:1.7b` | 1.4 GB |
| 问摄像头画面里有什么 | `qwen3-vl:2b` | 1.9 GB |
| 结合图片和文字多轮追问 | `qwen3.5:4b` | 3.3 GB |
| 阅读和解释代码 | `qwen2.5-coder:3b` | 1.8 GB |

首次下载本地模型时，缺少的 Ollama 引擎会先下载，包含 CPU 和 CUDA 13 运行库，约 715 MB。[模型库](../app/static/model-catalog.json) 有 14 个预设，可按名称、标签、用途或 **已安装** 筛选，也可手动输入其他 Qwen 标签。表中是下载量，运行时显存占用随模型和上下文变化。

![模型管理中的本地模型、大小和选择按钮](images/models.png)

- 下载过程中可以关闭设置面板。引擎和语音资源支持中断后续传，通过 SHA-256 校验后才启用。首次获取需要能访问 GitHub、Hugging Face 和相应模型仓库。下载完成后，选用本机模型和本地语音即可断网使用。
- 在 **设置 → 设备与语音** 勾选 **CUDA 加速** 后，发送一条本地消息，再打开设置查看已加载模型的实际显存用量。引擎会按可用显存安排加载。关闭后，下一次本地推理使用 CPU。Zipformer、Whisper 和 Kokoro 始终使用 CPU。在线模型由服务商运行。

## 用一段访谈检验人物记忆

1. 打开 **会话工具 → 新建人物**，填写人物名称和已获授权的背景资料，点 **创建人物**。展示结果时请标明这是模拟人物。
2. 选中该人物，展开 **人物记忆条目**。把访谈原话标为 **参与者陈述**，点 **保存记忆**。档案材料选 **原始人物资料**，模型的推断单独标为 **待验证的模型推测**。
3. 在同一人物和模式下，先问开放问题，再换一种问法。可以照着下面这组例子做一次。

   > 参与者陈述　我从大二开始健身，一直坚持到大学毕业，差不多三年。
   >
   > 第一问　你从什么时候开始健身？坚持了多久？
   >
   > 追问　这是最近才开始的爱好吗？

4. 对照原话，标出回答中有依据、缺少依据或互相冲突的细节。演示里两次回答有矛盾。再试一次时，可以把追问改成「这件事是从哪一年开始的？」观察模型如何处理原文没有交代的年份。
5. 按 **Ctrl+K** 搜索近期输入，点记录返回对应模式和人物。**导出记录** 会保存整个实验库的对话事件，可能涉及其他人物。分享 JSON 前请筛选并脱敏。

## 录音和朗读

在 **设置 → 模型管理 → 语音模型** 下载需要的组件。只打字时可以跳过。若想边说边看到文字并听到回答，先下载 Zipformer 和 Kokoro。

| 组件 | 约需下载 | 用途 |
| --- | ---: | --- |
| [Zipformer](https://huggingface.co/csukuangfj/sherpa-onnx-streaming-zipformer-bilingual-zh-en-2023-02-20) | 198 MB | **本地流式 · 中英文** 每 80 毫秒通过本机 WebSocket 传递一段音频，输入框上方显示临时转写。 |
| Whisper small | 487 MB | **整段识别 · Whisper 多语言** 在连续对话中等待约 0.8 秒停顿，再转写整段话。 |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) | 151 MB | 分短语合成并连续播放，内置 8 种普通话音色，默认「晓晓」。 |

1. 打开 **设置 → 设备与语音**，点 **授权并列出全部设备**，也可分别授权或重置授权。选择麦克风、扬声器或耳机和摄像机。插拔设备后刷新列表。若设备名不全，先确认麦克风权限。
2. 选择语音处理模式、音色和语速。用 **播放测试语音** 确认输出设备，用 **试听音色** 比较音色。Windows 系统语音依赖已安装的语言包，使用系统播放路径。切换输出会停止当前朗读，麦克风切换从下一段录音生效。
3. 点红色麦克风录一段话，停止后可先修改文字再发送。使用侧栏的 **连续语音对话** 时，停顿后自动提交，每段最长 20 秒。录音和朗读轮流进行，读完恢复监听。
4. **朗读回复** 默认开启。点 **停止朗读** 打断，点回复下方的 **重听** 再听一遍。**首声** 从提交给模型算到开始播放，停顿检测和转写时间另计。Kokoro 播放前会去除低频漂移，衰减 4.8 kHz 和 9.6 kHz 的固定尖音。

在 **对话风格** 选择 **小智式自然聊天**，下一轮起会尽量以简短口语接话，模型和音色沿用当前选择。可随时切回 **标准助手**。这个选项参考[小智社区的角色配置](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/docs/Deployment.md)。桌面端使用电脑麦克风，尚未接入小智 ESP32 设备协议。小智的[控制台音色](https://docs.xiaozhi.me/zh/console/)和[社区服务端的在线音色配置](https://github.com/xinnan-tech/xiaozhi-esp32-server/blob/main/main/xiaozhi-server/config.yaml)由各自的服务管理。

## 摄像头观察

选择支持图片输入的模型，打开 **会话工具 → 开启摄像头**，检查预览。可以在设备设置里直接换摄像头。使用虚拟摄像头时，请同时检查驱动和发送端。

- 点 **分析画面**，模型会描述一张快照。要问具体问题，勾选 **附带画面**，输入或说出问题。
- 勾选 **每 15 秒观察一次环境** 后，只有窗口可见、工作台空闲且未开启连续语音时才会自动分析。在线服务会逐次接收画面，可能产生多次费用。结束时取消勾选并关闭摄像头。

## 选用在线服务

在 **设置 → 模型管理 → 对话与视觉 → 推理服务** 中选择带有 **联网** 字样的服务，填写密钥并保存。使用在线对话可跳过本地对话模型和引擎，语音识别与朗读仍在本机完成。Windows 凭据管理器中保存的密钥优先于启动前设置的环境变量。

| 服务 | 应用内预设 | 密钥和接入说明 |
| --- | --- | --- |
| 通义千问 Qwen | 默认 Qwen3.5 Flash，另有 Qwen3.5 Plus 和 Qwen3 VL Plus | [获取百炼密钥](https://help.aliyun.com/zh/model-studio/get-api-key/)，核对[地域](https://help.aliyun.com/zh/model-studio/base-url)。北京用 `DASHSCOPE_API_KEY`，新加坡用本应用约定的 `DASHSCOPE_INTL_API_KEY`。两地凭据分别保存。 |
| 豆包 | Seed 2.1 Lite、2.1 Pro、2.0 Mini | 在[方舟控制台](https://ark.volcengine.com/region:cn-beijing/apikey)按[密钥指南](https://docs.volcengine.com/docs/ark/api-key?lang=zh)创建密钥，或用 `ARK_API_KEY`。可输入 `doubao-` 开头的[模型 ID](https://docs.volcengine.com/docs/ark/model-list?lang=zh)或 `ep-` 开头的接入点 ID，识图需要支持图片输入。 |
| OpenAI | 默认 `gpt-5.4-mini` | 使用 `OPENAI_API_KEY`，也可在应用中保存密钥。自选 GPT 模型需在当前项目可用，并支持 Responses API 和[图像输入](https://developers.openai.com/api/docs/guides/images-vision)。 |

- 千问和豆包的 **测试连接** 只发送固定短消息，不附带历史、人物或图片。测试和正式请求都可能收费。千问返回 401 时，请核对密钥所属地域和计费方案。
- 千问使用[流式接口](https://help.aliyun.com/zh/model-studio/qwen-api-via-openai-chat-completions)和[单帧识图](https://help.aliyun.com/zh/model-studio/vision)，豆包使用[方舟 Chat API](https://docs.volcengine.com/docs/ark/chat-api?lang=zh)。应用为千问和豆包预设关闭了深度思考，豆包自定义接入点沿用[服务端设置](https://docs.volcengine.com/docs/ark/deep-thinking?lang=zh)。
- 发送时，所选服务会收到本轮文字或最终转写、附带画面、附加指令、当前人物资料及最近 12 条记忆，以及同一服务、模式和人物最近至多 12 条对话消息。千问还按地域分开。切换同一服务内的模型会保留符合条件的历史。麦克风音频和临时转写留在本机。

## 数据与迁移

| 内容 | 位置 |
| --- | --- |
| 安装版数据库 | `%LOCALAPPDATA%\CognitiveAgentLab\lab.sqlite3` |
| 源码版数据库 | `data\lab.sqlite3` |
| Lite 下载的引擎和语音组件 | `%LOCALAPPDATA%\CognitiveAgentLab\components` |
| 对话和视觉模型 | 已有的 Ollama 模型目录，支持 `OLLAMA_MODELS` |

SQLite 的 `agents` 表保存人物背景，`events` 记录角色、来源、模型、人物 ID 和时间。原始录音与图片不写入实验库。V0.1 中未分配人物的旧记录仍可导出。卸载会保留用户数据。

迁移前先退出所有版本并备份数据库。若目标位置没有数据库，可在首次启动前将旧库复制过去。若已有文件，请分别保留两份，避免覆盖。

## 从源码运行和打包

在 Windows 安装 Python 3.11。双击 `start_windows.bat` 可启动基础版。要运行语音版和测试，请在项目根目录执行以下命令。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-voice.txt pytest "httpx<0.29" pyinstaller
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python desktop.py
```

- **Lite**　安装 Inno Setup 6，运行 `.\build_windows.ps1 -Lite`。下载项见[组件清单](../app/static/component-catalog.json)。
- **完整版**　准备带 `lib\ollama\cuda_v13` 的 Ollama Windows 运行库。运行 `.\prepare_voice.ps1` 和 `.\prepare_stream_asr.ps1`，将 [Kokoro INT8 v1.0](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2) 解压到 `%LOCALAPPDATA%\CognitiveAgentLab\models` 下，与 `whisper-small` 目录并列。运行 `.\build_windows.ps1`。可用 `CAL_ENGINE_DIR` 和 `CAL_ASR_MODEL` 覆盖引擎与 Whisper 的构建路径。Qwen 权重仍在工作台内下载。
- **本地调试**　可通过 `OLLAMA_URL` 指向已有的回环地址服务。应用只关闭自己启动的进程。

界面布局参考 [Meetily Community](https://github.com/Zackriya-Solutions/meetily/tree/2166bc6fe3ba585580f3f94b79cda7e7b91deb76/frontend)，图标使用 Lucide。详见[第三方许可](../licenses/)。
