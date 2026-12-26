# OEAL 工程工作台

默认打开算法对比。先点选控制器，再统一切换电机工况。ⓘ 展示共享参数，模型设计页可展开控制模块、查看方程和选择信号。原始实验保留在多实验叠加和实验记录里。

模型设计页按模块列出输入和输出。选择绿色端口可查看波形，拖动滑块可逐点读数。阶跃归档以同参数解析模型复算内部量，只有电流与归档逐点复核通过后才显示。锁轴可切换控制半拍和场积分，带载可切换控制采样和 PWM 半周期。反转场解样例另有独立的开关沿时钟。“全部原始通道”列出当前控制、半拍或开关沿记录的原始列。横线表示当前时刻没有对应数据。

运行 `python tools/workbench/prepare_motor.py` 后，用 `node tools/workbench/verify_ports.cjs` 校验 100 份记录的发出拍和实际装载顺序。锁轴最后一拍没有下一半拍记录，不能补出尚未执行的第二条指令。

合成 SPMSM 可打开“激励与整定”，在浏览器调整阶跃、脉冲、正负切换和正弦输入，拖动给定时刻或幅值，调整 PI 和 Hu 增益后运行。设置按电频与电感保存在浏览器本地。控制周期 50 μs，固定电频，母线 48 V，采用两个半周期的解析状态传播，超出线性调制域停止。归档基准采用 RK4，复核阈值为 2 μA。锁轴和带载只展示已有归档；未计算组合不可选。

打开 [工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html)。离线浏览可下载下方的工作台包。概览卡片上的结果数量可以直达该模块的实验列表，选择模块后也可点击下方的实验名称。进入「实验结果」可按名称、模块、文件和工件编号查询。GitHub 链接需要网络。

## 由 GitHub Actions 生成资产

普通使用直接进入在线工作台。仓库仅保留工作台源码、证据清单、实验目录和分支快照。工作台 HTML、仿真输出、ZIP、媒体和求解缓存由 [OEAL workbench assets](https://github.com/lse872317312010/open-engineering-agent-lab/actions/workflows/workbench-assets.yml) 在临时 Linux runner 上生成。打开通过的运行记录，在 Artifacts 中按需下载。

| 工件 | 用途 | 设置的保留时间 |
| --- | --- | --- |
| `OEAL-workbench` | 解压后打开 `index.html` 查看 15 组 SVG、PNG、CSV 和可选的两段 MP4，打开 `workbench.html` 使用独立工作台。 | 30 天 |
| `OEAL-workbench-site` | 提供现有 Site 的工作台更新文件，包含 41 份隔离报告、681 张表、联动回放与 `SHA256SUMS`。合入已有站点目录后需经 HTTP 提供。工作流没有站点写权限。 | 30 天 |
| `OEAL-workbench-data` | 7 份工作台快照、目录、求解器来源与逐单元校验记录。解压到对应提交的仓库根目录即可重建独立 HTML。 | 30 天 |
| `OEAL-workbench-inputs-…` | 保存 50 份可能过期的源 ZIP，另两份按固定 Release ID 恢复。首次生成或剩余不到 30 天时重新保存。 | 90 天 |
| `OEAL-workbench-native-…` | 经过两组原生场解和全部 14,820 帧验证的压缩磁场及误差报告。模型、采样、求解、压缩、重建校验或锁定的依赖变化后，旧场解不再复用。 | 90 天 |

### 触发条件与时间预算

普通提交只运行已有的常规检查。只有明确请求生成资产时才会分配工作台 runner。以下预算用于安排工作，实际耗时受 runner 与网络影响。

| 需求 | 触发方式 | 时间预算 |
| --- | --- | --- |
| 文档、展示或测试改动 | 运行常规 CI，无需生成资产。纯文档和工作台推送跳过 P1、P5、P6、ARM 四项专项任务。PR 仍保留原检查。 | 最近一次常规 CI 约 29 秒 |
| 生成工作台 | 手动 Run workflow，保留默认选项。尚在功能分支时，可在一次相关推送的末条提交消息加 `[workbench-pack]`。可另加 `[verify-release]` 验证长期归档。仅适用于 `main` 和 `feature/oeal-workbench`。 | 预计 5–20 分钟，超时上限 35 分钟 |
| 导出两段视频 | 仅手动勾选 `videos`，默认关闭。 | 额外数分钟 |
| 全量磁场求解 | 仅手动勾选 `recompute`，默认关闭。之前的两份原生场解、14,820 帧和压缩结果都要重新校验。 | 建议预留 4–6 小时，超时上限 350 分钟 |

GitHub 在工作流进入默认分支后提供 Run workflow 入口。推送无法开启长时求解或视频渲染。打包在下载大体积输入前查询场解。缺少匹配的场解或校验失败时提前停止，待安排重算窗口。复用时检查来源仓库、分支、事件、工作流、归档摘要和内部文件摘要。工作台工作流只读仓库和 Actions 工件。发布归档时使用的单次任务保留在归档标签上。

**长期输入归档**　当 Actions 备份不存在或已过期，工作流会从 [2026-12-21 实验源包](https://github.com/lse872317312010/open-engineering-agent-lab/releases/tag/workbench-inputs-2026-12-21) 恢复与当前清单同名、同摘要的 50 份原始 ZIP。恢复时验证 Release 中的清单和整个压缩包，再逐个核对 ZIP 的 SHA-256。新加入或变更的输入只接受其固定编号与摘要。缺件、校验失败、网格或采样不一致会中止本次构建。其余两个输入继续使用原有 Release。压缩磁场的恢复规则见下节。更新 [归档编号和摘要](input_release.json) 后，下次打包会执行完整恢复检查。工作流不会覆盖线上 Site。

### 磁场恢复和重算

打包与手动求解分别排队。每次打包先查找同一模型、输入和计算方法的已校验 Actions 场解。若工件已过期，在版本和输入仍匹配时可以读取已发布的 [Site 第 94 版](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/replay) 数据。原始验收记录和内容摘要保存在 [site_snapshot.json](site_snapshot.json)。

恢复过程检查计算代码和依赖的指纹、电机模型、52 组轨迹和采样数。按固定 SHA-256 读取目录和 56 个二进制块，重建 44,666,117 字节的磁场文件，再核对整个文件的摘要。Actions 摘要注明实际场解来源。原有验收记录来自对 562,130,310 个单元的完整数值核对，复用时重新测试快照和浏览器重建，不重复求解。若内容已变更、取不到原文件或校验不符，打包会停止。要更换模型或验证新求解器，请在独立时间窗口手动选择全量重算。

在无资产的源码检出中，数值内核与工作流测试仍可运行。包含快照的测试在 Actions 中执行。要用选定运行记录重建独立 HTML，可在对应提交的干净检出中运行以下命令，将 RUN_ID 替换为该次运行的数字编号。

```sh
gh run download RUN_ID --name OEAL-workbench-data --dir .
python tools/build_workbench.py
python tools/build_workbench.py --check
```

## 对比分析

从工程总览的模块卡或「对比分析」进入。归档的时序表还可从「实验结果」选择信号，点击「加入对比栏」后打开叠加或频谱。视图切换保留时域与 FFT 的曲线、选段及对齐方式。切换预设会恢复完整记录。对比栏和本地导入文件仅保留在当前页面内存中。

| 视图 | 可以直接复核的内容 |
| --- | --- |
| [电机联动回放](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/replay) | 52 组带载仿真，按 50 µs 控制时钟并排查看波形、二维磁场、定子温度和三维磁图。支持拖动、逐帧、循环、同屏、探针与整帧导出。 |
| [多实验叠加](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/overlay/step) | 最多四条同单位曲线。选择 PI / Hu、电感偏差、正反转、宿主延迟或 FE / ROM。下方同时提供选段极值、RMS、相对 A 的差值和来源。可打开差值面板放大查看重合的曲线。 |
| [Bode 图](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/bode/paper) | Hu 开环单 / 双指令，PI / Hu 配平后的标称闭环，以及独立的 [SFRA 扫频](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/bode/tone)。幅值与相位共用对数频率轴，游标同步显示。 |
| [FFT 频谱](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/fft/tone) | 原始采样，矩形、周期 Hann、周期 Blackman 窗，线性峰值或 dB。可查看选段、采样率、频点间距、Nyquist 频率及峰值。 |
| [二维磁场](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/magnetic) | 公开 SPMSM_001 模型的两份 xFEMM 场解，可跳到[对应轨迹及原生场解取样点](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/overlay/witness)。另有 [12 个矩形回流导体静磁算例](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/magnetic/p7-magnetic)。 |
| [温度云图](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/thermal) | 38 份平板与 87 份定子场数据。支持接触热阻、瞬态时间滑块、网格、FE、ROM 22 与 ROM 33。可切换温度与温升。 |
| [三维磁图](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/map) | 567 个 Baldor 原始点、两个 25 点 FEMM 训练网格、[819 点 SPMSM_001 机械角扫描](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/map/motor)。可拖动旋转、切换散点、查看同坐标差值，固定 d 或 q 轴电流绘制截面，或固定两轴电流扫描机械角。 |

所有线图可移动游标，单击固定或释放，左右键沿 A 的样点移动。并排场图共用物理坐标、色标及探针。三维磁图按最近投影点选择样本，两张图共享摄影视角和电流坐标，左右键按原表顺序选择。各图提供 SVG、2 倍尺寸 PNG 和带单位的 UTF-8 CSV。A/B 并排时也可合并导出。SVG 内含来源元数据，二维场保留 960 × 960 栅格和矢量轴标。CSV 使用原始节点、单元或采样点，保留浮点精度。

### 联动回放

打开[算法对比](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/replay/strategy)、[偏置返回](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/replay/observer)或[正反转对比](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/replay/direction)。从电机、控制器和联合仿真模块也能进入。带载时域叠加的前两条曲线可直接送入回放。其他控制实验、锁轴实验和导入波形没有这批带载实验的场数据，保持独立展示。

1. 选择 A、B 两组实验，或展开实验矩阵，按初始工况、给定、死区、数值积分级别和算法选取。勾选「仅显示与 A 同工况的算法」可以固定工况。切换实验保留采样时刻。矩阵的判定直接取自 #118，包括未通过和未稳定的记录。矩阵 CSV 导出当前筛选的全部实验，含初始条件、判定、热场估算峰值和轨迹摘要。未稳定的恢复时间留空。
2. 拖动时间轴或波形可暂停并定位到最近的控制采样点。左右键逐帧，Home、End 到当前区间首尾，空格播放或暂停。默认在给定释放点。起点、给定、释放、终点及「最大差异」可以直接跳转。最大差异取所选时间区间内 |B − A| 最大的首个样点。点击带「过零」的角速度读数，查看末段变号后的首个样点。零点只能定位在相邻样点之间。
3. 选择上升沿、脉冲、释放、恢复或末段，波形与滑块同步放大。播放速度表示每秒显示的帧数。机器跟不上目标帧率时逐帧顺延。页面转入后台时暂停。点击「同屏」查看波形和六张图，Esc 返回常规布局。
4. 磁场与温度图共用定子物理坐标。移动探针可同时读取两个实验的磁场与热场，单击锁定或解除。点击「磁场曲线」或「温度曲线」可查看该位置的时域变化。例如[对比绕组区域的温升](https://oeal-engineering-workbench.lse87231731.chatgpt.site/workbench.html#analysis/replay/9-14-45-probeRise-mag-rise-torque-all-42-29-full~0.036,0.006)。三维图可拖动调整两个面板的视角。切换到放大视图可并排检查单类场图。
5. 「当前帧链接」保留两组实验、采样位置、各图物理量、三维视角、显示布局、时段和锁定的探针坐标。在同机打开链接或保留 # 后的片段即可复现。图像导出包括当前游标、两组空间图和锁定的探针读数。图像及场值文件名包含帧号和时间，例如 f046-2250us。
6. 整段波形 CSV 每个采样点含 A、B 各一行。场值 CSV 给出当前两组的三角单元质心、温度场节点、三维图截面和工作点。二维场值取自离线重建结果，标量峰值和场解转矩取自压缩前的求解结果。导出的帧序号从 1 开始，链接与单元、节点索引从 0 开始。

#### 仿真范围与读数

锁定点始终使用定子坐标。逐帧按转子位置反向旋转查询坐标，在本帧网格寻找所属三角形，磁通密度使用该单元的矢量，温度由三个节点按形函数插值。时间曲线要求两组在整个时段都有该物理量的网格解。波形 CSV 包含锁定点坐标、|B|、Bₓ、Bᵧ、ΔT_Cu 和估算温度，缺失的场值留空。两个实验各自的磁通密度矢量重建误差上限为 0.1 mT，因此分量或模的组间差可能包含至多 0.2 mT 的重建误差。

采用 Pyleecan SPMSM_001，12 槽、8 极、50 mm 叠长。52 组带载轨迹来自 #118 固定提交。每组 285 帧，从 0 至 14.20 ms，每 50 µs 采样。给定脉冲为 [0.25, 2.25) ms。最后一个开关驻留终点 14.25 ms 没有新的控制采样，保留在原实验验收中。波形读数与逐帧结果不外推到此时刻。

| 初始工况 | 机械角 θₘ₀ / ° | 机械角速度 ωₘ₀ / (rad/s) | 负载转矩 T_L / (N·m) | 绕组温度 T_w₀ / °C | 死区 / ns |
| --- | ---: | ---: | ---: | ---: | ---: |
| 初始正转 | 7.5 | 6 | 0.020 | 25 | 0 或 500 |
| 初始反转 | 52.3 | −9 | −0.030 | 65 | 0 或 500 |
| 中间角留出工况 | 31.25 | 11.5 | 0.025 | 45 | 750 |

- 记录含 Hu 双指令、跟踪、边沿返回和偏置返回，给定为 ±0.80 A。n1、n2 表示开关驻留积分细化级别。只提供有归档的组合。中间角与正转预设同时变更初始状态、负载和死区，不能作单因素归因。
- 联合判定沿用脉冲末 1/4 段均值的 10% 相对容差和 2 ms 恢复期限，dq 电流幅值需进入并持续保持在 0.05 A 以内。开关沿恢复时间与 0.95 A 相电流峰值单列。未稳定表示在原始观察窗口内没有满足持续入带的时刻。判定只适用于归档仿真。
- 二维场按每帧的机械角与 d、q 轴电流独立复算。电角为 4θₘ 加磁图零位偏置。逆 Park、逆 Clarke 后传给 xFEMM。通过滑动气隙将转子坐标及磁通密度矢量按 θₘ + 22.5° 同步转至定子参考系。孔内指针仅表示机械角，正向逆时针。空白区域无网格解。原始网格有两种拓扑，按帧关联，不按节点号跨网格相减。峰值使用原解。离线数据逐单元校验，磁通密度矢量重建误差不超过 0.1 mT。
- 三维磁图严格使用原仿真的 CyclePlant。机械角方向按 90° 周期处理，端点取两侧独立结果的平均值后作三次样条，电流平面在 3 × 3 网格内双线性插值。离散点表示当前角度的截面节点。高度和颜色表示同一物理量。彩色圆环标出当前工作点，尾迹将最近 16 步电流投影到当前截面。Tₑ 取磁图，T_FE 取逐帧原生场解。转矩差、径向场差、切向场差取独立求解输出减磁图插值，与空间场压缩误差分开。
- T_w、T_c 为原实验的两节点绕组和机壳温度。定子云图按开关驻留区间积分铜耗，按 24 个绕组区体积均匀分配，以 50 µs 步长在 P7 的 14,566 节点全阶热模型上作后向欧拉积分。首帧没有上一周期的平均功率，留空。ΔT_Cu 是零初值下的铜耗附加温升，单位 µK。估算温度 T 加入初始绕组与铁芯的热扩散，界面按节点热容量加权。铁芯与环境假设 25 °C，对流系数为 20 W/(m²·K)。材料为仿真参数。两类空间场均在原始控制轨迹上离线复算，未回写原实验。

### 物理量、坐标和计算约定

- 横纵轴均带物理量及单位，量纲为一时写作 1。不同类型的实验需自行确认坐标系、测量位置、参考方向和初始条件。单位相同并不保证模型可比。时间选段输入秒，显示按量级换算为 s、ms 或 µs。首点归零只平移时钟。差值使用显示时间轴逐点配对，允许浮点舍入误差。统计按样本等权。时域差值为各曲线减 A，场图与磁图为 A 减 B。温度用 °C，温差用 K，微小定子温升用 µK。
- 431 张归档候选时序表中有 379 张可直接做全程 FFT，50 张为变步长，2 张有重复时间戳。FFT 要求 8 至 262144 点，时间严格递增，每步相对平均步长偏差不超过 10⁻⁶。对不合格的选段，工作台提示异常区间，在存在合格连续段时允许手动采用。所有曲线随后重新校验。无静默重采样、删点或补零。
- FFT 先按选项去算术均值，再乘窗。单边峰值按窗权总和归一化，直流及偶数 N 的 Nyquist 分量不翻倍，其他非负频点乘 2。Δf = fₛ / N。非 2 的幂长度用 Bluestein 卷积保留原始频点。dB 参考为 1 个纵轴单位，频谱表示峰值幅度。0 的对数留空。含瞬态的最大谱线不能直接解释为基频。
- Bode 幅值为 20 log₁₀(|H| / H₀)，相位以度表示，可选主值或沿频率展开。0 幅值的 dB 和相位留空。解耦 q 轴开环仅标出基准首个下降交越和对应相位裕量。闭环带宽使用 1/√2（−3.0103 dB）门限。SFRA 在每个工况保留 8 个相干频点，按「输出 ← 输入」选择矩阵元素。跟踪、返回比和输入灵敏度无量纲，被控对象与扰动通道参考 1 A/V。稀疏点之间的连线仅供阅读，不能由单个矩阵元素推断多变量稳定裕量。
- 两份电机场均用原始平面三角形。由节点 A_z 计算单元 Bₓ = ∂A_z/∂y 和 Bᵧ = −∂A_z/∂x，单位 T。矩形基准磁通密度用 µT。归一化箭头仅表示方向。热场按单元内节点线性插值，保留接触界面重合节点及孔洞。定子温度为 25 °C 环境加归档温升，温度差直接用原始温升相减。统计与导出使用完整网格。单元位置为质心。
- 并排瞬态图的 B 使用最接近 A 的归档时刻并独立标注。差值要求网格、顺序、物理量位置和时刻匹配。磁图只在同一个模型内按相同的 i_d、i_q 配对。曲面用相邻四点连面，以四角均值着色。原始采样点始终前置显示，不向域外补值。Baldor 数据遵循峰值约定，源记录没有温度。两组 FEMM 训练网格均为 0°。SPMSM_001 表逐角度保留 3 × 3 电流网格，0° 与 90° 是独立场解。

### 本地导入

时域或 FFT 可导入 UTF-8 逗号分隔的 CSV，单文件至多 32 MiB。列名唯一，时间列为 `time_s`，信号使用带物理单位的列名，如 `iq_a`、`id_a`、`torque_nm`、`winding_c`。单位字典见 [experiments.js](experiments.js)。FFT 至少需要 8 个等间隔样本。文件名作为算法及工况图例。

频响导入支持 1 至 4 个小于 16 MiB 的 CSV，列顺序为 `frequency_hz,gain_db,phase_deg`，频率为正且严格递增。选择同一传递定义和参考量，支持无量纲、1 A/V、1 V/A。导入数据不会自动上传。

### 分支证据与重建

三组研究数据固定到下表的提交，仅作为模型仿真或解析重建使用。它们不代表主线验收、硬件测量或目标电机精度保证。页面内保留相应模型、工况及来源，未通过的脉冲与归零联合判定同样可见。

| 来源 | 固定提交 | 内容 |
| --- | --- | --- |
| [#102](https://github.com/lse872317312010/open-engineering-agent-lab/pull/102) | `efdba38bba9c462304f4f2969c6c83f326613100` | 两种电频、三档电感、两种控制器共 12 条阶跃，3 组各 4096 点的频响。 |
| [#112](https://github.com/lse872317312010/open-engineering-agent-lab/pull/112) | `5992408d2a708f6d0cf3c4adfebb961840c42129` | 三种工况、两档 β、两档注入幅度、五个 2 × 2 复数矩阵。保留 2500 Hz 四份双轴注入原始记录。正转 7000 r/min、β = 1、q 轴 0.05 A 给定下，T_qq 幅值约 −1.10730 dB，相位约 −98.70541°。 |
| [#118](https://github.com/lse872317312010/open-engineering-agent-lab/pull/118) | `328bb082d02153bd6e6d460191e624ae0bd8dd36` | 锁轴 48 组场积分轨迹，带载 52 组控制采样，以及场解所对应带载轨迹的额外开关沿时钟。两份原生场解分别对应 52.3° 与约 52.025408°，和整数角点表分开展示。 |

直接构建页面需要标准库和上述 Actions 数据快照。建议用支持 `DecompressionStream` 的新版 Edge 或 Chrome 打开。单文件内含所有对比预设的指定信号、控制实验、公开电机、稳态二维数据、默认定子工况末帧及三维磁图。完整结果库及其他时间帧依赖 `outputs/workbench-results/` 与 `outputs/workbench-analysis/fields/`。移动工作台时保留与 `reports/` 的相对位置。缺少文件会提示恢复缓存，不会替换成其他工况。

重建快照时，先按下节说明恢复工件。控制基准需要 Git 对象库已有上述提交和 NumPy。控制脚本按固定 Git 对象校验源文件，在临时源码目录中运行。公开电机脚本只解包校验固定数据。ZIP、实验目录与场快照均使用原始数据精度。再执行以下命令。

```sh
python tools/workbench/prepare_control.py
python tools/workbench/prepare_motor.py
python tools/workbench/prepare_fields.py
python tools/workbench/prepare_traces.py
# 继续执行下文的联动数据重建，或先恢复对应运行的联动快照。
python tools/build_workbench.py
```

数值测试使用 NumPy 和 Node.js。浏览器检查使用 Playwright Python 包，Windows 默认使用 Edge，Actions 使用 Chrome。`--portable` 在临时目录中隔离验证独立 HTML。完整测试还遍历所有场记录和归档时序表。站点包生成后，Node.js 使用工作台的实际加载代码解压，并逐字节对照压缩前的数组、原始表与绘图数据。

```sh
python -m pytest tests/test_workbench_analysis.py tests/test_workbench_replay.py -q
python tools/workbench/verify_replay.py
python tools/workbench/verify_analysis.py --portable
python tools/workbench/verify_analysis.py
python tools/build_workbench.py --check
```

运行 `python tools/workbench/export_examples.py` 可用 Edge 从工作台直接导出 15 组示例，生成 `outputs/workbench-analysis/examples/index.html` 和 `outputs/workbench-analysis/OEAL-workbench.zip`。压缩包内含独立工作台、图集、每组图的 SVG / PNG / CSV 与校验清单。需要视频时先执行 `python tools/workbench/export_replay_video.py`，再运行 `python tools/workbench/export_examples.py --videos`。视频导出依赖支持 libx264 的 FFmpeg 或 imageio-ffmpeg。导出会重新生成同名文件。

#### 重新生成联动数据

打开工作台、单文件离线构建和普通测试均无需运行求解器。以下步骤仅供从原证据重新计算。需要 NumPy、SciPy、归档 Git 对象及已按清单解压的 P7 热模型。命令按 Linux 或 WSL 环境书写。可在 Windows 生成请求与热场，将同一输出目录挂载给 Linux 求解器，再用 Windows 打包。请使用可信的证据和求解器。

1. 使用与 OEAL [build_solver.py](https://github.com/lse872317312010/open-engineering-agent-lab/blob/d3c5f8ff10a6bdbf576d7f0373120751bd2f9e9e/experiments/hu_period_work/build_solver.py) 一致的 Release 配置、Triangle 网格器和内置 Triangle。xFEMM 提交为 `1dba5a3133ad1619d6c767edd7f6aa52a6d7a085`，tangle 为 `b5d51ad8639526a83576b42aee5ce1ef82d96e9b`。本机独立构建的 femmcli SHA-256 为 `98e5fef13cf9ea5d23277a144914dd6c6fb7ccc5db0a729b85ca5cf5cd0ea669`。与上游二进制摘要不同，脚本在两份原生场解上逐字节核对结果后再开始批量计算。
2. 设置 FEMMCLI 为可执行文件的绝对路径。在仓库根目录执行以下命令。四个步骤分别准备输入、计算热场和角向系数、求解磁场、压缩并逐单元检查数据。保留 scratch 目录可断点续算。按机器资源调整并行度。

```sh
export PYTHONPATH=src
export OPENBLAS_NUM_THREADS=3
python tools/workbench/replay_inputs.py
python tools/workbench/prepare_replay.py
python tools/workbench/solve_replay.py --solver "$FEMMCLI" --scratch /tmp/oeal-frames --data outputs/workbench-analysis/replay --jobs 4
python tools/workbench/compress_replay.py
node tools/workbench/verify_replay_data.cjs --native
python tools/build_workbench.py
```

3. 14,820 帧中有 13,657 个不同的求解输入。相同输入只求解一次。磁场使用各自网格上的磁矢势基底、逐帧系数和稀疏单元修正，角向样条与热场使用独立基底。热场按每组每个节点对照全阶直接解。未压缩的磁矢势、原生标量、源网格、校验摘要和脚本审计结果保存在 `outputs/workbench-analysis/replay/`，不进入网页。完整重算需要数 GB 临时空间。默认页面和回放数据均可独立分发。

离线 FFT 内核为 [fft.js 4.0.4](vendor/fft.js)，保留 [MIT 许可](vendor/fft.LICENSE)，源文件 SHA-256 为 `4092b92cec888377666265b724d676628d377d4d5f56b03b76d9c2c27fd061ea`。公开 SPMSM_001 使用 [Pyleecan 几何](https://github.com/Eomys/pyleecan/blob/8654bd49fc005fdb19a38b1e39cd5d06198cdac1/pyleecan/Data/Machine/SPMSM_001.json)，页面内附原归档的 Apache-2.0 许可、版权说明及提取方式。

## 实验结果库

41 份仓库 HTML 是构建模板。结果库关联已发布的完整报告，并补充 13 组记录。每个条目显示工件与分支、提交或固定归档来源。不同实验来自不同时间与分支，不能据此判断当前 main 是否通过该专项。P7 的 dq 完整报告使用工件 13295853792，后续工件 13296455589 只保留坐标记录，单独列出。

浏览时请保留 `reports/workbench.html` 与 `outputs/workbench-results/` 的相对路径。约 3.7 GB 的展开结果及约 1.4 GB 的 ZIP 缓存在 Git 忽略的 outputs 目录，单独复制工作台 HTML 无法携带全部实验。默认由 Actions 在临时环境中下载和解压。需要离线复现时，可下载上述长期归档，将其解压到 `outputs/workbench/` 后从原有 Release 补齐另外两项。源清单见 [sources.json](sources.json)，文件及列信息见 [catalog.json](catalog.json)。

在仓库根目录重建时使用以下命令。已有 ZIP 的环境可省略 --download。首次下载需要已登录且具有工件读取权限的 GitHub CLI。脚本按固定工件编号获取，核对 SHA-256 后再展开。缺件或摘要不符时停止，不自动换用其他版本。

```sh
python tools/workbench/catalog.py --download
python tools/build_workbench.py
python tools/workbench/verify.py
```

最后一条是可选浏览器回归，需要 Playwright Python 包和 Microsoft Edge。GitHub PR 刷新与实验工件恢复分开执行。复现时要同时保留仓库内 evidence 下的两组记录。

### 统一图表

- 680 份 CSV 用于绘图。另有三张 3 × 3 相电感矩阵按 H 展示，一张样本划分索引仅提供原文件。交叉编译、处理器仿真与后续 dq 数据以结构化摘要呈现。
- 横轴、纵轴及图例注明物理量、单位及字段。量纲为一的量使用 1，角度区分 ° 和 rad。只有单位一致的列可在同一纵轴对照。字段没有明确单位时保留在原文件内。波形分析页另提供专用宿主差值图。
- 严格递增的时间、角度等序列按样点连线，其他数据使用散点。每段最多显示 20,000 条原始记录，可指定起始行。无效行不补零，统计和分段导出仅含当前选定列的有效样点。近似数值仅用于显示，CSV 可下载原表。
- P1 五张无表头轨迹使用 src/oeal/foc.py 定义的 13 列顺序，原文件保留首个样点。耗时单列数据增加从 1 开始的记录序号作为绘图横轴。电流环账本按 experiment_sha256 与验收记录匹配并核对指标。P3 全流程通过可同时包含预期失败的候选。
- 原报告保留发布时的坐标、图例和交互。统一绘图在工作台内实现，不改写归档报告。浏览器测试覆盖各可绘表的默认视图、原报告加载和导出解析，不替代数值验收或硬件实测。

## 2026-12-20 合入评估

基线为 main 的 0fa22bb。完整清单、分支头、增删行、依赖、检查统计和冲突文件见 [快照](snapshot.json)。评审建议仅适用于该批提交。41 个开放 PR 均为草稿，13 个直接面向主线。共 1429 个检查成功，163 个跳过，1 个失败。检查按头提交的 GitHub Check Runs 计数，包括不同工作流的作业，不代表独立测试数量或必需检查通过。已关闭未合并的 6 个 PR 另列。未修改远端。

| 建议 | PR | 评审重点 |
|---|---|---|
| 首批独立研究 | #102 Hu 论文复现、#108 FCL、#109 编码器预测、#112 SFRA、#114 FOBS、#119 双采样 | 新增专项为主。逐项核对固定工况、独立参考和反例。#102 限无饱和 SPMSM。#119 还需核对独立脚本输出。 |
| 单独评审核心改动 | #101 | 有符号阶跃指标、分数拍延迟及零延迟兼容性。避免与研究增量混在同一提交中。 |
| 后端专项 | #104 → #111 → #116 → #133 | 同一 FMU 双宿主、独立作业、能力检测和显式回退、重复 JSON 字段拒绝。归档波形可用于复算，合并前重新执行宿主专项。 |
| 研究依赖 | #102 → #103，#108 → #115 | 复核 Lean 定理及公理范围、选择性 FCL 的电压和时序边界。 |
| 额外审查 | #110、#100 | #110 虽面向 main，重放依赖 #101–103 固定来源。#100 跨 101 个文件，独立审查流水线权限、工件打包和发布。 |
| 暂缓 | #74、#113、#117 | #74 瞬态验收失败并涉及两个文档冲突。#113 本地数值断言失败。#117 与 README 冲突且是下列整条链的根。 |

### T3 研究链

依次按目标分支评审，每组结束后在更新后的主线上重跑相关基准。不要直接把链尾合入主线。

| 评审单元 | 顺序 | 重点 |
|---|---|---|
| 控制移植 | #117 → #118 → #120 → #121 → #122 | 饱和恢复、开关模型、速度反馈、电压电流约束、惯量与周期 |
| 时序与电热 | #124 → #125 → #126 → #127 → #128 → #129 | 反转、负载、ADC 与 PWM、桥损、控制器日志、导通曲线 |
| 归因和器件 | #131 → #132 → #134 → #135 → #136 | 留出噪声、步长收敛、死区、瞬态热阻、单管模型 |
| 稳定性与预测 | #137 → #138 → #139 → #140 → #141 | 极点、有限电压、归零、回算、半拍预测 |
| 带载复核 | #142 → #143 → #144 | 逐开关核验、积分细化、跨零轴功 |

### 未关联开放 PR 的 46 个分支

工作台按分支名和头提交匹配历史 PR。4 个头提交未匹配，保留待审。其余分支需对照历史 PR，不能只用领先提交数决定清理。

- codex/t3-excited-map 包含 #144 的全部历史，另有 12 个提交。相对主线共同祖先累计 2431 个文件、984664 行新增。优先审查相对 #144 的增量、第三方资产许可和分发体积。
- codex/t3-airgap-work 已被 excited-map 包含，涉及 xFEMM 原生场实验和离线报告，避免重复集成。
- codex/p9-resistance-deadtime 涉及驱动轨迹与原生场验证，累计改动 471 个文件。按功能拆分，并与现有波形和离线报告比较。
- codex/publish-snapshot-20261105 为历史快照，落后主线 189 个提交，优先核对归档价值。

### 本地验证

Windows、Python 3.12、NumPy 2.5.5。用 git merge-tree 分别计算各头提交与目标分支的合并树，在临时目录将基线与互不重叠的候选差异叠加。以 src 和项目根目录为 PYTHONPATH，运行 `python -m pytest -q --tb=short`。

- #101、#102、#108、#109、#112、#113、#114、#119 组合为 445 通过、67 跳过、1 失败。tests/test_dob_impedance_edge.py 第 27 行的精确比较得到 1 + 5.2549492016011035e-17j。需核对理论等式和浮点实现，并保留失配反例。
- 排除 #113 后重新从基线构建，442 通过、67 跳过、0 失败。跳过项未验证。该结果不覆盖全部专项工作流、商业工具和硬件。

## 更新方法

在仓库根目录运行，使用 Python 3.10 以上。更新远端快照需要已登录的 GitHub CLI、指向本仓库的 origin 和支持 merge-tree --write-tree 的 Git。

```sh
python tools/build_workbench.py
python tools/build_workbench.py --refresh
```

先恢复 Actions 数据快照。第一条命令离线构建。第二条先 fetch 并查询 GitHub，然后重建快照和页面。网页不会自动联网刷新。流程状态和评审建议来自人工核对，更新后应同步复审 index.html 与本文。快照时间为本地汇总时间，GitHub 查询分批进行。

## 跨宿主波形页约定

数据来自 [两次跨宿主复核](../../evidence/reviews/2026-12-13/fmu/README.md) 共用的四个原始 CSV。时间从秒换算为微秒，0–1500 µs，间隔 5 µs，含首尾 301 点。电压用零阶保持，状态以直线连接原始采样点。差值为第一序列减第二序列。统计只覆盖当前窗口。CSV 保留两条原始序列与差值，SVG 保留坐标、单位、图例、文件名和窗口信息。同一 FMU 的宿主一致性无法单独证明物理模型准确性。
