# 公开有槽电机的带载电流反向

本轮把 PYLEECAN SPMSM_001 的 12 槽 8 极参考电机接入开关、电磁场、转子机械和绕组热反馈。
使用已有 PYLEECAN 原生 FEMM 模型的两个固定网格及零流结果，磁链和转矩按 50 mm 叠长换算。
复用 XFEMM 的滑移带和非线性材料表，C PI 从本机源文件编译，PWM 由 motulator 0.25.0 生成。
模型来源、版本、许可及材料范围见 [PYLEECAN 记录](p7-pyleecan.md)。

## 冻结输入

沿用有槽接入基准的 12 V 母线、2 rad/s 初始机械角速度、65 °C 绕组初温、0.002 kg·m²
转动惯量和 20 kHz 控制时钟。PWM 取 20 kHz，命令延迟一拍，起始驻留段用已标定反电势预置。
控制开始发出 +0.60 A，0.25 ms 改为 −0.60 A，0.35 ms 施加 0.050 N·m 正向阻力矩。
总窗 0.70 ms，热反馈每 0.10 ms 更新。采用 4000 rad/s 的整定参数，取已有 1.35 mH
的电感估计时，开环比例增益与采样时间的乘积 `Kp·Ts/L` 约为 0.20。实际 PI 比例增益由
本次零流场切线决定，积分增益按起始相电阻计算。参数用于离线验证这一短窗。

## 验收约定

记录控制采样的 q 轴电流及场步端点转矩的正反方向。正向采样电流峰值须超过 0.12 A，末值须
小于 −0.12 A。转矩最大值和末值须分别超过正向、反向 0.04 N·m。最后两个控制样本须持续处于
目标 ±0.12 A 内，场步端点的三相电流峰值均须小于等于 1.0 A。用门极驻留轨迹重算各拍平均电压，
与延迟一拍的命令最大分量差小于等于 4 mV。独立回算磁链、电流、机械、铜耗、热平衡和反馈时钟。
原生零流场对照仍采用原先同模型跨求解器的阈值，末态双网格按输入中的 0.4% 磁链差与
8 mN·m 转矩差验收。在首个有功驻留段以同初态零电压复跑，核对施加门极电压引起的电流和磁链变化。
网页的实际 q 轴电压均值由各控制拍内的驻留段电压积分，再投影到该拍起点的转子坐标系。

原窗运行到 0.55 ms 时，采样电流为 −0.3535 A。为观察进入目标带后能持续多少拍，
同时安排一组 0.80 ms 的重复运行。只将总拍数从 14 改为 16，逐列核对前 14 拍的控制、
开关和热记录。两组均用 ±0.12 A 连续两拍的同一门槛。

## 独立电磁工作点

相对机械角为 0°，对应原生模型的绝对角 22.5°。给定相电流 [0, +0.519615, −0.519615] A，
得到三相磁链 [+64.8346, −32.4839, −33.8866] mWb、加权应力转矩 +237.988 mN·m。
工作网格含 19,715 节点、37,930 单元。网页磁密图由该 `.ans` 中的线性三角元磁矢势梯度得到，
金线标示组号 11 的绕组边界。

从解包后的模型另试了相对机械角 1°、反相电流 [0, −0.519615, +0.519615] A。该次工作网格
的总转矩为正。为核对转角影响，补做 0°、1° 的零流和相同励磁对照，每点使用两个已有网格。
记录各点的总转矩、零流转矩及同角差值。该试验属于静态场点，沿用相同坐标和 50 mm 叠长。

| 相对机械角 | 网格 | 零流转矩 | 励磁总转矩 | 同角差值 |
|---|---|---:|---:|---:|
| 0° | 工作 | −0.649 mN·m | −239.286 mN·m | −238.637 mN·m |
| 0° | 复核 | +2.017 mN·m | −237.157 mN·m | −239.174 mN·m |
| 1° | 工作 | +656.599 mN·m | +418.115 mN·m | −238.484 mN·m |
| 1° | 复核 | +661.903 mN·m | +422.886 mN·m | −239.017 mN·m |

同角电流差值在两处均为负。1° 的零流转矩超过该负向差值的幅值，总转矩为正。
四组同角同电流跨网格转矩最大差为 5.304 mN·m。静态结果来自这一公开模型的加权应力积分。

## 0.70 ms 原窗结果

14 个控制采样、98 个 PWM 驻留段和 7 个热反馈窗全部完成。反向指令在 0.25 ms 发出，
门极在 0.30 ms 起应用对应占空比。反向指令后 0.20 ms，q 轴采样首次转负。
50 mN·m 负载从 0.35 ms 起作用，窗末转速相比负载施加时下降 18.885 mrad/s。

| 项目 | 记录值 | 判定 |
|---|---:|---|
| q 轴正峰 / 末值 | +0.461702 / −0.507908 A | 电流反向通过 |
| 电磁转矩正峰 / 末值 | +207.047 / −148.914 mN·m | 转矩反向通过 |
| 末两拍误差幅值 | 127.89 / 92.09 mA | 仅末拍在 ±120 mA 内，连续两拍未达标 |
| 场步端点三相峰值 | 0.441309 A | 通过 1.0 A 门槛 |
| 门极平均电压与延迟命令最大差 | 1.631 mV | 通过 4 mV 门槛 |
| 末态双网格磁链相对差 / 转矩绝对差 | 0.11566% / 2.493 mN·m | 通过 |

与同初态的零电压复跑相比，首个有功驻留段的电流与磁链矢量分别改变 5.893 mA、
7.567 µWb。窗口累计铜耗为 35.042 µJ，最大末态绕组温升为 0.140 µK。
门极、电路、机械和热平衡均从日志回算。零流跨求解器的磁链差为 0.01154%。
工作网格共调用 XFEMM 398 次，主机用时约 21.0 min。结果用于二维、理想开关的离线比较。

## 0.80 ms 延长窗结果

只将控制拍数从 14 延长到 16。两组编译得到相同的 C 控制器库，前 14 拍的控制、98 个开关
驻留段与 7 个热窗的 CSV 原始前缀逐字节一致。16 拍运行包含 112 个开关驻留段和 8 个热窗。

| 观察窗 | q 轴末值 | 末值误差 | 末端连续采样 | 总体验收 |
|---|---:|---:|---:|---|
| 0.70 ms | −0.507908 A | 92.09 mA | 1 拍 | 末段跟踪未达门槛 |
| 0.80 ms | −0.552340 A | 47.66 mA | 3 拍 | 通过 |

延长窗的最后三次采样均在 ±120 mA 内，首个持续进入误差带的采样发生于 0.70 ms。
末态电磁转矩 −158.954 mN·m，负载施加后转速变化 −29.119 mrad/s，三相峰值 0.480194 A。
PWM 延迟回算最大差 1.631 mV，末态双网格磁链相对差 0.11563%、转矩差 2.495 mN·m。
累计铜耗 49.787 µJ，末态最大绕组温升 0.199 µK。工作网格调用 XFEMM 452 次，主机用时
约 23.7 min。这组闭环只扫过约 0.092° 相对机械角，1° 的数值来自单独的静态转角对照。

## 本地复现

沿用 [XFEMM、GCC 与 Python 环境](p7-live-field-sil.md#复现方式)。下载证据并把其中的
`source.zip` 解压到 `model/` 与 `evidence/` 所在的根目录。从该目录运行以下命令。
模型、输入、轨迹和工作点目录随证据提供。使用新输出目录。
已经从网页证据包解压复算同一独立工作点，并在解包目录重新编译 C，完成既有 4 拍正向有槽工况。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
export OPENBLAS_NUM_THREADS=1
python benchmarks/p7_slotted_reversal_report.py point --xfemm "$solver" \
  --bundle model --output outputs/point --angle-deg 0 \
  --current-abc 0 0.5196152422706632 -0.5196152422706632
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
  --protocol benchmarks/p7-live-slotted-reversal.json --controller c-f32 \
  --startup back-emf --output outputs/run
python benchmarks/p7_slotted_reversal_report.py evaluate outputs/run \
  --bundle model --point outputs/point --web-output outputs/data.js
```

回算归档结果时，读取原始 CSV、零流 FEMM 结果和 XFEMM 关键场解日志。

```bash
python benchmarks/p7_slotted_reversal_report.py evaluate evidence/run \
  --bundle model --point evidence/point --web-output replay-data.js
```

延长窗由同一冻结输入生成。先运行下列命令完成第二组，再将 `--extension outputs/extension`
加到新仿真轨迹的回算命令中。带延长窗的归档可传入 `--extension evidence/extension`。

```bash
python benchmarks/p7_slotted_reversal_report.py prepare-extension --output outputs/extension-input.json
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
  --protocol outputs/extension-input.json --controller c-f32 \
  --startup back-emf --output outputs/extension
```

静态转角对照可分别用两个原生网格生成，并在回算命令中加入 `--angle-audit outputs/angle-audit`。
归档对应 `--angle-audit evidence/angle-audit`。

```bash
for grid in grid0-open grid1-open; do
  python benchmarks/p7_slotted_reversal_report.py audit-angle --bundle model --xfemm "$solver" \
    --output outputs/angle-audit --grid "$grid"
done
```
