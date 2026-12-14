# 运行手册与数据接口

[项目首页](../README.md) · [实拍重建](reconstruction_phone01.md) · [识别实验](ocr.md)

## 运行环境

从项目根目录打开 PowerShell。依赖是 NumPy、SciPy、Matplotlib、OpenCV 和 PATH 上的 FFmpeg、FFprobe。没有依赖云服务、PyTorch、CUDA 或 pytest。本页对应采集、重建和评分环境。可选文字识别请另建环境。本机使用现有 Windows Python 3.8.0 和 FFmpeg 7.1.1，另测了 Python 3.10.14。新环境建议用 Python 3.10 和含 FFV1、libx264、AAC 的 FFmpeg 7.1.1，`requirements.txt` 固定的是本机主环境的四个直接依赖。

```powershell
python -VV
ffmpeg -version
ffprobe -version
python -m unittest discover -s tests -v
```

新机器可在虚拟环境里执行 `python -m pip install -r requirements.txt`，FFmpeg 另行安装。绘图优先使用微软雅黑或 Noto Sans CJK，找不到中文字体时退回英文。交互标注需 GUI 版 OpenCV。输入输出都使用本地路径。输入短片建议控制在约一分钟，音频和频谱保存在内存中。

## 使用本地材料复现

### 从样片重建手写轨迹

仓库中的 [pen.mp4](assets/pen.mp4) 是演示用的竖向裁剪，画面坐标与音频增益都已改变。以下命令需要本机完整原片，请从项目根目录运行。已有固定裁剪 `data/processed/phone01_shaft` 时，可以直接把第二条命令的输入改成该目录并跳过第一条。配置仅适用于这段视频。使用其他机位前请重新检查遮挡和标定。

```powershell
python -m avhw prepare materials/VideoPlusAudio.mp4 --config configs/recon_phone01.json --out data/processed/shaft_r1
python -m avhw.reconstruct data/processed/shaft_r1 --config configs/recon_phone01.json --out outputs/reconstruction_r1 --movie
```

### 准备阶段的观测、合成与评分

本地原实验的输出路径为 `outputs/phone01`、`outputs/phone01_first`、`outputs/synthetic` 和 `outputs/synthetic_score`。下面用新目录演示，避免影响既有结果。除交互标注外，命令拒绝覆盖已存在的输出目录。重复运行时更换实验编号。

```powershell
python -m avhw demo --out outputs/demo_r1
python -m avhw score outputs/demo_r1/truth.csv outputs/demo_r1/prediction.csv --out outputs/score_r1
python -m avhw prepare materials/VideoPlusAudio.mp4 --config configs/pilot.json --out data/processed/r1
python -m avhw analyze data/processed/r1 --config configs/pilot.json --out outputs/r1 --movie
python -m avhw analyze data/processed/r1 --config configs/pilot_first.json --out outputs/r1_first
```

`demo` 使用人为指定的运动、静止接触与正弦音，验证信号和指标。`prepare` 是唯一需要原视频的算法输入导出步骤。`analyze` 只读固定保留区、声音、时钟和配置。移除 `--movie` 可跳过回放编码。两套 `pilot` 配置只适用于现有机位。真实样片没有可核实的逐帧笔尖和接触真值，相关指标为 `null`。

## 接入新录制

第一步在标注侧建立参考图和空标签表。`--frame` 是从零开始的参考帧序号。先复制通用配置，再依据本机位填写。

```powershell
python -m avhw init data/raw/S01/T01/video.mp4 --frame 0 --out data/annotations/T01
Copy-Item -LiteralPath configs/capture.json -Destination configs/T01.json
```

对照 `data/annotations/T01/reference.png` 的像素坐标轴，填好 `configs/T01.json` 中的白名单矩形。检查整段可能露出的角落和反射。`visible_xywh=null` 默认阻止导出，`template_xywh=null` 则正常解码、计算声音特征并跳过匹配。需要模板时选择可见笔杆上形状明显的固定标志，记录其参考帧和矩形。新素材不应沿用旧片的图像坐标。

| 配置项 | 约定 |
| --- | --- |
| `visible_xywh` | 唯一允许算法读取的矩形，显示图左上为原点，整数 [左, 上, 宽, 高]，单位 px。全片不动 |
| `template_frame`、`template_xywh` | 在指定帧从固定保留区取模板。矩形也用**完整显示图**坐标，必须完全落在保留区内。输出其几何中心 |
| `min_ncc` | OpenCV 归一化相关系数阈值，取 (0, 1]，默认 0.88。被拒帧仍存原始分数 |
| `sync_pairs_s` | 独立校时事件的 [音频 PTS, 视频 PTS] 数对列表，单位 s，严格递增。空列表保留原时钟 |
| `quiet_interval_s` | 已知无书写和外部声响的 [起, 止]，使用对齐后的秒数。未标定时用 null |
| `window_ms`、`hop_ms` | 25 ms Hann 窗和 10 ms 步长，按采样率取整，窗不跨音轨边界 |
| `band_hz`、`mel_bins` | 默认 [1000, 8000) Hz、64 个 Mel 带。频带上限不可高于奈奎斯特频率 |
| `preview_fps`、`seed` | 回放用均匀帧率 30，计算仍用原 PTS。随机种子 42 |

标注员在静音原视频上独立填写 `labels.csv`，无需查看任何分析结果。也能直接按 CSV 约定填写。校时人员可单独查看 `sync_envelope.csv`。操作和复标要求见[实验方案](experiment_protocol.md)。

```powershell
python -m avhw annotate data/raw/S01/T01/video.mp4 --labels data/annotations/T01 --start 0
python -m avhw prepare data/raw/S01/T01/video.mp4 --config configs/T01.json --out data/processed/T01
python -m avhw analyze data/processed/T01 --config configs/T01.json --out outputs/T01 --movie
```

标注窗口单击尖端记坐标，`c` 清除坐标，`1` 为接触、`0` 为离纸、`?` 为不确定。`a` / `d` 前后移一帧，`s` 保存，`q` 或 Esc 保存退出。建议频繁保存。为了遵循原始帧顺序，回退时会从头解码，长片可能较慢。标注目录必须与录像哈希一致。

后续有**独立笔尖预测**时再评分。`frames.csv` 只含笔杆代理点，不能作为尖端预测。下列命令中的 `tip_prediction.csv` 是未来算法需要生成的文件，也可用上面的 `demo` 和 `score` 检查完整接口。

```powershell
python -m avhw score data/annotations/T01/labels.csv outputs/T01/tip_prediction.csv --out outputs/T01_px
python -m avhw score data/annotations/T01/labels.csv outputs/T01/tip_prediction.csv --plane data/annotations/T01/plane.json --tolerance-ms 50 --out outputs/T01_mm
```

## 文件和接口

| 文件 | 形状和语义 |
| --- | --- |
| `data/annotations/<id>/` | 仅供标注与核验。含完整参考帧、`recording.json`、约 1 ms RMS 校时表、空标注表及平面参数模板 |
| `data/processed/<id>/visible.mkv` | 仅固定保留区，FFV1 无损灰度帧，无音轨。解码数组 [H,W] uint8，帧索引对应原始视频顺序 |
| `streams.npz` | `video_s[T]` float64 显示时间，`audio[N]` float32 单声道，原声道算术平均、未归一化。原点和采样率见同目录 `manifest.json` |
| `outputs/<id>/features.npz` | `time_s[M]` 已对齐窗中心，`freq_hz[F]` 频率，`stft_db[M,F]` 单侧每频点功率，`mel_db[M,B]` 三角滤波器汇总功率。实数 FFT 长度为不小于窗长的最小 2 次幂 |
| 同一特征包的标量 | 每项 [M]。`rms_dbfs` 为原窗均方转 dBFS，`band_dbfs` 为 Hann 加权功率频带和，`centroid_hz` 为功率质心，`positive_flux` 为归一化功率谱正差的二范数，`acf_1ms` 为去均值后约 1 ms 滞后自相关除以零延迟能量。功率下限 −120 dBFS |
| `frames.csv` | 每个视频帧的序号、显示时间、可见模板中心 x/y、NCC、线性插值后的两种 dBFS 电平。缺失为 nan，不向音频两端外推 |
| `summary.json` | 源哈希、参数、代码哈希、软件版本、种子、墙钟时间、观测覆盖和分位数。`timeline.png` 为时频与相对位移，`barrel.png` 为模板抽查和散点。`review.mp4` 仅用于回看 |
| `labels.csv`、`prediction.csv` | 相同表头 `frame,video_s,tip_x_px,tip_y_px,contact`，逐帧保留。接触取 0、1、nan，像素坐标须成对有效或同时缺失。帧号和 PTS 必须一一对应 |
| `plane.json` | `corners_px` 是左上、右上、右下、左下的 4 × 2 显示像点，`size_mm` 是实际宽高。只将真值接触帧的尖端坐标变换为 mm |

### 评分与边界

`avhw/metrics.py` 的位置 RMSE 按二维向量计算。归一化分母为有标签真值包围盒的对角线，速度用相邻有效帧的真实时间间隔，方向误差排除零向量。接触按双方有效的帧评分，并列出真值数、计分数和覆盖率。事件按连续有效段和同类时间顺序一对一配对，默认容差 50 ms，另报错过和额外事件。任一状态未知时全段笔画数偏差与桥接数留空，可对完整标注段单独调用 `contact_metrics`。笔画数偏差为预测减真值。桥接只计预测连续覆盖整个真值内部间隙及两侧端点的情形。`ink_metrics` 接受同尺寸二值图，返回 IoU、F1 和双向平均 Chamfer 距离。分母为零或距离无定义时返回 null。

`avhw/media.py` 处理第一路视频和第一路音频，校验原 PTS、音频样本连续性和末尾填充。缺轨、音频时钟跳变、矩形越界或帧数不一致时停止。固定裁剪不能自动证明无泄漏，仍需人工检查。改变矩形或时间锚点需要重新 `prepare`。原件、私有数据与工作输出默认在 `.gitignore` 中排除，避免误提交。

**数据隔离**　`outputs/inspection` 含早期未遮挡的抽帧和照片缩略图，按原件管理。请勿整体共享 `outputs` 或把其中的检查画面放入算法输入。正式分析只读取 `data/processed/<id>` 及对应配置。
