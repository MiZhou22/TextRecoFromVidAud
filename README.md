# InkTrace · 听见笔迹

**Audio-Visual Handwriting Reconstruction**

用普通手机观察笔杆、听取书写声，重建被遮挡的手写轨迹。

[**▶ 打开交互演示**](https://mizhou22.github.io/TextRecoFromVidAud/)　·　[四组对照](docs/sample/controls.png)　·　[识别结果](docs/ocr.md)　·　[运行手册](docs/usage.md)

[![InkTrace 演示，依次对比连续连线、原始时钟、声音筛选和联合重建，再按时间画出两行笔迹](docs/assets/preview.gif)](https://mizhou22.github.io/TextRecoFromVidAud/)

> **试一下**　选「第一行」开始回放，用数字键 1–4 切换连线规则。拖到两行之间，观察连续轨迹中的长线如何消失。空格暂停，方向键前后跳 1 秒。动图缩短了停顿，播放器保留原始时间轴。

## 这段录像里能恢复什么？

单个侧视机位，笔尖与纸面字迹被遮挡。程序拟合可见笔杆和笔夹，估计相对运动，按两个频带的电平筛选帧间连线。可以恢复两行布局和部分笔形，仍有错位、漏笔和误连。

| 观察项 | 此次实验 |
| --- | --- |
| 录像 | 29.73 秒，共 892 帧，音频 48 kHz |
| 笔杆观测 | 858 帧有效，末尾 34 帧缺测 |
| 声音取样 | 在视频时刻之后 65 ms 处取值，样片内的速度与高频电平相关系数从 0.063 变为 0.497 |
| 联合重建 | 保留 40 个候选片段，合计 6.53 秒。真实笔画数未知 |
| 原始 OCR | 第一行 `Llello Wald 1`，第二行 `世是` |
| 英文双词纠错 | 首选 `hello world`，次选 `cell wall`。更改笔宽后排名会改变 |

**实验边界**　单片探索，参数在查看材料后选择。纸面照片只供人工核对，轨迹计算不读取参考文字，词典候选不会反向补笔。没有独立的逐帧接触标签或纸面标定。观测覆盖率与字符识别准确率是不同指标。

## 本地运行

下载或克隆项目后，直接打开 [`docs/index.html`](docs/index.html) 即可离线播放。网页从本地加载派生数据，左侧笔杆按实测姿态绘制。公开包不含原视频、语音波形、参考照片或模型权重。

如需用 Python 复现实验，推荐 Python 3.10。下面的操作从项目根目录运行。完整测试还需要 PATH 中的 FFmpeg 和 FFprobe。

```powershell
python -m pip install -r requirements.txt
python -m tools.build_demo
python -m avhw demo --out outputs/synthetic_r1
python -m unittest discover -s tests -v
```

- `tools.build_demo` 从 [`docs/sample`](docs/sample/) 的轨迹、频带电平与识别结果重新生成网页数据。
- `avhw demo` 用人工轨迹和合成音调检查门控逻辑。真实样片的指标见[实验报告](docs/reconstruction_phone01.md)。
- [离线文字识别](docs/ocr.md)可直接读取仓库内的 `controls.npz`。另建 OCR 环境可避免与手工标注的 GUI 依赖冲突。
- [完整运行手册](docs/usage.md)说明如何接入自己的视频、选择固定可见区和重新估计参数。只处理本人或已获知情同意的非敏感实验材料。

## 项目导航

| 路径 | 内容 |
| --- | --- |
| [avhw/](avhw/) | 解码、时钟、信号、笔杆几何、融合、绘制、评分和可选 OCR |
| [configs/](configs/) | 机位配置、采集参数和记录模板 |
| [docs/](docs/) | 交互演示、样例数据与中文研究文档 |
| [tests/](tests/) · [tools/](tools/) | 测试、网页数据生成和浏览器检查 |
| `materials/` · `data/` · `outputs/` | 本地原件、处理中间数据和实验输出，Git 默认忽略 |

[采集操作单](docs/experiment_protocol.md) · [物理模型](docs/physical_model.md) · [文献核查](docs/literature_review.md) · [准备阶段](docs/phase0_report.md) · [实验日志](docs/research_log.md) · [路线](docs/roadmap.md)
