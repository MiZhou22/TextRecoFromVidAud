# 能从重建轨迹中读出哪些文字？

[交互对照](index.html) · [三组识别结果 JSON](sample/ocr.json) · [输入轨迹](sample/controls.npz) · [识别实现](../avhw/recognize.py)

**首组原始输出**如下，保留大小写和末尾的数字。

```text
Llello Wald 1
世是
```

英文词典首选是 `hello world`，次选是 `cell wall`。中文变化很大，未做补全。模型没有稳定读出整句，在第一行也未能可靠识别标点。

## 三个环节分别做了什么？

1. **从时间轴分块。** 假设按顺序写两行，第一行有两个英文单词。最长停顿将两行分开，第一行内最长停顿再分词。三个区间的零基帧端点分别是 36–119、219–393、555–796。这个假设适用于本片，不能直接推广到任意段落。
2. **识别笔形。** 仅对联合筛选后的段内路径插值，按每相对单位 6 px 栅格化。缩放后的灰度图高 48 px，居左补齐到至少 320 px 宽，输入是归一化的 float32 `[1,3,48,W]`。用 RapidOCR 包中的 PP-OCRv6 small 识别模型、ONNX Runtime CPU 和贪心 CTC 解码。缺失帧和未选区间不会补线。
3. **英文纠错。** 在前两块中分别只保留英文字母，转成小写。遍历 SymSpellPy 随包提供的通用双词表，按两个单词归一化 Levenshtein 编辑距离的均值升序排列，同分时优先高频词。词典没有针对这段录像增补。全程不向轨迹反馈任何预测。

| 笔宽（相对单位） | 水平比例 | 第一行 OCR | 第二行 OCR | 英文首选 |
| ---: | ---: | --- | --- | --- |
| 4.5 | 0.75 | `Llello Wald 1` | 世是 | hello world |
| 3.5 | 0.60 | `Ltelly Wald1` | 你世具 | cell wall |
| 2.5 | 1.00 | `Ltellz WnCd（` | 证 | tell which |

首组前两名距离为 0.3667 与 0.3750，差 0.0083。距离不能当作正确概率。本片曾尝试系统 OCR 和另一套识别权重，第二行也不稳定。表中展示参数是看过材料后选出的探索性设置。模型、词表与轨迹的 SHA-256 记录在 [ocr.json](sample/ocr.json)。

<details>
<summary>人工转写的参考文字</summary>

```text
Hello World!
你好，世界！
```

参考文字来自[实拍的纸面照片](assets/handwriting.jpg)，仅供人工对照。公开版本截取了两行字迹，识别程序不读取照片、网页或人工转写。

</details>

## 在没有原片的机器上复算

从仓库根目录运行。建议 Python 3.10 独立环境，安装时需联网获取 Python 包。模型和双词表随依赖提供，推理在本机离线运行。

```powershell
python -m venv .venv-ocr
.\.venv-ocr\Scripts\python.exe -m pip install -r requirements-ocr.txt
.\.venv-ocr\Scripts\python.exe -m avhw.recognize docs/sample/controls.npz --out outputs/ocr_r1.json
```

输出路径已存在时需另取文件名。输入是 `video_s[T]`、`relative_xy[T,2]`、`filtered[T−1]`。`filtered > 0` 表示选中当前到下一帧之间的连线。输出 JSON 给出分段端点、模型信息、所有原始文字和英文前三候选。仅复算 OCR 不需要 FFmpeg、摄像头或 GPU。

## 验证演示

`python -m tools.build_demo` 验证 OCR 对应的输入哈希，按原时间戳生成静态 `assets/sample.js`。可选的浏览器测试要求 Node.js、Playwright 和 Chromium。用 `CHROME_PATH` 指定浏览器可执行文件，运行 `node tools/check_demo.cjs`。加 `--capture` 可将缩短停顿后的 161 帧输出到本地 `outputs/inktrace_frames`。预览使用每秒 15 帧，交互播放器仍按原始时间戳回放。
