# T3 · 转子结构与控制算法的成对实验

[打开交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-paired-control) · Python 3.12 · g++ C++17 · model_simulated

## 为什么做这组实验

[上一轮](../hu_inertia/README.md)只对入选的两段转子和前馈做了长程反转。无法判断该结论能否迁移到正转、负载反向或不同电流控制器。先在 `bdc6be7` 登记 128 条轨迹，再用 `5568b4a` 的实现执行。冻结首轮报告的 SHA-256 后，在 `5537e2a` 登记速度环积分响应的独立试验，用 `dee38a3` 实现并复验。所有失败、两档分歧和先前阈值都保留。

## 不变项和可变项

- **电机与物理边界**。Pyleecan SPMSM_001，50 mm 叠长，xFEMM 819 点周期静态场表。按叠长平均两段或三段的磁链、气隙磁密与转矩。两段名义偏角 ±3.75°，三段为 −5°、0°、+5°。每段共用三相电流。无圆盘，惯量 0.002 kg·m²。使用上一轮 P9 电容、二极管供电与回馈、死区、绕组电阻和双节点温度模型。
- **数字控制**。motulator 速度 PI 每 1 ms 刷新，可加名义空载转矩的反向前馈。20 kHz 电流环对照 OEAL 解耦 PI 与 [Hu 一自由度 FSCD](https://doi.org/10.1109/TTE.2025.3619989) 双指令，K 为 0.4。复用原论文实现与整定，独立离散频响核对两者标称 q 轴首个 −3 dB 截止频率，均约 2239.39 Hz。PI 的两个半拍使用同一个 dq 指令，两者都按各自锁存角投影。先锁存上拍第二字，再锁存本拍第一字。电压和电流指令上限、原 12 位 ADC、18 位编码器、25 µs 采样延迟与因果预测均保持一致。论文只对应内环，本节联合工况和速度控制为项目扩展。
- **实验矩阵**。每组从 ±9 rad/s 在 1 ms 时阶跃到同方向 ±10 rad/s。55 °C，750 ns 死区，每次连续 681 ms。沿转向的负载从 0.030 N·m 在 61–86 ms 升至 0.045 N·m，在 361–386 ms 变为 −0.015 N·m，其余时间恢复原值。反向指负载符号翻转，轴速不换向。A 为 59.5° 和 +1% 分段偏差，B 为 359.25° 和 −1%。两者各用 721065、382719 两个种子、两个方向和每个开关驻留段 1 或 2 次积分。A/B 组合同时改变初角和分段偏差，不分别归因。
- **验收**。31.05 至 681 ms 的真实轴速端点共 12,801 个重叠窗口，每窗 200 拍，RMS ≤ 0.12 rad/s，绝对峰值 ≤ 0.20 rad/s。全程同向、考核段至少 360°，每个开关子步三相绝对值均小于 0.95 A。独立核验电压字、锁存、传感器、场表、轴功与动能、母线和热平衡。两个积分档位必须分别通过。
- **比较**。每次只改一个因素，其余配置和噪声完全匹配。差值取改动后减原值。仅当两档同号且较小的绝对差超过两臂各自步长变化量之和再加 1e−10 才标明方向。另报考核段拍末 dq 电流矢量相对本拍指令的 RMS、全程铜耗能量和三相峰值。分辨规则不代表统计显著性。

## 观察与后续试验

首轮 128 条有 54 条通过。按两个积分档合并，64 个工况有 26 个双通过、36 个双失败、2 个分歧。三段相对两段在全部 32 对里降低最差窗口 RMS。单独换为 Hu 的 32 对速度差异均未超出步长分辨规则。完整记录内的失败出现在负载反向附近。

后续固定三段、关闭前馈，保持 motulator 的跟踪带宽参数 αs 为 100 rad/s。仅把积分参数 αi 从 100 提至 200 rad/s。相应比例系数为 J(αs+αi)，积分系数为 Jαsαi，给定通道系数 Jαs 不变。原 A/B 复用 32 条，补 32 条。全部参数冻结后，C 从 142.15° 和 +1.5% 偏差起步，使用 40423、80571 两个新种子，同时跑原值和候选值各 16 条。

| 组别 | 原参数通过条数 | 候选通过条数 | 候选最差窗口 RMS，rad/s |
|---|---:|---:|---:|
| A | 16/16 | 16/16 | 0.08563 |
| B | 6/16 | 16/16 | 0.08873 |
| C 留出 | 0/16 | 16/16 | 0.10169 |

24 对积分参数对照都降低了速度误差，也都提高了电流跟踪误差、峰值与铜耗。没有用速度合格代替电气代价。仅覆盖一次连续整圈及有限工况，无法由此推断全速域、长期热稳态或实机性能。

## 数值核查与证据分层

- `engine.py` 复用 motulator 9971fcb 的载波、速度 PI、P9 的原始周期样条系数和 Hu/PI 原实现。仅把重复的半载波内计算编成 `dwell.cpp`。在局部双线性电流网格上解析求磁链切线，迭代满足梯形法拉第与转轴方程。按原 P9 中点法更新有限母线和热反馈。无快速数学选项。越界或未收敛会中断本次报告。
- 保留两档反转 201 ms 和正转 41 ms 的原 SciPy 记录，4 组对照判定一致。反转细步长组在下标 1348 首次出现量化差异，最大轴速差 0.004563 rad/s 以下。无逐拍等价推断。独立 Python 复核使用 B 样条、实际传感器时刻、整码差分和离散状态空间实现。通用仓库测试使用另一个固定版本的 motulator 2ffbf1a。
- `sector_check.py` 对 A、721065、Hu 加前馈的两种结构和两个方向，将行程划为四个 90° 区间，在各区间第一个绝对误差最大点按实际电流重解每段，共 16 个状态、40 次原生 xFEMM 求解。复核原始日志、查询、解文件散列与共同相电流。局部量 |ΔT|×50 µs/J 只表示单拍灵敏度。这里覆盖首轮配置，未对后续积分参数重做这些场点。分段均值未建模轴向漏磁与端部耦合，离散场点不提供累计误差界。
- 六个波形包分别保留每条轨迹所有 13,620 拍的真实速度、角度、dq、母线、绕组温度、转矩、拍内三相峰值、两组 PWM 比较字及每毫秒 q 指令和前馈。每个原始数组有独立摘要。用 `--full` 重建指定轨迹的全部 73 个通道，包括原始开关子步。四份参考记录保存在 anchors 中。

## 独立复算

在仓库根目录执行以下准备命令。也可以从工作台直接下载各 ZIP 并解压到同一新目录。只重算单条时仅需主包 replay.zip。解压和运行使用 Linux、Python 3.12 与 g++。

```sh
base=experiments/hu_paired
python -m pip install -r benchmarks/hu_recovery/requirements.txt
python "$base/bundle_pairs.py" "$base/evidence"
for z in "$base"/evidence/*.zip "$base"/evidence/*/*.zip; do unzip -q "$z" -d kit; done
cd kit
```

以下命令从解压根目录执行。每次使用新的输出目录。控制器实现、固定输入、许可证与依赖版本已包含在主包内。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pip install -r requirements.txt
base=experiments/hu_paired
sha256sum --quiet -c SHA256SUMS
python "$base/test_pairs.py"
python "$base/run_pairs.py" single --cell Cr40423-3ph-i200-2 --full
python "$base/check_pairs.py" expected
python "$base/sector_check.py" expected native --jobs 2
python "$base/run_pairs.py" rebuilt --jobs 4
python "$base/check_pairs.py" rebuilt --expected expected
for block in G C; do
  python "$base/run_pairs.py" "fresh/$block" --block "$block" --jobs 4
  python "$base/check_pairs.py" "fresh/$block" --block "$block" --expected "expected/$block"
done
```

同环境默认严格比较原始数组摘要和报告。跨平台可单独使用预登记的 `--portable` 比较数值和逐条判定，公开摘要差异。重新求场时使用 `sector_check.py expected new-fields --solver /path/to/femmcli`，要求已登记的二进制摘要。
