# InkTrace

**English** · [简体中文](#简体中文)

**Audio-Visual Handwriting Reconstruction** from a single phone recording. When the writer's hand hides the pen tip and the page, how much of the handwriting can we recover from the visible pen shaft and the sound of writing?

[**▶ Play the demo with sound**](https://mizhou22.github.io/TextRecoFromVidAud/) · [Camera clip](docs/assets/pen.mp4) · [Handwriting photo](docs/assets/handwriting.jpg) · [Four-way comparison](docs/sample/controls.png)

[![InkTrace replay showing the recorded pen, estimated strokes, sound levels and OCR results](docs/assets/preview.gif)](https://mizhou22.github.io/TextRecoFromVidAud/)

### Try the replay

Press **Play** to hear the recording. The upper-left panel shows the real pen and hand. The trace and the two frequency bands follow the video clock. The GIF above is silent and shortens pauses.

- **Compare the line break.** Select **全片概览** (overview). Press **1** to connect every observed position, then **4** to see the fused result. Watch the long diagonal between the two lines disappear.
- **Listen and compare.** Drag the timeline or use **← / →** to jump one second. **Space** toggles playback and **M** toggles sound. Select **纸面照片** (page photo) to compare the handwriting with the full reconstruction.
- **Run offline.** Download or clone the repository and open `docs/index.html` in a browser with H.264/AAC support. The player works without Python or a server.

### What the recording reveals

| Photograph of the finished page | Reconstructed ink |
| --- | --- |
| [![Handwritten English and Chinese on paper](docs/assets/handwriting.jpg)](docs/assets/handwriting.jpg) | [![Two lines of estimated ink with missing strokes and misplaced marks](docs/sample/ink.png)](docs/sample/ink.png) |

The two lines and several tall strokes are visible. Some crossbars and punctuation are missing, and several strokes are misplaced. The images are scaled independently. The photo is a visual reference only.

| Stage | Observation from this recording |
| --- | --- |
| Capture | 29.73 seconds, 892 video frames, 48 kHz audio. The player uses a cropped clip and a mono mix with 26.5 dB of playback gain. |
| Motion | The tracker fits the shaft edges and pen clip, then extrapolates a relative tip position. It tracks 858 frames and leaves the last 34 blank. |
| Timing | Sampling audio 65 ms after each video timestamp increased the correlation between lateral speed and high-frequency energy from 0.063 to 0.497. This offset affects analysis only. |
| Fusion | Sound and motion filters retain 40 candidate segments totaling 6.53 seconds. A segment can cover only part of a stroke. |
| Recognition | PP-OCRv6 reads `Llello Wald 1` and `世是` from the reconstructed ink. A separate English dictionary ranks `hello world` just ahead of `cell wall`. |

**Limits.** We chose parameters after inspecting this recording. The OCR step assumes two lines with two English words on the first. Changing the rendering width and horizontal scale changes the top dictionary match. Neither the photograph nor OCR predictions feed into the trajectory estimate. Without a calibrated writing plane or frame-by-frame contact labels, the clip cannot establish millimeter accuracy or pen-contact accuracy.

[Frame data](docs/sample/trajectory.csv) · [Candidate segments](docs/sample/strokes.csv) · [OCR variants](docs/sample/ocr.json) · [Vector ink](docs/sample/ink.svg)

### Reproduce the demo

Run these commands from the repository root in a Python 3.10 environment. The full test suite needs `ffmpeg` and `ffprobe` on your `PATH`.

```powershell
python -m pip install -r requirements.txt
python -m tools.build_demo
python -m avhw demo --out outputs/synthetic_r1
python -m unittest discover -s tests -v
```

`tools.build_demo` rebuilds the player's data from [the published measurements](docs/sample/). `avhw demo` runs a separate synthetic check. Use a fresh output path for each run.

<details>
<summary>Run offline OCR on the published trajectory</summary>

Use a separate environment to keep the headless OpenCV dependency isolated from the annotation GUI. These PowerShell commands install the model and dictionary with the dependencies. Inference runs locally on the CPU.

```powershell
python -m venv .venv-ocr
.\.venv-ocr\Scripts\python.exe -m pip install -r requirements-ocr.txt
.\.venv-ocr\Scripts\python.exe -m avhw.recognize docs/sample/controls.npz --out outputs/ocr_r1.json
```

</details>

The public clip shows a wider area than the tracker uses. The original full-frame recording and full-resolution source photo stay local. To process a new recording, choose a new crop and calibrate for the camera setup. Use only non-sensitive recordings of yourself or participants who have given informed consent.

### Project guide

[Python modules](avhw/) · [Camera configurations](configs/) · [Tests](tests/) · [Demo tools](tools/)

Detailed notes are in Chinese. Start with the [reconstruction report](docs/reconstruction_phone01.md), [OCR analysis](docs/ocr.md), [usage guide](docs/usage.md) or [capture protocol](docs/experiment_protocol.md).

[Physical model](docs/physical_model.md) · [Literature review](docs/literature_review.md) · [Pilot report](docs/phase0_report.md) · [Experiment log](docs/research_log.md) · [Roadmap](docs/roadmap.md)

---

## 简体中文

[English ↑](#inktrace) · **简体中文**

**InkTrace · 听见笔迹** 是一个音视频联合手写轨迹重建实验。当手挡住笔尖和纸面时，只看露出的笔杆、听书写的声音，能恢复多少笔迹？

[**▶ 打开有声演示**](https://mizhou22.github.io/TextRecoFromVidAud/) · [实拍片段](docs/assets/pen.mp4) · [纸面照片](docs/assets/handwriting.jpg) · [四组对照](docs/sample/controls.png)

### 体验回放

点击播放即可听到现场录音。左上角是实拍的笔杆和握笔动作，轨迹与两个频带的电平跟随视频时间轴更新。页首动图无声，并缩短了停顿。

- **观察换行。** 选择「全片概览」，按 **1** 连续显示所有可见位置，再按 **4** 切换到联合重建，观察两行之间的长斜线如何消失。
- **对照原迹。** 拖动时间轴或按 **← / →** 前后跳转一秒。**空格**播放或暂停，**M** 键切换静音。点击「纸面照片」可并排查看实拍字迹和整段重建结果。
- **离线播放。** 下载或克隆仓库后，用支持 H.264 和 AAC 的浏览器打开 `docs/index.html`，无需安装 Python 或启动服务器。

### 实拍结果

对照[纸面照片](docs/assets/handwriting.jpg)和[重建笔迹](docs/sample/ink.png)，可以看到两行的布局和几道长竖笔。部分横笔和标点缺失，一些笔画仍有错位。两张图各自缩放，照片仅供目视核对。

| 环节 | 本段录像中的观察 |
| --- | --- |
| 采集 | 29.73 秒，共 892 帧，音频采样率 48 kHz。播放器使用裁剪画面，录音混为单声道，试听增益为 26.5 dB。 |
| 运动估计 | 拟合笔杆边缘和笔夹位置，沿轴线外推笔尖的相对位置。858 帧有有效观测，最后 34 帧保留缺失值。 |
| 时间对齐 | 在视频时刻之后 65 ms 处取声音，横向速率与高频能量的相关系数从 0.063 升至 0.497。该偏移仅用于分析。 |
| 音视频融合 | 声音和运动筛选保留 40 个候选片段，共 6.53 秒。一个片段可能只覆盖一笔中的一部分。 |
| 文字识别 | PP-OCRv6 直接读出 `Llello Wald 1` 和 `世是`。单独使用英文词典纠错后，`hello world` 略微领先于 `cell wall`。 |

**实验边界。** 参数在查看这段材料后选定。OCR 假设有两行文字，第一行有两个英文单词。改变渲染笔宽和水平缩放比例，词典首选也会变化。照片和 OCR 预测都不参与轨迹估计。由于缺少纸面标定和逐帧接触标签，无法据此报告毫米级位置误差或接触判断准确率。

[逐帧轨迹](docs/sample/trajectory.csv) · [候选笔段](docs/sample/strokes.csv) · [三组识别结果](docs/sample/ocr.json) · [矢量笔迹](docs/sample/ink.svg)

### 复现演示

建议在 Python 3.10 环境下，从项目根目录运行。完整测试需要在 `PATH` 中提供 `ffmpeg` 和 `ffprobe`。

```powershell
python -m pip install -r requirements.txt
python -m tools.build_demo
python -m avhw demo --out outputs/synthetic_r1
python -m unittest discover -s tests -v
```

`tools.build_demo` 使用[已发布的实测数据](docs/sample/)重新生成播放器数据。`avhw demo` 单独运行合成自检。重复运行时请使用新的输出路径。

<details>
<summary>用公开轨迹运行离线文字识别</summary>

建议另建环境，避免无界面版 OpenCV 与人工标注的图形界面依赖冲突。以下 PowerShell 命令会随依赖安装模型和词典，推理在本机 CPU 上完成。

```powershell
python -m venv .venv-ocr
.\.venv-ocr\Scripts\python.exe -m pip install -r requirements-ocr.txt
.\.venv-ocr\Scripts\python.exe -m avhw.recognize docs/sample/controls.npz --out outputs/ocr_r1.json
```

</details>

公开片段的视野比算法使用的笔杆区域更大。完整原视频和原始照片保留在本地。接入新录像时，需要重选可见区域并根据机位重新标定。只处理本人或已获知情同意的参与者提供的非敏感实验材料。

### 项目导航

[Python 模块](avhw/) · [机位配置](configs/) · [测试](tests/) · [演示工具](tools/)

[重建报告](docs/reconstruction_phone01.md) · [识别分析](docs/ocr.md) · [运行手册](docs/usage.md) · [采集操作单](docs/experiment_protocol.md)

[物理模型](docs/physical_model.md) · [文献核查](docs/literature_review.md) · [准备阶段](docs/phase0_report.md) · [实验日志](docs/research_log.md) · [研究路线](docs/roadmap.md)
