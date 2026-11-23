# 固定 C PI 的温度与反电势误差对照

## 冻结工况

取上一轮 6,000 rad/s 通过组的输入和 C PI 复算参数。母线 12 V，初速 48 rad/s，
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

## 复现

沿用 [C SIL 与 XFEMM 环境](p7-live-field-sil.md#复现方式)。
下列命令使用上一轮 6,000 rad/s 证据目录作为名义组。网页证据包内有该目录。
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
python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
  --protocol "$study/inputs/95c-plus3-ki-recheck.json" --controller c-f32 --startup back-emf \
  --output "$study/95c-plus3-ki-recheck"
python benchmarks/p7_reversal_robustness.py refine-start "$study" --nominal "$nominal" --xfemm "$solver"
python benchmarks/p7_reversal_robustness.py evaluate "$study" --nominal "$nominal" --web-output "$study/data.js"
```
