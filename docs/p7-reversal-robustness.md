# 固定 C PI 的温度与反电势误差对照

## 冻结工况

取上一轮二维无槽电机的 6,000 rad/s 通过组输入和 C PI 复算参数。母线 12 V，初速 48 rad/s，
60 kHz 载波、20 kHz 控制和一个完整采样的命令延迟。保留 1.60 ms 记录窗、
0.40 ms 发出的 −0.35 A 反向指令与 0.45 ms 的 3 mN·m 负载阶跃。

四个新工况由 25 °C、95 °C 绕组初温与 −3%、+3% 的永磁磁链估计偏差组成。
估计偏差同时作用于初始 PWM 预置和 C PI 的前馈。电磁模型真实材料、控制采样与
载波时钟采用上轮输入。回路铜阻按既有温度反馈模型演变
`R(T)=0.3·[1+0.00393·(T−25)] Ω`。PI 积分增益的整定电阻保持在
65 °C 通过组的 0.34716 Ω，实际控制增益逐项和该组比较。解析基准为
25 °C、95 °C 的初值 0.30000 Ω、0.38253 Ω，固定 `Ki=2082.96 V/(A·s)`。
场解切线仍负责非线性步进和比例增益计算，实际比例增益须与基准一致。

## 判据

沿用首拍 q 轴驻留端点峰值 ≤0.20 A、首拍采样幅值 ≤0.05 A、全窗三相峰值
≤0.60 A、正向和反向采样过冲均 ≤0.05 A。新增反向整定时间 ≤0.35 ms，
以进入 ±0.05 A 并在剩余控制采样点保持为准。验收时区分全窗采样与拍内峰值，
从原始开关轨迹回算相电流和命令延迟，独立检查场电路、热平衡和机械量。

结论覆盖四个实际复跑的离线组合。磁体温度特性、角度或测速误差、不同负载与
更长运行时间需要独立数据。

开工后观察到 25 °C、−3% 组合的首拍采样最接近 50 mA 限值，因此用相同输入和二分场步长
复跑首个 50 µs。对照两次的首拍峰值、末值和判定，四工况及通过指标保持冻结。

## 高温复核组

在首轮 95 °C、+3% 运行的 0.75 ms 采样点，(i_q) 约 −0.2973 A，已超过
反向后 0.35 ms 的对应误差带。四个固定增益组合保持原规则继续运行并分别结算。
另在同一 95 °C、+3% 工况复算一组，只将积分增益使用的电阻改为 95 °C 初始相电阻。
保持比例增益、开关与转矩负载、物理铜阻和估计偏差，使用相同的 1.60 ms 窗口、
同一门槛。复核时检查实际 C PI 字典只有 `Ki` 两项改变。

## 负偏差补测与场步长核对

将正偏差组使用的 `Ki = 6000·R(95 °C)` 原样用于 95 °C、−3% 组。事先冻结相同的
1.60 ms 窗口、输入、场网格及验收门槛。检验积分增益调整能否缩短反向整定，
同时保留首拍、过冲和全窗三相峰值余量。`Ki` 在运行起点计算，整窗使用同一个值。

固定 Ki 的负偏差组在截止点仅超出 0.24 mA。为量化时间离散的影响，两种 Ki 都用
同一组负偏差输入完整重跑，每个 PWM 驻留段从一个场步细分为两个，控制和热更新
仍按原采样时钟进行。逐个控制采样比较两种步长的 q 轴电流，同时记录截止点误差、
反向整定和峰值。该对照量化场步时间分辨率的影响，磁网格和电磁参数的误差需要独立验证。

## 四工况仿真结果

| 初温 / 估计偏差 | 首拍 q 轴峰值 / 末值 | 全窗三相峰值 | 正向 / 反向过冲 | 截止采样误差 | 反向整定 | 验收 |
|---|---:|---:|---:|---:|---:|---|
| 25 °C / −3% | 176.64 / −48.85 mA | 0.58370 A | 11.28 / 36.07 mA | 19.02 mA | 0.20 ms | 通过 |
| 25 °C / +3% | 187.58 / +47.67 mA | 0.59703 A | 26.81 / 32.84 mA | 17.05 mA | 0.20 ms | 通过 |
| 95 °C / −3% | 174.11 / −46.47 mA | 0.53366 A | 0.00 / 0.88 mA | 50.24 mA | 0.40 ms | 整定时间超限 |
| 95 °C / +3% | 185.27 / +44.43 mA | 0.55223 A | 0.00 / 0.86 mA | 52.69 mA | 0.40 ms | 整定时间超限 |

截止采样点在 `t = 0.75 ms`，控制采样间隔为 50 µs。95 °C、−3% 的截止点超出误差带
0.24 mA。25 °C、+3% 的全窗三相峰值距 0.60 A 限值 2.97 mA。这两项余量来自
每个 PWM 驻留段一个场步的仿真。25 °C、−3% 组的首拍末值距 50 mA 限值 1.15 mA，
首拍场步二分后得到 −48.546 mA 和 176.329 mA 峰值，首拍判定一致。复核包含 165 次
XFEMM 求解，两个末值相差 0.307 mA。

## 热态 Ki 的两组结果

使用 0.38253 Ω 初始相电阻将 d、q 两轴的 `Ki` 从 2082.96 提高到 2295.18 V/(A·s)。
两种估计偏差下整定均从 0.40 ms 缩短到 0.25 ms，首拍电流与各自的固定 Ki 结果一致。

| 估计偏差 | 截止误差，固定 / 热态 Ki | 三相峰值，固定 / 热态 Ki | 热态 Ki 正向 / 反向过冲 | 热态 Ki 验收 |
|---|---:|---:|---:|---|
| −3% | 50.24 / 29.07 mA | 0.53366 / 0.55234 A | 0.00 / 1.03 mA | 通过 |
| +3% | 52.69 / 30.28 mA | 0.55223 / 0.56872 A | 0.00 / 1.56 mA | 通过 |

## 95 °C、−3% 的场步长复核结果

| 整定方式 | 截止误差，原步长 / 半步长 | 反向整定，原步长 / 半步长 | 半步长三相峰值 | 全窗最大采样差 | 半步长验收 |
|---|---:|---:|---:|---:|---|
| 固定 Ki | 50.24 / 50.45 mA | 0.40 / 0.40 ms | 0.53466 A | 3.172 mA（0.85 ms） | 整定时间超限 |
| 热态 Ki | 29.07 / 30.09 mA | 0.25 / 0.25 ms | 0.55471 A | 5.132 mA（0.30 ms） | 通过 |

两种场步长得到一致的整定时间和验收判定。半步长下，热态 Ki 在截止采样点留出 19.91 mA
误差带余量。每组场步由 608 增至 1216，半步长工作网格的 XFEMM 调用分别为 4800 和 4885 次，
约为各自原步长的 2.3 倍。
截止点及其后所有采样的最大误差与全窗整定时间分别回算，结果与同一 0.35 ms 判据一致。

完整仿真各有 32 个控制采样、608 个 PWM 驻留段和 8 次热反馈。证据包保留原始控制、
开关与温度 CSV、C 编译参数、电磁输入、场解日志和源码哈希。95 °C、+3% 的两种 Ki
方案及 −3% 热态 Ki 的半步长组附有 XFEMM 末态解，可配合对应 `.fem` 文件查看。

## 复现

沿用 [C SIL 与 XFEMM 环境](p7-live-field-sil.md#复现方式)。
下列命令使用上一轮 6,000 rad/s 证据目录作为名义组。网页证据包内有该目录。
将证据包内的 `source.zip` 解压到与 `evidence/` 同级，以下命令从解压根目录运行。
每个试验使用新输出子目录。

```bash
study=outputs/p7-robustness
nominal=evidence/nominal
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
python benchmarks/p7_reversal_robustness.py prepare "$study" --nominal "$nominal"
for name in 25c-minus3 25c-plus3 95c-minus3 95c-plus3; do
  python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
    --protocol "$study/inputs/$name.json" --controller c-f32 --startup back-emf \
    --output "$study/$name"
done
python benchmarks/p7_reversal_robustness.py prepare-hot "$study" --nominal "$nominal"
for name in 95c-minus3-ki-recheck 95c-plus3-ki-recheck; do
  python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
    --protocol "$study/inputs/$name.json" --controller c-f32 --startup back-emf \
    --output "$study/$name"
done
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --field-substeps 2 \
  --protocol "$study/inputs/95c-minus3.json" --controller c-f32 --startup back-emf \
  --output "$study/95c-minus3-fixed-half-step"
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --field-substeps 2 \
  --protocol "$study/inputs/95c-minus3-ki-recheck.json" --controller c-f32 --startup back-emf \
  --output "$study/95c-minus3-ki-half-step"
python benchmarks/p7_reversal_robustness.py refine-start "$study" --nominal "$nominal" --xfemm "$solver"
python benchmarks/p7_reversal_robustness.py evaluate "$study" --nominal "$nominal" --web-output "$study/data.js"
```

证据包也能从既有 CSV 独立重算验收，无需再次调用场求解器。

```bash
python benchmarks/p7_reversal_robustness.py evaluate evidence \
  --nominal evidence/nominal --web-output data.js
```
