# Cognitive Agent Lab

**[下载 Windows 版 · Download Lite](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/download/v0.5.3/CognitiveAgentLab-0.5.3-Lite-Setup.exe)**　·　[项目短片 · Film](#film)　·　[操作演示 · Walkthrough](#walkthrough)　·　[中文手册](docs/guide.zh-CN.md)　·　[English guide](docs/guide.en.md)

Cognitive Agent Lab 是一款 Windows 11 多模态对话工作台。你可以把访谈整理成人物记忆，用文字、语音或摄像头画面提问，再把模型的回答与原始记录逐条对照。

Cognitive Agent Lab is a Windows 11 app for exploring how AI retells a person’s story. Turn interview notes into a persona, ask questions by text or voice, add a camera frame, and compare the replies with the original account.

[![工作台中两次回答与参与者陈述的对照 · Two replies alongside the participant’s original account](docs/images/review.png)](docs/images/review.png)

*同一段记忆，两种回答。第一次问「坚持了多久」，模型说「差不多三年」。追问「是最近才开始的吗」，它又回答「是的」。*

*One note, two answers. Asked how long B had been working out, the model said “almost three years.” Asked if he had just started, it said “yes.”*

## 快速开始 · Quick start

**[v0.5.3 Lite](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/tag/v0.5.3) · Windows 11 x64 · 109 MB**　[SHA-256](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/download/v0.5.3/CognitiveAgentLab-0.5.3-Lite-Setup.exe.sha256)

| | 中文 | English |
| --- | --- | --- |
| **01** | 运行安装包，选择目录和桌面快捷方式。Lite 版不含模型权重。 | Run the installer and choose a folder and shortcut. Lite ships without model weights. |
| **02** | 打开 **设置 → 模型管理 → 对话与视觉**，选择 **本机 · Ollama**。下载 `qwen3:1.7b`，完成后点 **使用**。 | Open **Settings → Model Manager → Chat & Vision**. Choose **Ollama**, download `qwen3:1.7b` and click **使用** (Use). |
| **03** | 打开 **会话工具 → 新建人物**，填写资料并创建人物。在 **人物记忆条目** 里选择来源，保存一条已获授权的记录。 | Open **Session tools → New persona**. Add a profile, then open **Memory notes** and save one authorized statement with its source. |
| **04** | 回到对话，先问一个开放问题，再换种说法追问。点 **导出记录** 保存全部对话，分享前请检查其他人物的记录。 | Ask an open question, then rephrase it. Click **导出记录** (Export) to save all conversations as JSON. Check for other personas’ records before sharing. |

首次下载需要联网，下载完成后可离线使用。也可以选择在线千问、豆包或 OpenAI。在线服务会收到所选人物资料、记忆、相关对话及附带画面，调用可能产生费用。

Local models work offline after the initial download. Optional cloud providers include Qwen, Doubao and OpenAI. The selected provider receives the persona notes, relevant conversation and any attached frame. API charges may apply.

<a id="film"></a>

## 桌子对面，还是你吗？ · Beyond the Self

**02:58**　中英字幕 · Chinese and English subtitles　[下载 1080p 原片 · Download the full HD film](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/download/v0.5.3/Beyond-the-Self-1080p-ZH-EN.mp4)

访谈中，B 说自己坚持健身将近三年。坐在同一张桌子对面，数字 B 却把健身说成最近的新尝试。两次提问的措辞不同。换成同一个问题，数字 B 还会这样回答吗？

In the interview, B recalls working out for almost three years. Across the same table, his digital counterpart describes it as a new hobby. The questions were worded differently. What would happen if both heard exactly the same question?

https://github.com/user-attachments/assets/37fbd74a-f5b6-4e45-ac13-05c50a216c7c

| 时间 · Time | 项目中的做法 | How the film was made |
| --- | --- | --- |
| **00:23** | 将访谈整理为人物档案，在工作台中用 Qwen3 1.7B 生成三段回答。 | Interview notes became a persona in the app. Qwen3 1.7B generated three replies. |
| **00:42** | 将回答改编成脚本，在 HeyGen 中制作数字人。现场播放预录投影。 | The replies became a script for a HeyGen avatar. The installation used a prerecorded projection. |
| **02:16** | 并排对照真人 B 和数字 B 如何描述同一段健身经历。 | Compare how B and digital B describe the same experience. |
| **02:26** | 气球取代了提问者。影片提出下一轮实验的问题，这段画面没有展示模型实时回应气球。 | Balloons take the interviewer’s place. The scene proposes a follow-up experiment. The film does not show a live model response to the balloons. |

<a id="walkthrough"></a>

## 在工作台里试一次 · Try it in the app

**01:07**　Kokoro 中文讲解 · Mandarin narration　中英字幕 · Bilingual captions　[下载演示 · Download walkthrough](https://github.com/leviastudio925-collab/cognitive-agent-lab/releases/download/v0.5.3/Cognitive-Agent-Lab-Guide.mp4)

这段演示使用 v0.5.3 的实际截图和一次新的本地对话。**00:24** 新建人物，**00:32** 保存参与者陈述，**00:43** 提问，**00:57** 对照记录。模型每次生成的回答可能不同。

This walkthrough uses screenshots from v0.5.3 and a fresh local Qwen session. **00:24** Create the persona. **00:32** Save a participant statement. **00:43** Ask a question. **00:57** Check the answers against the note. Your results may vary.

https://github.com/user-attachments/assets/219b3673-a6a8-4654-8ac2-727f4693afb0

## 界面截图 · Screenshots

| 本地模型库 · Local models | 语音识别与朗读 · Speech models |
| --- | --- |
| [![选择本地模型 · Choose a local model](docs/images/models.png)](docs/images/models.png) | [![语音模型 · Choose transcription and playback models](docs/images/speech.png)](docs/images/speech.png) |
| **新建人物 · Create a persona** | **追问与对照 · Compare replies** |
| [![填写示例人物资料 · Add a sample profile](docs/images/profile.png)](docs/images/profile.png) | [![两轮本地对话 · Two turns with a local model](docs/images/conversation.png)](docs/images/conversation.png) |

## 使用与开发 · Guides and development

- [中文手册](docs/guide.zh-CN.md) · 语音和摄像头设置、在线模型、CUDA、数据存储和 Windows 打包
- [English guide](docs/guide.en.md) · Chinese UI labels, audio and camera setup, cloud providers, CUDA, storage and Windows builds
- [第三方许可 · Third-party notices](licenses/) · [Meetily Community](https://github.com/Zackriya-Solutions/meetily/tree/2166bc6fe3ba585580f3f94b79cda7e7b91deb76/frontend) · [Lucide](licenses/Lucide.txt)
