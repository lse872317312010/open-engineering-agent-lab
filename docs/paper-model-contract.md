# 论文输入与控制算法模型生成 / Paper-to-algorithm model

**范围：首个可执行切片，非任意论文自动理解或科学验收。** 复用现有 OEAL CLI、
原生 Python 运行时、数学参考与独立实验。PDF 提取与公式语义理解分开：
系统自动提取页文本和证据锚点，Agent 根据论文作显式结构化转录，确定性编译器
生成离散控制器模型。任何缺失、歧义、单位冲突及未支持的运算均停止而非猜测。
原生 Simulink 结构适配暂缓；既有 MATLAB/FMI 资产和后端选择契约保留。

## 1. 数据链

- **来源** `oeal.paper-source/1`：用户授权的本地 UTF-8 文本/Markdown，或通过
  已安装 Poppler `pdftotext` 提取具有文本层的 PDF。包含源文件 SHA-256、
  引用、来源类型、提取器、逐页文本与哈希。无 OCR/全文检索/网络下载。
  `paper` 指原文，`transcription` 指转录/推导；调用方声明，不验证作者身份。
- **提议** `oeal.algorithm-spec/1`：固定时钟、假设、命名输入、参数、状态、
  方程、输出、同步状态更新。方程绑定来源页、Unicode 字符起止偏移（0 起、
  左闭右开）及该文本的 UTF-8 SHA-256。原件在生成和运行时都重新核对。
- **生成** `oeal.generated-algorithm/1`：编译明确方程、按依赖关系排序并核对
  单位，输出源/模型绑定和结构描述。只接受受限标量实数算术，无任意代码
  执行、自动导入、隐式微分求解器或硬件操作。复杂 dq 运算可显式展开为实数。
  方程依赖及状态角色是后续三层视图的输入，不意味着原生图形渲染已交付。
- **执行** `oeal.algorithm-run/1`：给定输入序列，每行是一次控制器离散更新。
  所有右侧状态引用均为该拍的旧状态，更新同时提交；输出、方程和前后状态
  可从原始 CSV 追溯。没有物理被控对象、PWM 施加时刻或额外终点事件。
  不变的编译模型和输入在运行前重新验证；成果目录排他创建，不覆盖原件。
- **科学验收** 独立参考、同输入/同采样、失败案例及固定阈值单独保存。
  CLI 生成或退出 0 仅表示编译/执行成功，回执明确 `not_evaluated`。

哈希证明本次读取/生成/执行之间的内容绑定，不证明来源版权、作者身份、
公式转录忠实性、模型稳定性或实机性能。私有原件、提取全文、实验输出默认
留在调用者指定的本地目录，不提交仓库。

## 2. 最小操作

在 checkout 根目录使用已有 Python 环境，或安装 `python -m pip install -e .`。
以下样例是根据公开公式及仓内冻结复现编写的**转录**，不是原 PDF。
工作目录只生成新的本地文件；重跑需使用新输出路径。

```bash
oeal paper-ingest examples/paper/hu_dual.md --source-kind transcription \
  --citation 'Hu et al., DOI 10.1109/TTE.2025.3619989; OEAL transcription' \
  --output outputs/paper/hu-source.json
oeal generate-algorithm examples/paper/hu_dual.json \
  --source outputs/paper/hu-source.json --paper examples/paper/hu_dual.md \
  --output outputs/paper/hu-model.json
oeal run-algorithm outputs/paper/hu-model.json \
  --source outputs/paper/hu-source.json --paper examples/paper/hu_dual.md \
  --sequence examples/paper/hu_dual-inputs.json --output outputs/paper/hu-run
```

对其他论文，先由 Agent/研究者填写结构化方程；不可将 PDF 字符串直接执行。
参照 `examples/paper/` 中的声明、方程及证据锚点。现阶段只有受支持的离散
标量方程模型能够生成。下一阶段才完善论文图表/OCR 辅助、频域/连续模型、
更广泛的多速率/限幅状态、现有 FOC 植物联合仿真和三层可视化。

## 3. 模型准入先于闭环仿真（2026-12-28）

论文入口不是独立的科研产品或第二套求解器。沿用宪法的逻辑资产职责：
AlgorithmLib 的源绑定控制器、ModelLib 的现有植物与模型语义、BenchmarkLib 的既有统一
实验、EvidenceLib 的输入/原始流/指标/反例、[三层视图](model-view-contract.md) 是同一链路。
论文搜索和模型提议只是入口，**不能直接把“编译成功”当成模型确认**。

### 3.1 分层准入规则

1. **源语义审核**：核对论文版本/章节/公式、变量、增益及实际/标称参数、采样时钟、坐标系、
   初始与旧/新状态、输入输出和假设。缺失与冲突明确记录，不能靠 Anchor 证明数学意义。
2. **模型实现确认**：独立参考覆盖全部方程、输出和状态更新；能进行形式化的代数/不变量优先
   用已有 Lean 资产与公理审计。未运行 Lean 必须标明；可用独立精确代数和数值验证限定范围，
   不把数值吻合声明为一般定理。旧状态、边界、错误符号、单位、端口和时钟均纳入负例。
3. **实验接入准入**：确认模型的适用域后，逐一映射到现有 FOC/关节/IR 后端端口、角度、
   实际采样和电压生效时刻、状态、限幅、馈入/反馈和控制更新次数。未确认的控制器不自动注册
   到正式算法对照，不把双指令误接为单指令、不臆造抗饱和机制。适配失败时保留原始失败。
4. **统一实验与验收**：使用现有 studies/experiment API 和固定物理对象/共同工况及指标，
   保存所有采样、实际命令和生效电压、记录实际测量或派生语义和不能记录的信号。模型等价、闭环性能、
   稳定性、饱和、跨后端、SIL 与真机不是同一门槛。实验/控制器/植物/数据和来源哈希贯通，
   基准不因引入候选而改变。图表是证据的只读投影，不在 HTML 里独立重算成绩。

### 3.2 第一条实际确认：Fang & Chen MFCC（固定离散递推）

公开来源 DOI [10.3390/en17112649](https://www.mdpi.com/1996-1073/17/11/2649) 式 (12)、(13)、
表 2 P1。转录是工程师自编，不是论文 PDF；固定示例 g=Ts/9mH、Ts=100 µs、ωT=0.05，
不是论文性能表原工况。审查后的独立复矢量表达式与标量图做**精确有理仿射系数**比较：
所有 8 方程中每个常数项和 10 个独立输入/旧状态系数均相等，再用独立浮点复数递推核对
33 个任意旧状态组合及 120 拍的现有 paper replay。源绑定与旧/新状态、输出端口和单位
全部检查。改变同量纲公式符号即使仍能编译，也必须被拒绝。此次没有执行 Lean，不能称为
Lean 形式化定理；已有 Hu Lean 证明的范围保持独立。

```sh
oeal paper-ingest examples/paper/fang_mfcc.md --source-kind transcription \
  --citation 'Fang & Chen 2024, DOI 10.3390/en17112649, Eqs. 12-13' \
  --output outputs/paper/fang-source.json
oeal generate-algorithm examples/paper/fang_mfcc.json \
  --source outputs/paper/fang-source.json --paper examples/paper/fang_mfcc.md \
  --output outputs/paper/fang-model.json
oeal confirm-algorithm outputs/paper/fang-model.json \
  --source outputs/paper/fang-source.json --paper examples/paper/fang_mfcc.md \
  --profile fang-mfcc-fixed-recurrence --output outputs/paper/fang-confirmation
```

产物 `confirmation.json` 绑定执行模型/源/原始证据，复用原 paper replay 的 `trace.csv`，
另有逐 case 参考与实值对照 `independent-cases.csv`。通过 StudyTools 已有内容寻址
账本函数记录确认对象，`--ledger-dir` 可与后续统一研究共享账本目录。固定 profile 仅允许所审核的端口、
参数和假设；调用方不能自报通过、指定任意 verifier 或放宽容差。此报告
`confirmed_scoped_recurrence` **只表示该精确固定递推模型已确认**，不证明 H∞ 最优、
实际 PWM 时钟、饱和恢复、闭环稳定和论文性能结果；`closed_loop_admission` 仍阻塞，
`scientific_acceptance` 仍未评价。后续通过第 3 步后才将已确认模型/端口契约接入
同一 FOC/关节的 studies 及三层对照报告。其他论文沿用方法但必须有各自独立 profile，
不能继承本例的确认结论。

### 3.3 Fang 来源角色复核 v2（2026-12-30）

第 3.2 节原命令保留给历史证据重放，不修改其代码哈希或 AB 锁定清单。
新版确认应显式使用下列版本化入口；拒绝正确的内容哈希指向错误公式段，
也拒绝虽含正确公式但超出审定范围的更宽锚点。该检查是在同一固定源转录/数学
递推上增加 8 个审核方程的来源角色绑定，不推测源公式或原作者参数。

```sh
PYTHONPATH=src:. python -m oeal.fang_confirmation_v2 outputs/paper/fang-model.json \
  --source outputs/paper/fang-source.json --paper examples/paper/fang_mfcc.md \
  --output outputs/paper/fang-confirmation-v2
```

新的 `fang-mfcc-fixed-recurrence-v2` 报告绑定新版验算入口和原历史 verifier 的
SHA-256，保持 33 个独立工况、120 拍递推证据及旧有模型边界；在错误但哈希有效的
锚点下不创建确认输出。既有确认原件不被改写，重放结果不被升级为闭环/论文/硬件验收。

## 4. MFCC 固定转速植物接入预检（2026-12-28）

这是 **实验性绑定见证，不是已准入的正式 study，也不是论文或硬件性能验收**。
`benchmarks/fang_binding.py` 复用现有 Hu 电气植物 RK4 子步、独立闭式传播、
MFCC 已确认递推、原 PI、共同 SVPWM、`studies.stream`、内容寻址账本和视图组件。
不复制电机求解器，不将双指令 Hu 控制律降级为单指令，不更改已有 study 或 B1 门槛。

```sh
PYTHONPATH=src python -m benchmarks.fang_binding outputs/fang/ledger \
  --view outputs/fang/view.json
```

默认工况是原 studies 参数的**合成变体**：仅 Ld=Lq=9 mH，Rs=0.3 Ω、
ψ=0.03 Wb、7 极对（非原论文表2植物）；48 V、预设电角速度 500 rad/s、
100 µs 控制周期、5 µs 名义积分步长、单拍延迟、k=50 的 0.1 A q 轴阶跃，
两者初始电流与控制状态为零，之前命令零。同一植物、时序和参考，但 PI 带宽
固定为原 studies 的值，**未匹配闭环带宽**，不能宣称 MFCC 性能优胜。原研究
Hu 的两路子步及原匹配带宽 PI 保留不变。

时序明确区分原始命令 u[k−1]、当时的逆 Park 角及当前转子角下的实际施压：
此实验性策略在命令发出时逆 Park，下一拍加载静止坐标电压；当拍 dq 施压
一般不同于原始 u[k−1]。Fang 论文不充分确定实际硬件角度策略，
故本策略绝非作者 PWM 实现的复现。超过调制/参考约束、不同速度/周期/参数、
不支持时序或独立参考失配返回阻塞记录；不静默限幅、不把部分轨迹当正式对比。
旧状态和本拍计算后的状态分别记录，后者供下一拍使用；末行 next 电流的
物理时刻为 k+1。

本预检 300 拍，每个控制器原生积分与独立闭式电流传播最大差分别约
1.94e−12 A、1.77e−12 A。实验回执仍为
`closed_loop_admission=blocked_experimental_binding_only`、
`scientific_acceptance=not_evaluated`。正式注册前需另行确认论文时序及适用域、
稳定性/限幅与同带宽基准；本节不变更原模型确认结论。

## 5. 逐篇接入的首批限定候选（2026-12-28）

沿用第 3 节的准入规则，每篇先走已有的 `paper-ingest → generate-algorithm →
run-algorithm`，再对适用的原生物理对象做独立参考检查。不新增平行求解器、账本或报告系统。
这些候选的模型范围是**转录或独立修正后的可执行组件**，不是作者原文的完整复现。

| DOI | 已执行的限定范围 | 未解决的问题 |
| --- | --- | --- |
| 10.1109/TIE.2025.3567673 | Yuan 零速 q 轴有源电阻递推，300 拍，旧/新状态参考及原生电气植物见证 | 接受稿式 (19) 的输出预旋转可抵消式 (5) 中反馈路径的转角，仍需核实正式版端口、PIN 抗饱和与闭环准入 |
| 10.3390/en18164306 | Lan q 轴脉冲差分电感组件，锁轴原生 PMSM、有限电阻偏差与负电感反例 | 作者滤波/脉冲实测、扫频整定与完整闭环 |
| 10.3390/s26031072 | He 静止坐标电压保持下的独立预测组件，81 个独立重置速度工况、原生 PMSM、账本与视图投影 | 式 (3) 至 (5) 的投影时基、式 (4) 与 (6)–(7) 的反电势约定、FFRLS、死区与完整闭环 |

回归入口（仓库根目录，现有依赖即可，无 MATLAB）：

```sh
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_yuan_standstill.py'
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_lan_lq_pulse.py'
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_he_zoh_binding.py'
PYTHONPATH=src:. python -m benchmarks.he_zoh_binding outputs/paper/he-candidate
```

He 的每一行都独立重置。组件证据 v2 用 `printed_regression_gap_a` 存放 v1 的
`printed_sign_error_a` 总差值，另列纯符号差、泰勒项和电压项。式 (13) 的带符号探针
取初始电流模和 T_s=T，仅作外推诊断。Yuan 的 CLI 输入是合成外部序列，
不能作为已注册的闭环 study。Lan 估计器出现有限负电感意味着仍需物理有效性检查；
不因数值运行正常而掩盖失效工况。所有候选保持 `scientific_acceptance=not_evaluated`，
不得因为编译、模型组件参考或数值吻合就继承 Fang 的独立确认结论。

当前扩展瓶颈不是再写一个仿真器，而是逐类审查并注册控制器端口/状态/时钟/适用域、
独立确认 profile 和原生 study 的安全绑定。现有标量编译器的单位基底 A/V/s 与固定时钟
不直接覆盖机械、热、多率调度或神经模型；这些类型应优先复用现有 OEAL 对应物理模型，
明确缺失参数、数据与证据，不扩大任意代码或任意 verifier 的信任面。

### 5.1 独立来源复核（2026-12-28）

- [Wang 2DOF](https://journal.hep.com.cn/fitee/EN/10.1631/FITEE.1601390)：期刊 PDF
  第 574 页式 (19) 的分母含与分子相同的 (1-t_1 z^{-1})，参考跟踪可以约分。
  撤回“多出因子”的旧判断；不能把此约分套用于扰动通道。
- [Lan](https://www.mdpi.com/1996-1073/18/16/4306)：此前 +4.92% / +7.67% 的
  有限电阻偏差对应独立归零、正脉冲端点的合成工况。无间隔交替稳态峰峰值会得到
  不同偏差；未见作者原始 ADC、滤波和取峰定义，不宜将前述偏差归因于论文算法。
- He 证据 v2 保留原 v1 总差值并重新命名，单列符号项；在零速符号差为零，
  但整式总差约 0.000937 A。原 v1 证据仍可复读。

### 5.2 相关专利的限定见证（历史阶段）

本节记录尚未取得霍士翔等 DOI 10.15938/j.emc.2024.09.014 完整论文时的历史实验。
现已取得期刊原文，见 §6；作者带宽与实际参数仍未复现。公开同作者专利
[CN115395842B](https://patents.google.com/patent/CN115395842B/zh) 的权利要求
4、5 在 q 轴正切输入上有不同写法。保留两条分支，使用自定义 1 A 输入归一化、
合成增益及锁轴电压保持条件，比较 12 个独立工况。此处仅计算公开专利的算术
和 OEAL 原生电气植物中点见证；未获得作者实现、实际采样与 PWM 装载时序，
不声称论文复现、频宽改善或产品可用。

```sh
PYTHONPATH=src:. python -m benchmarks.huo_patent_reconstruction outputs/paper/huo-patent
PYTHONPATH=src:. python -m unittest discover -s tests -p 'test_huo_patent_reconstruction.py'
```

## 6. 第二批逐篇阻塞核验（2026-12-28）

以下实验均保持 `scientific_acceptance=not_evaluated`，不是新增生产控制器或
正式研究注册。实验输出仍写到调用本地目录，不提交作者数据、PDF 或图片。

| DOI / 名称 | 新增可重复工作 | 剩余范围 |
| --- | --- | --- |
| 10.15938/j.emc.2024.09.014 | Huo [期刊原文](https://emc.hrbust.edu.cn/#/digest?ArticleID=6188)、源哈希及 Eq.7–9，双轴误差/增量/PWM 首次匹配条件 | 未确认真实电机 R/L/磁链、PI 与增量系数、装载时刻，未复现论文带宽 |
| 10.1631/FITEE.1601390 | Wang 2DOF RST，四组原生固定速电气控制见证，原文 Eq.19 约分已纠正 | 合成 400 V 母线；48 V 不可达被阻塞，未确认限幅与硬件 |
| 10.3390/machines13110995 | Jiang 独立六组离散反解及物理旋转 IPMSM 对照 | Euler 反解与原生连续植物仍不同；未准入完整控制器 |
| 10.3390/en17236096 | Gierczyński 官方四象限实测补充数据 2,084 行，原生模型编译/运行、444 留出网格 | 后续已取得官方 S5 静态 FEM 网格并复算，见 [round 2](paper-round2-20261228.md#group-c)；原文件由操作者从官方来源独立获得，作者动态轨迹仍未核验 |
| Track E Zhang/Liu/Wang/Kahsay | 限定原生双惯量、FOC、双编码器组件；统一 ledger、stream 和视图（见 [Track E](../benchmarks/track_e/README.md)） | 未验证全部作者工况；Liu 全时程须用显式长跑选项，Kahsay 接线仍条件性 |
| 10.3390/en18081914 | Kahsay 同轴转矩、不同加速的配对原生实验，5% 惯量失配负例 | 只判别结构条件，不确认作者实际接线或启动曲线 |

Huo 官方 PDF 可选传入 `--pdf`，只校验源内容及页锚点，不将全文入库。
Gierczyński 的官方 supplement 文件同样只在本地读取，账本仅保存其来源、执行和结果哈希。
Track E 的原生源摘要仍是复现边界，后续变更需重新核对。
[采样闭环](../benchmarks/track_e/swarm/README.md) 和[独立复核](../experiments/track_e_crosschecks/README.md)
共用检出检查。复核入口可按 DOI 运行短试验，核对外部归档时保留原基准、失败工况和论文适用范围。

```sh
PYTHONPATH=src:. python -m benchmarks.huo_paper_binding --pdf /path/to/article.pdf outputs/paper/huo
PYTHONPATH=src:. python -m benchmarks.wang_rst_binding outputs/paper/wang
PYTHONPATH=src:. python -m benchmarks.jiang_inverse_binding outputs/paper/jiang
PYTHONPATH=src:. python -m benchmarks.gierczynski_identification /path/to/supplement.zip \
  outputs/paper/gier.json --ledger outputs/paper/gier-ledger
PYTHONPATH=src:. python -m benchmarks.track_e outputs/paper/track-e
PYTHONPATH=src:. python -m experiments.track_e_crosschecks smoke --doi 10.3390/machines13070573
```

## 7. 持续前沿输入的独立队列（2026-12-30）

[前沿输入与限定验证](paper-frontier-intake-20261230.md) 记录新增的元数据、
原文或作者数据来源，以及实际独立验证与剩余门槛。发现计数和原有 24+36 篇
工作台分开；使用相同的离线发现 CLI、模型编译器及证据规则。
