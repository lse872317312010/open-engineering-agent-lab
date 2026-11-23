# 开放两极 PMSM 的开关逆变器与多物理场离线联合仿真

## 基准和方程

采用 MIT 许可的 [两极无槽基准](p7-femm-motor-contract.md)，几何由
[p7_slotless_model.py](../benchmarks/p7_slotless_model.py) 生成。截面内的磁体、空气、三个绕组相组和线性背铁以二维平面模型表示，轴向长度 40 mm。极对数为 1，电角和机械角一致。ABC 相电流满足三线制零和约束，使用幅值不变的 Clarke/Park 变换。

固定上桥臂逻辑 `g∈{0,1}³` 的驻留段以 `Clarke(Vdc·g)` 施加电压。段首尾的磁链和转矩由 XFEMM 求解，以端点梯形公式闭合下列方程。

- 电路 `ψ₁−ψ₀ = Δt·[vαβ − R(T)·(i₀+i₁)/2]`，单位为 Wb。
- 转子 `J(ω₁−ω₀) = Δt·[(τ₀+τ₁)/2 − τL − B(ω₀+ω₁)/2]`，单位为 N·m·s。
- 位置 `θ₁ = θ₀ + Δt·(ω₀+ω₁)/2`，单位为 rad。
- 热传导使用同一剖面的绕组和背铁有限元网格。各相热源由 `∫R(T)i² dt` 给出，外圆边界向 25 °C 环境对流，内圆绝热。铜阻根据三相绕组体积平均温度在热步边界更新。

常磁链梯度、常转矩与负载时，电路和转子方程分别退化为具有独立闭式解的 RL 梯形步和一阶机械梯形步。在
[test_p7_live_coupling.py](../tests/test_p7_live_coupling.py) 中独立计算这两个极限。

## 输入、反馈和产物

```mermaid
flowchart LR
    Ref["转速与初始转角<br/>电流参考、负载、初始温度"] --> Control["20 kHz 数字电流环<br/>Clarke/Park、PI、SVPWM"]
    Control -->|"三相占空比及一拍延迟"| Bridge["两电平逆变器<br/>motulator 载波比较"]
    Bridge -->|"门极逻辑、驻留时间和端电压"| Circuit["磁链电路与转子惯量<br/>按开关驻留段同步"]
    Circuit <-->|"三相电流、转角 / 磁链、应力转矩"| Field["XFEMM 二维场求解"]
    Circuit -->|"采样电流、转角、转速"| Control
    Field -->|"反馈磁链用于反电势前馈"| Control
    Circuit -->|"分相铜耗积分"| Heat["5 kHz 定子热有限元<br/>scikit-fem"]
    Heat -->|"绕组平均温度 → 相电阻"| Circuit
    Field --> Output[".fem / .ans、控制与开关 CSV、热场 NPZ"]
    Heat --> Output
```

载波比较使用 12 位量化、中心对齐、每个 PWM 周期更新一次。motulator 在每个半载波更新延时队列，
因此配置的一个控制样本延时对应两个半周期。合并相邻同门极状态的区间，在每个实际门极变化处保留边界。
每个驻留段解耦合方程时，多次用试探电流和角度调用 XFEMM 的原生网格生成和磁静态有限元命令。
初始两次电流扰动提取局部磁链梯度，用于控制器整定和非线性残差预处理。
最终的电路残差、磁链和转矩均取自该段的 XFEMM 求解。

热步每四个控制周期推进，上一热窗的 (R(T)) 在本热窗内保持。
段内电流按两端插值，积分平方得到各相焦耳热。铜区导热率 1.5 W/(m·K)，体积热容 2.5 MJ/(m³·K)。
背铁分别取 25 W/(m·K) 和 3.5 MJ/(m³·K)。外圆换热系数取 20 W/(m²·K)。
铜温度系数取 0.00393/K，相电阻在 25 °C 取 0.3 Ω，三个相温度按绕组体积加权后提供共同的相电阻。
这些热边界和均质化材料属于算例假设。

## 复现

Linux 需要 C/C++ 工具链、CMake 和 Python 3.12。下列命令从仓库根目录运行，把 XFEMM 放在相邻目录。
XFEMM 项目许可为 GPL-3.0-or-later，Triangle、Lua 等组件沿用各自的许可。证据包含输入和场结果，
求解器由用户单独构建。[XFEMM 固定版本与许可](https://github.com/crobarcro/xfemm/blob/1dba5a3133ad1619d6c767edd7f6aa52a6d7a085/LICENSING.md)

```bash
git clone https://github.com/crobarcro/xfemm.git ../xfemm-p7
git -C ../xfemm-p7 checkout 1dba5a3133ad1619d6c767edd7f6aa52a6d7a085
cmake -S ../xfemm-p7/cfemm -B ../xfemm-p7-build -DCMAKE_BUILD_TYPE=Release
cmake --build ../xfemm-p7-build --target femmcli-bin -j 4
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"

python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e . numpy==2.2.6 scipy==1.15.3 scikit-fem==11.0.0 motulator==0.25.0
```

1. **独立做一次电磁仿真。** 下例施加 (i_q=+0.5,\mathrm{A})，转角为 0°。改三个相电流、角度或网格大小即可做自己的工作点。以 `motor.fem` 开始改场模型也可以，用 `trial.ans` 检查已求解的场。

   ```bash
   python benchmarks/p7_live_xfemm.py --xfemm "$solver" --output outputs/field-q-positive \
     --angle-deg 0 --current-abc 0 0.4330127019 -0.4330127019
   ```

2. **让控制器和逆变器驱动同一个场模型。** 复制并编辑 [固定工况](../benchmarks/p7-live-field-loop.json)，可以改变母线电压、初始角、初始转速、q 轴电流指令、负载、初温和时钟。用 `--protocol 路径` 载入自定义工况。控制接口使用现有的 [current_control.py](../src/oeal/current_control.py)。

   ```bash
   python benchmarks/p7_live_field_loop.py --xfemm "$solver" --output outputs/live-field
   ```

3. **复查步长和耦合。** 下例将每个开关驻留段分成两段求场，采样周期与控制参数保持相同，重新生成整条闭环轨迹。独立校验器从三路日志重算电路、机械、铜耗和热边界收支，并验证热反馈在下一热窗启用。

   ```bash
   python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
     --output outputs/live-field-half --field-substeps 2
   python benchmarks/check_p7_live_field_loop.py outputs/live-field outputs/live-field-half
   ```

每次运行使用新目录。保留 `input.json`、`provenance.json`、三种 CSV、`summary.json`、
`voltage-replay.json`、`thermal-fields.npz` 和首末态的源模型、场解与 Lua 输入。
末态细网格复算用独立目录。中途失败会保留已写入的轨迹、`failure.json` 和最后的求解器日志。
独立场样例只需 NumPy 和项目代码。闭环还复用了 motulator 0.25.0（MIT）、SciPy 1.15.3 与 scikit-fem 11.0.0（BSD）。

## 验收方式

电压回放在首个有效电压段采用同一初态、相电阻、负载和段长，分别施加实际向量和零向量，检查末态
电流差至少 0.1 mA，磁链差至少 10 nWb。每个场步的电路残差上限为 0.2 nWb，
转速离散残差上限为 0.3 µrad/s。热窗能量余额上限为 10 nJ。
末态同一电流和角度以 1.0 mm 与 0.5 mm 网格复算，三相总磁链相对差上限为 0.2%，转矩绝对差上限为 0.98 mN·m。
驻留段减半对照以对齐的控制采样比较，电流最大差上限为 0.03 A，终态转矩差上限为 1 mN·m。

## 物理适用范围

此工况为原创公开模型的离线闭环。开关驻留段使用二维磁静态求解；圆柱转子通过旋转磁化方向表示。
磁体、定子和绕组的面内材料采用固定线性模型。理想逆变器计算端电压与互补开关状态，损耗只覆盖绕组焦耳热。
0.8 ms 的反转涵盖采样延时、PWM 纹波和机械反馈，温度设置展示了热窗之间的电阻传递。
对实际控制器的验证还需要已知材料曲线和绕组的有槽电机、足够长的热工况以及同条件的实测或商用瞬态场对照。
将实际控制 C 代码编入 SIL 后，可在同一工况复核控制放行指标。

## 实测算例结果（2026-11-23）

运行源版本 `6efb20a`。12 V 母线，电流环 16 拍，转子初速 12 rad/s，定子初温 65 °C，
在 0.10 ms 施加 +0.45 A 的 q 轴参考，0.40 ms 施加 3 mN·m 负载，0.50 ms 改为 −0.35 A。

| 核对项 | 结果 |
|---|---:|
| 独立场解，转角 0°、(i_q=+0.5) A | 加权应力转矩 +19.508 mN·m |
| 主运行开关驻留段 / 原生场求解 / 热更新 | 106 / 429 / 4 |
| 主运行 q 轴最大采样值 / 末值 | +0.432 A / −0.181 A |
| 最大拍内 q 轴峰峰值 | 0.463 A |
| 电磁转矩峰值 / 末值 | +24.031 mN·m / −7.092 mN·m |
| 首个有效段改为零电压后的电流与磁链差 | 0.18959 A / 5.9325 µWb |
| 同一末态磁链的网格相对差 / 转矩绝对差 | 0.00159% / 0.0332 mN·m |
| 半步长最大采样 (i_q) 差 / 末态转矩差 | 5.795 mA / 0.0678 mN·m |
| 主运行最大电路残差 / 热能量余额 | (1.36×10^{-15}) Wb / (5.89×10^{-13}) J |
| 主运行 / 半步长运行主机耗时 | 102.4 s / 198.2 s |

主运行从 0.34716 Ω 开始，结尾为 0.34716000047 Ω，短时热变化仅用于验证通路。
零电压首拍的反电势使 (i_q) 降至 −0.391 A，减半步长得到 −0.385 A。
在 0.8 ms 终止时，q 轴电流仍距反向目标 0.169 A。验收覆盖闭环接通、方向响应和离散敏感性。
将带速接管作为单独工况，可用相同模型评估前馈预置、采样相位和允许电流峰值。
实际控制器需要角度采样和磁链估计接口，当前运行将仿真状态和有限元磁链直接供给控制器。

两个运行均通过独立日志回算。用失败退出的外部程序替代 XFEMM 时，运行返回非零并留下失败记录和最后的求解日志。
Ruff 检查通过，仓库测试为 456 通过、38 条可选依赖用例跳过。
