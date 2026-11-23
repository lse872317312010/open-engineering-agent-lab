# C 电流环的带速接管与开关级场耦合

## 固定对照

同一公开无槽 PMSM、12 V 母线、50 µs 采样、12 rad/s 初速、65 °C 初温。接入现有
IEEE754 binary32 电流 PI C 内核。控制器依赖采样电流、角度、转速和一次性场辨识的磁链参数，
控制器前馈每拍使用 `ω·[-Lq iq, ψpm + Ld id]`，开关驻留段继续由 XFEMM 计算磁链、转矩。
`ψpm=0.02602778 Wb`、`Ld=Lq=31.3056 µH` 取自既有 P7 场提参；PI 增益整定保持原链路输入。

两次运行保留一个 PWM 周期的投递延迟。空缓冲启动时首拍为零向量。带速接管方案在启用 PWM 前，
由初始角度与转速计算已知反电势 `vq=ωψpm`，以同样的 SVPWM 将其转换为首拍占空比。
从第二拍开始由原延迟队列输出正常控制命令，PI 积分器从零开始，零电流初始状态不变。
通过对照组隔离预置带来的差异。固定总长 1.6 ms，反向指令仍在 0.50 ms。

先验证单独载波解析极限。0.5 的对称占空比只产生零电压向量；使用非对称预置时，
首拍平均线电压由预置占空比确定。第二拍平均线电压由首拍送入队列的命令确定。
12 位比较量化造成每个相占空比至多半个计数误差。既有 P4 手算和无效输入向量覆盖 C PI ABI。

## 验收

- C 内核逐拍参与主链。相同二进制32输入和旧状态给到 Python 参考，连续值沿用 P4-f32 的
  `abs=2e-4, rel=2e-5`，两个限幅标志一致。
- 首拍场求解的 q 轴电流最大绝对值相对空缓冲降低至少 45%，首拍采样电流绝对值不高于 0.05 A。
  驻留段峰值与周期采样值分别报告。
- 反向采样进入目标 ±0.05 A 后应持续到工况结束，首次达标不迟于反向后的 0.9 ms。
- 基准与半步长的独立日志回算沿用前一阶段，控制采样值最大差≤0.03 A、末态转矩差≤1 mN·m。

## 有槽模型接入对照

另用相同场电路方程接入 PYLEECAN SPMSM_001 原生有槽 FEMM 模型。固定取证的粗/中网格，
保留 12 槽 8 极、非线性 B–H 和滑移带。机械角读数以原生 22.5° 为相对零点，空载磁链定
电角初始相位，电角增量为 4 倍机械角。原生 1 m 深度的磁链和加权应力转矩统一乘 0.05；
滑移带后处理的半径以 cm 保存，谐波场值按半径单位恢复到 T。
首个零电流点与原 Windows FEMM 结果比对，磁链矢量相对差≤0.2%，加权转矩差≤5 mN·m，
气隙指定位置径向与切向磁通密度的最大绝对差≤5 mT。

有槽窗口取 4 拍、12 V、初速 2 rad/s、q 轴指令 +0.8 A。电阻、热边界、转动惯量及负载
仍是离线研究假设。用场解块标签中的绕组支路号映射分相铜耗。门极第 2 拍开始接收 C 控制
命令。检查四拍内正向电流和转矩，保留零向量回放与末态网格差。这个窗口用于检查接口因果链。

## 复现方式

沿用[开放场耦合的 Linux 环境](p7-live-field-loop.md#复现)与固定的 motulator 0.25.0，
并安装 GCC。下列命令从仓库根目录运行，每次指定新的输出目录。GCC 编译现有 C 源文件
为宿主共享库，编译命令、版本、源码与库散列随运行记录。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
export OPENBLAS_NUM_THREADS=1
python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
  --protocol benchmarks/p7-live-field-sil.json --controller c-f32 \
  --startup zero --output outputs/sil-cold
python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
  --protocol benchmarks/p7-live-field-sil.json --controller c-f32 \
  --startup back-emf --output outputs/sil-preload
python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
  --protocol benchmarks/p7-live-field-sil.json --controller c-f32 \
  --startup back-emf --field-substeps 2 --output outputs/sil-half
```

将[原生有槽 FEMM 证据](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/41596131408/artifacts/13212208930)
解压成 `outputs/pyleecan-native`。该目录包含 `grid0-open` 与 `grid1-open`。只读入源场模型
与零流参考，检查它们的 SHA-256，再给电机施加动态工况。公开几何与绕组的来源、参数及许可见
[有槽模型的发布记录](p7-pyleecan.md)。如果先做独立场仿真，可用下面的 Python 接口输入相电流
和相对机械角。它保存可在 FEMM 打开的 `trial.fem` 和 `trial.ans`。

```python
# 从仓库根目录以 PYTHONPATH=benchmarks 运行。
from pathlib import Path

from p7_live_slotted import SlottedXFEMM

model = SlottedXFEMM(Path("../xfemm-p7/cfemm/bin/femmcli"), Path("outputs/slotted-point"),
                     Path("outputs/pyleecan-native"), "grid0-open")
print(model.solve([0., 4.3301270189, -4.3301270189], theta_rad=0.))
```

```bash
python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
  --slotted-bundle outputs/pyleecan-native --protocol benchmarks/p7-live-slotted-sil.json \
  --controller c-f32 --output outputs/sil-slotted
python benchmarks/check_p7_live_field_sil.py outputs/sil-cold outputs/sil-preload \
  outputs/sil-half --slotted outputs/sil-slotted
```

## 无槽带速接管结果（2026-11-23）

| 指标 | 空缓冲 | 反电势预置 | 预置与半步长 |
|---|---:|---:|---:|
| 首拍 q 轴电流峰值 | 0.39070 A | 0.12533 A | 0.12544 A |
| 首拍结束的采样电流 | −0.39070 A | −0.00441 A | −0.00340 A |
| 反向后进入目标 ±0.05 A 并保持 | 0.60 ms | 0.60 ms | 0.60 ms |
| 1.60 ms 末态 q 轴电流 | −0.34403 A | −0.34443 A | −0.34658 A |

首拍峰值降低 67.9%。减半步长的控制采样电流最大差 3.397 mA，末态转矩差
0.0840 mN·m。逐拍回算的实际 PWM 平均线电压与一拍前命令最大差 1.68 mV，
包含有限载波量化。C 输出与同输入 Python 参考的最大绝对差为 2.15×10⁻⁸，
两路限幅标志逐拍一致。对照说明首拍预置主要改善接管过程，当前反向整定时间由原电流环决定。

## 有槽模型短时联合仿真结果

| 指标 | 结果 |
|---|---:|
| 控制拍 / 有效电压驻留段 / 全部驻留段 | 4 / 12 / 22 |
| 原生场求解 / 定子热更新 | 96 / 4 |
| 末态 q 轴电流 / 加权应力转矩 | +0.19473 A / +92.071 mN·m |
| 首个有效段切换为零向量后的电流差 / 磁链差 | 28.004 mA / 35.965 µWb |
| 同输入 C/Python 控制输出的最大绝对差 | 2.42×10⁻⁷ |
| 同一末态的粗中网格磁链相对差 / 转矩绝对差 | 0.1157% / 2.918 mN·m |
| 复算电路残差 / 最大热平衡残差 | 1.13×10⁻¹⁵ Wb / 1.03×10⁻¹² J |
| 主机计算时间 / 仿真窗口 | 327.3 s / 0.20 ms |

空载回算的磁链矢量相对差为 0.01154%，应力转矩差为 1.626 mN·m，
气隙该点的双分量最大差为 8.24 µT。独立施加原参考的正负相电流
`[0, ±4.330127, ∓4.330127] A` 后，应力转矩为 +1.988 / −1.989 N·m，
相对原 FEMM 结果的转矩差均低于 2.04 mN·m，两组磁链相对差均低于 0.0130%。
这是两个求解器在共同公开模型上的数值核对，暂缺这台电机的公开物理测量基准。
有槽前馈使用开路磁链基波和由正负电流斜率估算的 1.35 mH q 轴电感，
d 轴前馈暂取同一估值。PI 整定单独用初始场导数，d 轴约 1.129 mH。

四个联合运行均通过独立回算，包括电路、转速、转角、铜耗、热场余额和 PWM 延时。
热场更新用于验证铜耗和绕组电阻的传递。0.20 ms 有槽工况用于检查短时方向和供电因果链，
热稳态、宽温宽速、器件死区、损耗及硬件采样误差仍待对照。SIL 执行的是 PI C 内核，
坐标变换、前馈及调制在仿真宿主运行。实时执行预算需在目标控制器上测量。

Ruff 通过。既有测试环境为 456 通过、39 条可选测试跳过。场耦合的独立环境下，三个相关测试
通过。该环境使用的 motulator 0.25.0 与 12 条旧版 motulator 接口测试不兼容，
在本轮基线提交 `d6269f8` 逐条复查得到同一失败集合。
原 Python 开关级场耦合入口完整重跑，与上一版归档的采样电流及驻留段转矩逐点相同。
