# 这段手机视频能恢复多少笔迹？

2026-12-14 · `materials/VideoPlusAudio.mp4` · 约 29.73 s

[交互演示](https://MiZhou22.github.io/TextRecoFromVidAud/) · [文字识别](ocr.md) · [白底笔迹](sample/ink.png) · [透明 SVG](sample/ink.svg) · [逐帧轨迹](sample/trajectory.csv) · [候选笔段表](sample/strokes.csv)

![笔迹和声音来源](sample/reconstruction.png)

**可以恢复两行的布局和部分笔画，无法可靠逐字复原。** 深蓝表示附近有高频声峰，橙色表示只有次频带支持。两种颜色都可能包含空中移动。线宽只用于显示。下游 OCR 不参与轨迹生成。

- 录像共 892 帧。前 858 帧能估计笔杆，最后一次观测在 28.564 s。最后 34 帧没有通过几何检查，保留缺失值。96.2% 是观测覆盖率，不能解释成准确率。
- 最终保留 40 个连续候选笔段，合计 6.533 s。第一组从 1.200 s 到 13.099 s，第二组从 18.498 s 到 26.531 s，两组之间没有连线。每组内部也有空隙。7 个片段只有次频带支持。一次真实落笔可能对应几个片段，也可能完全没有入选。
- 与纸面照片目视比较，第一行中部的两道长竖笔和后面的连续转折较清楚，但开头横笔不完整，字间距被压缩，右上还有一小段可疑斜线。第二行能看出左右两组字，横笔和转折错位明显，末尾的标点缺失。最后一段候选结束早于笔杆丢失，两者应分开看。

此前检查材料时人工看过 `GroundTruth.jpg`。重建程序只读裁剪、音频、时间戳和配置，不读取照片、纸面笔迹、目标文本或标注。这个机位的参数是在检查过材料后探索选定的，本次结果不能当作独立盲测。没有可核验的逐帧笔尖、接触真值或纸面标定，无法报告毫米误差、笔画召回率和识别准确率。

## 声音改变了哪些连线？

![同一轨迹的四种显示](sample/controls.png)

| 连线规则 | 连续片段 | 保留时长 | 观察 |
| --- | ---: | ---: | --- |
| 有笔杆观测就连线 | 1 | 28.564 s | 跨行、跨字的移动遮住大部分轮廓 |
| 原时间戳下的声音与运动筛选 | 43 | 6.499 s | 跨行线消失，部分转折错位 |
| 声音偏移 +65 ms，未做运动筛选 | 45 | 8.100 s | 保留了第一行横跨多个字的长斜线 |
| 声音偏移 +65 ms，再做运动筛选 | 40 | 6.533 s | 长斜线减少，仍会漏掉短笔和轻笔 |

均使用相同的轨迹和坐标范围。连续连线是假定全程接触的参照。它没有独立的视觉接触分类器，因此对照仅展示连线规则的影响，不能量化声音相对最优视觉方法的增益。缩短总时长本身也不能证明接触判断更准确。

[逐偏移相关性数据](sample/lag_scan.csv) · [实拍片段与录音](assets/pen.mp4) · [纸面照片](assets/handwriting.jpg)

将相邻帧的外推横向速率绝对值截到第 95 百分位，与高频相对电平（限制在 0 至 12 dB）计算 Pearson 相关。在所有偏移共同覆盖的时段内，从 −180 到 +180 ms 每 5 ms 搜索一次。原时间戳下 r = 0.063，峰值 r = 0.497，前后两半分别搜索也都在 +65 ms 取得最大值，r 分别为 0.622 和 0.386。即视频时刻 t 对应取音频 t + 0.065 s。音轨首时间戳相对视频的 11 ms 差异已由解码时间轴保留。该峰值是本片的经验对齐量，没有独立校时事件，不能当成硬件延迟，也不能证明声音一定来自笔尖。

**时间敏感性。** 其他参数固定，分别使用 +32、+65、+98 ms。三次各保留 200、196、197 个帧间隔。其中 130 个间隔三次均保留，占中间设置的 66.3%。相对中间设置，另两组的入选时段按帧间隔计算交并比分别为 0.692 和 0.716。可查看[逐间隔结果](sample/timing_check.csv)。这些值描述对参数的敏感性，未用真值打分。

## 从笔杆到相对坐标

1. 原视频只在 `prepare` 时解码，保留显示图左上角 (856, 0) 起的 360 × 600 px 灰度窗口。先前的小模板容易失配，这次用更长的上部笔杆，笔尖和纸面上的字不参与轨迹拟合。搜索区、灰度阈值、宽度及拟合上限见[本片配置](../configs/recon_phone01.json)。
2. 对笔杆左右边缘和笔夹右侧分别拟合直线。把笔夹下端的内缩位置正交投到轴线上，得到锚点 (x, y)、斜率 k = dx/dy 和法向宽度 w，图像原点在裁剪左上角，x 向右、y 向下，单位 px。三条边中最大拟合残差的中位数为 0.112 px，仅反映轮廓的直线拟合程度。
3. 该机位近侧视。用锚点高度和宽度估计沿视线方向的相对位移 d，假设笔尖图像行号 r 随 d 线性变化。沿轴线外推横向位置 l，再用固定剪切近似得到纸面坐标 (u, v)。下式仅对应本片裁剪，median 取有效帧中位数。

```text
d = 2.6 × (median(y) − y) + 4 × (w − median(w))
r = 960 + 0.30 × d
l = x + k × (r − y)
v = l − median(l) − 0.10 × d
u = d − 0.14 × v
```

系数为手设近似值，未通过标定板或真实笔尖测量求得。轴线偏差会随外推距离放大，抬笔、握笔角度和滚转也会混入深度。原始时间戳上按连续可见段做标准差 18 ms 的高斯平滑。显示时只在同一入选片段内用分段三次 Hermite 插值，CSV 保留每帧的估计值。

## 声音和绘制规则

- 对 48 kHz 双声道取算术平均，使用 25 ms Hann 窗和 10 ms 步长。各频带内功率求和转 dB 后，减去本片该频带中位数。
- 高频 13.2 至 16 kHz 超出至少 4 dB 时记为深蓝。只有 9 至 11 kHz 超出至少 3 dB 时记为橙色。声峰两端各延展 40 ms。2 至 6.5 kHz 超出至少 6 dB 的瞬态前后 140 ms 都排除。编码、环境声和桌面声也可能触发这些规则。
- 以每对相邻帧的中点匹配偏移后的声音。沿 u 轴速度超过 450 相对单位/s 的段剔除，橙色阈值为 320。橙色需在同一有效观测范围内距深蓝不超过 400 ms。最终去掉短于 48 ms 的连续段，轻点和标点容易丢失。
- 分析使用原始帧时间戳和未增益的音频。本机导出的 1280 × 720、30 fps 诊断视频中，声谱和声音按照相同的 +65 ms 取样。
- 网页左上角是[实拍视频](assets/pen.mp4)，显示区域为原图的 `[690, 0, 504, 840]`，包含握笔动作。算法仍只读取前述 360 × 600 px 的笔杆区域。网页按视频时钟驱动轨迹，试听保留原始音画时序，混为单声道并提高 26.5 dB。切换连线规则时只调整分析取样，播放器音轨不变。
- [纸面照片](assets/handwriting.jpg)保留两行手写字迹，单独供目视比较。网页视频和照片均由[导出脚本](../tools/export_media.py)生成，原始文件未打包。公开媒体不参与复算。

## 复现与文件接口

公开仓库提供 `docs/sample` 的派生结果。下列前两条命令需要本地原片或已裁剪的私人数据。从项目根目录运行，已存在的输出请换新目录。现有处理目录是 `data/processed/phone01_shaft`，已有裁剪时可用它直接执行第二步。

```powershell
python -m avhw prepare materials/VideoPlusAudio.mp4 --config configs/recon_phone01.json --out data/processed/shaft_r1
python -m avhw.reconstruct data/processed/shaft_r1 --config configs/recon_phone01.json --out outputs/reconstruction_r1 --movie
python -m unittest discover -s tests -v
```

[运行记录](sample/summary.json)含源文件和代码哈希、完整参数、软件版本、随机种子与耗时。此次 CPU 重建和回放约 8.68 s，不含首次解码裁剪。本机完整结果目录为 `outputs/reconstruction_phone01`。本机 Python 3.8、3.10 各通过 23 项测试。另已检查整段 MP4 可解码，逐帧表的坐标、缺失范围、片段首尾和时长与二进制结果一致。

| 文件 | 时间与字段 |
| --- | --- |
| `trajectory.csv` | 每帧一行，零基编号。`shaft_*`、`extrapolated_*` 使用完整显示图 px，后者是外推点。`u_relative,v_relative` 为相对坐标，缺测为 nan |
| `audio_to_next,draw_to_next` | 均描述当前帧到下一帧。分别是偏移后声音判据和最终结果。−1 为不可用，0 为未选，1 为次频带，2 为高频带。0 不能视作已确认离纸 |
| `strokes.csv` | 候选段按时间编号，首末帧均包含。`candidate_to_next` 为 0 的间隔不绘制 |
| `audio.csv`、`lag_scan.csv` | 窗中心时间（s）、三个频带超出中位数的 dB 值，以及各偏移（ms）对应的相关系数 |
| `controls.npz` | `video_s[T]`、`relative_xy[T,2]` 和五组区间状态 `[T−1]`。`continuous` 的 2 只表示连续绘制，`raw_original_pts` 为未做运动筛选的原时间戳声音结果 |

<details>
<summary>复现前后各一帧的敏感性检查</summary>

在项目根目录用 Python 执行。将 `out` 改为要检查的重建结果目录。只写入该目录的 `timing_check.csv`，三列绘制标志均为 0 或 1。

```python
from pathlib import Path
import numpy as np
from avhw.common import read_json
from avhw.friction import gate, filter_motion

out = Path("docs/sample")
summary = read_json(out / "summary.json")
cfg = summary["config"]
audio = np.genfromtxt(out / "audio.csv", delimiter=",", names=True)
levels = {b: audio[b+"_excess_db"] for b in ("high", "mid", "broad")}
with np.load(out / "controls.npz") as data:
    t, xy, ref = data["video_s"], data["relative_xy"], data["filtered"] > 0
def retained(lag):
    raw = gate(t, xy, audio["audio_window_s"], levels, cfg["sound"], lag)
    return filter_motion(t, xy, raw, cfg["fusion"]) > 0

best = summary["lag_ms"]
step = int(round(1000*np.median(np.diff(t))))
masks = [retained(best+i*step) for i in (-1, 0, 1)]
for delta, m in zip((-step, 0, step), masks):
    print(best+delta, m.sum(), (m & ref).sum(), (m & ref).sum() / (m | ref).sum())
print("stable", np.sum(np.all(masks, axis=0)), "of", ref.sum())
np.savetxt(out / "timing_check.csv",
           np.column_stack([np.arange(len(ref)), t[:-1], t[1:], *masks]),
           fmt=["%d", "%.9f", "%.9f", "%d", "%d", "%d"], delimiter=",",
           comments="", header="frame,start_s,end_s,draw_minus_frame,draw_best,draw_plus_frame")
```

</details>
