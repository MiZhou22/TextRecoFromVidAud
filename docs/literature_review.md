# 音视频联合手写轨迹重建 · 初步文献核查

检索日期为 2026-12-14。检索按系统名、论文题名和 DOI 交叉核对，优先采用论文全文、出版社记录和作者主页。以下数字均为原作者在各自条件下的报告值，未在本机复现。不同传感器、词表、个性化程度和指标之间不做数值排名。

## 哪些证据最接近本项目

能直接支撑第一批实验设计的是三种不同的证据。HW-Spy 表明笔尾投影可以包含字符相关信息。Pentelligence 在笔内传感器上测试了运动与声音的互补。The Unwritten Benchmark 把无墨迹条件下的声音与手部视频放进同一任务。这三种结果都没有给出当前手机机位下每一帧笔尖的位置与接触真值。因此本项目先固定运动输入，测量声音能否减少错误连线，再研究坐标能否改善。

## 六项指定工作

### 1. SoundWrite

Zhang 等，*Soundwrite: Text input on surfaces through mobile acoustic sensing*，ACM SmartObjects 2015，13–17。见[大学出版记录及摘要](https://researchconnect.buffalo.edu/en/publications/soundwrite-text-input-on-surfaces-through-mobile-acoustic-sensing/)和[正式 DOI](https://doi.org/10.1145/2797044.2797045)。

- Android 手机内置麦克风采集在木桌等表面书写的声音，利用时域和频域特征识别文本。作者报告平均识别率超过 90%。
- 公开摘要不足以核实人数、完整字符表和划分。未核实原始数据或实现下载地址。
- 可借鉴低成本被动收声与时频特征。桌面输入的平均识别率不能用来预估纸笔接触 F1，也不能回答静止接触是否可测。

### 2. Pentelligence

Schrapel、Stadler、Rohs，*Pentelligence: Combining Pen Tip Motion and Writing Sounds for Handwritten Digit Recognition*，ACM CHI 2018，Paper 131。[作者全文](https://www2.hci.uni-hannover.de/papers/Schrapel2018CHIPentelligence.pdf) · [项目页](https://www2.hci.uni-hannover.de/research/pentelligence/) · [DOI](https://doi.org/10.1145/3173574.3173705)。

- 笔内麦克风和惯性测量单元同步采集，声音 Hilbert 包络与均值滤波后的运动信号送入网络，多数投票输出数字。
- 26 人、9,408 个数字，10 位测试者上联合准确率 78.4%。针对单人另用 2,120 个样本重训时总体准确率 98.3%。两者的泛化条件不同。项目页公开，未核实这两套原始样本的公开下载。
- 支持设计同一任务中的音频、运动和联合消融。传感器在笔内，与远处的手机麦克风、图像平面运动有不同的传递函数和噪声。

### 3. WordRecorder

Du 等，*WordRecorder: Accurate Acoustic-based Handwriting Recognition Using Deep Learning*，IEEE INFOCOM 2018，1448–1456。[正式 DOI](https://doi.org/10.1109/INFOCOM.2018.8486285) · [作者实验室摘要](https://ubiot.ustc.edu.cn/2023/0313/c32701a594840/page.htm) · [会议题录](https://dblp.org/db/conf/infocom/infocom2018.html)。实验室页面标题末尾多了 “Devices”，这里采用会议题录。

- 用商用智能手表采集笔纸声，双窗口分割词和字母，规范化频谱后分类，再加入词建议。
- 摘要报告参与训练的用户准确率 81%，未经训练的用户 75%。样本总数及可公开下载的原始库在此次可核查页面中未确认。
- 分段和词建议都会影响最终指标。本项目单独评估接触事件、几何形状和语言先验，避免把词典纠错误算为轨迹信息。

### 4. AudioWrite

Wang 等，*AudioWrite: A Handwriting Recognition System Using Acoustic Signals*，IEEE ICPADS 2022。[IEEE 论文记录](https://ieeexplore.ieee.org/document/10077961/) · [DOI](https://doi.org/10.1109/ICPADS56603.2022.00019)。IEEE 将论文集标为 2022，会议实际日期为 2023 年 1 月 10–12 日，2023 年 3 月入库。

- Android 内置麦克风录制**手指滑动**声。实时分段后使用 STFT，GAN 扩增训练样本，ShuffleNetV2 分类。
- 10 个数字与 26 个大写字母的总体准确率 92.2%。公开摘要未给出足够信息核实原始训练量和可下载数据。
- STFT 适合做第一轮可视化。手指与笔尖的接触面积、材料及摩擦机制不同，合成信号的分类效果也不能替代真实受控录音。

### 5. DMHC

Wu 等，*DMHC: Device-free multi-modal handwritten character recognition system with acoustic signal*，Knowledge-Based Systems，2023，110314。[出版社摘要及方法、实验节选](https://www.sciencedirect.com/science/article/pii/S0950705123000643) · [DOI](https://doi.org/10.1016/j.knosys.2023.110314)。

- 手机扬声器发射超声，麦克风采集回波和可听摩擦声。系统对两种声学通道做自注意力融合。这里有主动探测，输入不含普通相机视频。
- 论文节选报告 30 名参与者、每种情形 31,200 对样本，按 80% / 20% 划分。字母与词准确率分别为 97.4% 和 95.3%。不能从该描述推出严格的跨书写者划分。未核实原始库的公开下载。
- 可借鉴换材料和噪声实验。现有 MP4 没有配套的主动发射参考信号，无法把回波结果直接迁移过来。

### 6. HW-Spy

Huang 与 Shin，*HW-Spy: Handwriting Inference by Tracing Pen-Tail Movements*，ACM CCS 2025。[作者全文](https://rtcl.eecs.umich.edu/rtclweb/assets/publications/2025/ccs25-huang.pdf) · [DOI](https://doi.org/10.1145/3719027.3765109)。

- 只使用可见笔尾视频。图像分割得到二维序列，1D U-Net 估计笔画时段，分字符后由 LSTM 重建轨迹，再由 Transformer 分类。
- 论文第 5 节的纸面在线场景有 20 名参与者、两次相隔 2–4 周的采集。个性化使用本人不同场次，非个性化排除目标书写者。单独书写的大写字母准确率分别为 84.2% 和 79.5%（第 6 节、表 7）。这些数字有明确类别条件。作者还报告了不同类别和连续书写结果。未核实可直接下载的原始视频、标注和官方实现。
- 第 5.2 节从扫描件分笔画、骨架化并缩放到 20 × 20 的框中，第 5.3 节报轨迹 MSE 和多级识别率。归一化骨架不提供原始毫米尺度、每帧时间或抬笔高度。我们的主要差别在于保留绝对时标，独立标注状态，并用相同视觉输入测试声音的增量价值。
- 限于本人或知情同意者的非敏感实验。研究关心受控条件下的感知边界，不开展未经同意的书写推断。

以上六项均有可核实的书目来源。“未核实公开下载”仅描述本次检索的证据范围，不代表作者没有共享数据。没有把论文目录、二手代码或同名仓库当作官方实现。

## 直接相关的补充工作

| 方向 | 已核实的工作与主要结果 | 对实验的影响 |
| --- | --- | --- |
| 无墨迹音视频 | Yadav、Yilmaz、Yang，2026，[The Unwritten Benchmark](https://arxiv.org/abs/2608.14558)。按预印本引用。作者摘要在有序字母准确率上报告人类超过 80%，所测领先模型未超过 10%，部分联合输入发生退化。[数据卡](https://huggingface.co/datasets/RiRi-y/unwritten-benchmark)列出三人三种书写风格、干笔白纸、单字母拼接词与少量完整实录词。数据页面有访问条件，本次未下载。 | 干笔消除了墨迹，仍需另外控制可见笔尖。拼接边界、书写者和风格混杂会影响结论。测试使用完整原录，随机串与几何笔画先于自然词。 |
| 全观测笔尖定位 | Seok 等，2008，[Tracing Handwriting on Paper Document under Video Camera](https://ailab.kaist.ac.kr/papers/pdfs/SLKK2008.pdf)。上方相机、640 × 480、50 Hz，Kalman 预测加笔尖检测，利用新增墨迹校正。表 1 的局部与全局分类准确率为 85.16% 和 98.68%。 | 借鉴其全观测核验思路。依赖笔尖和墨迹的校正仅可用于标注侧，静止接触没有新墨迹时仍可能无法判断。 |
| 摩擦声和运动 | Thoret 等，2014，[From sound to shape](https://pubmed.ncbi.nlm.nih.gov/24446717/)。研究人对录制及速度调制合成摩擦声的形状匹配，明显不同的形状易区分，相近形状存在混淆。 | 将运动速度作为待验证的解释变量。受试者匹配候选形状与从单声道恢复二维轨迹有不同的难度。 |
| 在线手写 | Liwicki、Bunke，ICDAR 2005，[IAM-OnDB](https://ieeexplore.ieee.org/abstract/document/1575685) 记录白板英文手写，超过 200 位书写者，约 8.6 万词实例。[数据入口](https://fki.tic.heia-fr.ch/databases/iam-on-line-handwriting-database)。Graves 等，[NeurIPS 2007](https://proceedings.neurips.cc/paper_files/paper/2007/hash/4b0250793549726d5c1ea3906726ebfe-Abstract.html)用循环网络结合概率语言模型转录在线数据。 | 可用于后期轨迹到文字的独立验证，不能补上手机同步声轨。语言模型开关分组报告 CER、WER 和完全匹配率。 |
| 音视频校时 | Chung、Zisserman，[Out of time](https://www.robots.ox.ac.uk/~vgg/publications/2016/Chung16a/)，ACCV 2016 研讨会。双流表示估计语音和口型误差。 | 借鉴时间偏移扫描和错配对照。先用手机 PTS 与外部同步事件，书写运动没有语音口型的对应关系。 |
| 缺失模态 | [Deep Multimodal Learning with Missing Modality: A Survey](https://openreview.net/pdf?id=tc7RFcx4hT)，TMLR 2026。 | 明确区分传感器缺失、局部无匹配和真实静音。后期评估整路删除、间歇遮挡与错配，不用零填充隐式代表抬笔。 |
| 物理约束和不确定性 | Karniadakis 等，[Physics-informed machine learning](https://www.nature.com/articles/s42254-021-00314-5)，2021。Särkkä 与 Svensson，[Bayesian Filtering and Smoothing](https://www.cambridge.org/core/books/bayesian-filtering-and-smoothing/F88740E8D25010CF3119A5CA379FA37A)，第 2 版。Yang、Huang 的[多传感器可观测性分析](https://arxiv.org/abs/1805.05876)讨论几何特征约束下的零空间。 | 借鉴似然、动力学先验和观测矩阵秩的分析方法。下文的笔杆反例由本项目独立构造，不直接套用导航系统的秩结论。 |

## 本轮判断

先把同一连续路径配上真值门控、纯视觉门控、真实音频门控和错位门控。若真值门控都不能改善笔迹，瓶颈很可能在观测轨迹或光栅化。若真值有提升而真实音频没有，优先检查信噪比、静止接触和同步。只有真实音频在独立录制上优于控制组，才值得投入更复杂的融合模型。
