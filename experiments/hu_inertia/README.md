# T3 · 负载惯量与转子分段错位

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-skew-inertia) · `model_simulated` · Python 3.12

本实验保留原反转失败记录、采样时钟、PI 增益和全部速度门槛。研究能否在电机结构与控制器之间分配抑制速度波动的任务。实验设计先登记于 `6dd5955` 的 `contract.json`。按短时验收选型并固定后再跑留出工况。另在 `da33908` 登记原生场点核查，核查只用于量化场表偏差。

## 复用与参数

- 基准来自 `6b163c36488ef16eb5de402303ed46352590cf7f`。沿用 Pyleecan SPMSM_001、P7 的 819 点 xFEMM 静态场表、P9 反电动势与转轴耦合、直流电容、回馈支路、死区和双节点热反馈。保留原模型许可证、控制器和场表散列。
- Hu FSCD（DOI 10.1109/TTE.2025.3619989）双字电流环每 50 µs 更新，25 µs 半载波。motulator 速度 PI 每 1 ms 输出限扭指令。原 PI 与编码器角度前馈均使用 0.002 kg·m² 的设计惯量和 100 rad/s 带宽参数。q 轴指令限幅 ±0.88 A。前馈仅读取名义分段位置下的零电流转矩。研究扩展包括轴向分段、等效惯量加载和扰动工况。
- `design.py` 取同轴、刚性、传动比 1 的均匀圆盘，假设半径 100 mm、质量 0 至 3.2 kg，每档 0.4 kg。总惯量为 0.002 + mr²/2。忽略额外风阻、柔性和轴承损耗。基准惯量沿用上轮工程假设。
- `run_design.py` 将 50 mm 叠长分为 N 个等长段。第 j 段的机械偏角为 (j − (N−1)/2) × 15°/N，j 从 0 开始。各段共用瞬时静止坐标电流和机械速度。每段以自身角度查完整磁链、转矩和气隙磁密。因原表对应全叠长，按段长加权平均三相磁链和转矩，继续求解电流、轴速、母线与温度。中心和各段都限制在 |id| ≤ 0.6 A、|iq| ≤ 1.5 A。保留原热参数、电阻与损耗模型。
- `screen.py` 在 20、100 格/度的网格上分别按三相限制求转矩界。对每段角度平移后取平均，在必要条件中允许各段独立优化电流以得到宽松上界。短时检验取所有起点中最有利的 199 个采样间隔。若持续跟踪需经过至少 94°，则任意起点均会完整包含每个 4° 子弧的一次出现，须考虑最不利子弧。两档都超过动能允许值 1 µJ 才排除，分歧独列。筛查只给出必要条件。

## 如何选型

36 个组合各自计算两类必要条件。每种结构选择两档短时条件均未排除的最轻圆盘进入开关仿真，另保留原失败对照。上轮原始波形逐通道与本轮复算比对。所有短实验均以 52.30°、65 °C、−0.030 N·m 恒载和 500 ns 死区起步，1 ms 时从 −9 阶跃至 −10 rad/s。

| 结构 | 附加质量 kg | 细步长 PI 的 RMS | 细步长前馈的 RMS | 两档判定 |
|---|---:|---:|---:|---|
| 原转子 | 0 | 17.3511 | 16.5010 | 均折返 |
| 原转子加盘 | 0.8 | 0.8251 | 1.2655 | 均跨越，未通过 |
| 2 段 | 0 | 0.1102 | 0.0372 | 均通过 |
| 3 段 | 0 | 0.0324 | 0.0348 | 均通过 |
| 5 段 | 0 | 0.0330 | 0.0340 | 均通过 |

RMS 单位 rad/s。要求 31.05 至 41 ms 的 200 个真实轴速端点 RMS ≤ 0.12 rad/s、绝对峰值 ≤ 0.20 rad/s。所有积分子步端点三相绝对值严格低于 0.95 A。每段开关驻留分别积分 1 次、2 次，两档都须通过。还须单向跨过 15°，满足持续运行筛查。按新增质量、分段数、两档中较大的 RMS 依次最小化，选出零新增质量、两段 ±3.75°、PI 加前馈。这一选择优先减少结构复杂度。三段 PI 在短窗的 RMS 更低，未做长程验证。

## 持续运行与留出

从初始状态连续积分 201 ms。标称组前 41 ms 的全部通道须与被选短记录相同。留出组改用 59.5°、55 °C、750 ns 死区，真实偏角放大 1%，前馈仍用名义值。61 至 86 ms 增加 −0.015 N·m 负载脉冲。两相电流、母线电压与编码器各注入独立的 ±1 或 0 码扰动，使用前半载波采样与因果预测。固定种子及注入时点见契约。

`audit_design.py` 用独立 B 样条在各段局部 dq 坐标重建，再将磁链转回中心坐标。核验编码、PI、PWM、导通路径、磁链、动量、直流和热平衡。沿实际转角对负载、摩擦与电磁力矩积分，功与动能最大差 ≤ 10⁻⁷ J。`verify_stack.py` 按开关端点枚举所有窗口并逐个破坏 15 个通道检验拒绝能力。

- 每条长记录从 31.05 至 201 ms 需单向运行并跨过至少 90°。共 3,201 个连续滑动窗口，每窗 200 拍。每窗的 RMS、整个考核段的绝对峰值、全程相限及物理残差均须通过。
- 标称与留出两组在两档积分下均通过。四条轨迹中最大窗口 RMS 为 0.08044 rad/s 以下，峰值低于 0.119 rad/s，考核段至少经过 97.31°。结论适用于原场表的轴向分段近似。原转子加盘的短时失败仍保留。
- `witness.py` 取每条细步长长记录中首个最大绝对误差采样端点，各自独立调用两次原生 xFEMM。两次分段均值与闭环转矩的差分别约 −1.228 和 −0.117 mN·m。只核对两个状态，未在整个仿真中在线求场。分段端部漏磁、轴向耦合、制造公差分布和长期热稳态均未验证。一次合成扰动不能支持统计可靠性或硬件精度声明。

## 独立重放

在仓库中用 `python experiments/hu_inertia/bundle_stack.py check experiments/hu_inertia/evidence` 核对上轮基线、原始记录与归档源文件。取该目录的 `replay.zip` 解压到新目录，以下命令均在解压根目录执行。包内提供固定版本依赖、历史通道散列、24 条轨迹、4 份原生场解和计算脚本。

```sh
sha256sum --quiet -c SHA256SUMS
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python experiments/hu_inertia/test_design.py
python experiments/hu_inertia/bundle_stack.py parent expected
python experiments/hu_inertia/run_design.py check expected
python experiments/hu_inertia/verify_stack.py expected
python experiments/hu_inertia/witness.py expected native
python experiments/hu_inertia/run_design.py all rebuilt --jobs 4
python experiments/hu_inertia/verify_stack.py rebuilt --expected expected
```

重新求解场点时可另行执行 `python experiments/hu_inertia/witness.py expected native-new --solver /path/to/femmcli`，要求已登记的二进制摘要。常规检查直接复核原始日志、查询与解文件。不同平台重复运行在逐条指标容差内比较，同时要求选型、运动事件和每个通过判定一致。
