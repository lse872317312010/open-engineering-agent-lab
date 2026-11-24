# SPMSM_001 窗内同低读量的时序复验

沿用 [上一轮时序试验](p7-slotted-encoder-timing.md) 的公开电机 SPMSM_001、0.28° 真实起始角、
40 mN·m 阻力矩、−120 mN·m 查表目标以及原 C PI。20 kHz 的指令经过一拍 PWM 延迟才作用于
门极。上一轮加载后九拍输入的低读量相同，窗内生效的八条指令对应的低读量分布存在差异。
本轮固定第九拍为 0.015°，以检验窗内生效的低读量分布一致时，误差顺序是否仍影响制动。

| 控制拍起点 | 到达 PWM 的时刻 | 早段大低读 | 晚段大低读 |
|:---|:---|---:|---:|
| 0.00–0.30 ms | 0.05–0.35 ms | 0.015° | 0.015° |
| 0.35–0.45 ms | 0.40–0.50 ms | 0.027° | 0.003° |
| 0.50–0.55 ms | 0.55–0.60 ms | 0.015° | 0.015° |
| 0.60–0.70 ms | 0.65–0.75 ms | 0.003° | 0.027° |
| 0.75 ms | 0.80 ms | 0.015° | 0.015° |

加载后八条在观察窗内生效的指令各对应三拍 0.027°、两拍 0.015° 和三拍 0.003° 低读。
九拍输入和八拍生效指令对应的平均低读都为 0.015°。加载时刻、场网格、电流限幅和验收阈值固定。
预计早段大低读仍会减小载后累计制动效果。转矩积分、窗末速度和电流跟踪分别核对。

## 整步结果

| 低读安排 | 窗末工作 / 复核转矩 | 载后速度变化 | 三相峰值 | 电流跟踪 | 降速 |
|:---|---:|---:|---:|:---|:---|
| 大低读在早段 | −74.998 / −72.025 mN·m | +0.3134 mrad/s | 0.7151 A | 1 拍，未达 | 未达 |
| 大低读在晚段 | −68.305 / −65.317 mN·m | −0.3527 mrad/s | 0.6999 A | 2 拍，通过 | 通过 |

降速依据为窗末转速低于加载时转速。独立回算按原电流跟踪验收，要求窗末至少连续两拍的
q 轴采样电流误差在 ±0.12 A 内。两组总转矩都反向，工作和复核网格均达原容差。

前 56 条整步场记录逐列一致，加载时刻的不同 q 轴指令首次使实际 αβ 电压轨迹在
0.403015 ms 分开。对照两组载后电磁转矩的时间积分，换算成转速贡献分别为 +9.3180 与
+8.6519 mrad/s。两组阻力矩和阻尼贡献分别约为 −9.0000 与 −0.0046 mrad/s。
0.65 ms 时载后速度差已达 0.7304 mrad/s，最终收窄至 0.6661 mrad/s。上一轮窗末差值为
0.8570 mrad/s。逐列对照上一轮同名工况，两次试验的前 12 条控制记录相同。调整后首条
不同指令在 0.65 ms 进入 PWM，此前的 91 条整步场记录与 182 条半步场记录均相同。

## 半驻留场步复核

| 低读安排 | 半步载后速度变化 | 最大采样 q 轴差 | 窗末转矩差 | 载后速度变化差 |
|:---|---:|---:|---:|---:|
| 大低读在早段 | +0.3132 mrad/s | 0.203 µA | 0.113 µN·m | 0.220 µrad/s |
| 大低读在晚段 | −0.3530 mrad/s | 0.215 µA | 0.119 µN·m | 0.235 µrad/s |

半步和整步的电流、转矩、降速、参考限幅及网格判定一致。四组 q 轴指令峰值在 0.909 A 内，
各组载后速度与独立转矩积分的差小于 9 × 10⁻¹² rad/s。两条时序在 PWM 首次可能变化前，
各有 7 条控制、4 条热和 112 条半步场记录逐列一致。

结论适用于二维场模型、理想开关、12 V 母线、20 kHz 采样和 0.80 ms 固定窗。后续可在相同
低读分布下扫描误差相对加载的相位与负载大小，再检验时序敏感性及可用降速裕量。

## 复现

将 `source.zip` 解压到 `model/` 和 `evidence/` 的同级目录。环境版本见
[带载反向](p7-slotted-reversal.md#本地复现)。
四组原始运行对应提交 `2da5e0c`。复现包包含同一开源模型、冻结输入、原 C PI 的构建记录、
求解器摘要与逐拍日志。

```bash
set -e
export OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/src"
mkdir -p outputs
python benchmarks/p7_slotted_encoder_timing.py evaluate --match-applied --scan evidence/static-scan.json \
  --calibration evidence/calibration --runs evidence/runs --bundle model --point evidence/point \
  --web-output outputs/replay.js > outputs/report.json
```

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
for case in early late; do
  python benchmarks/p7_slotted_encoder_timing.py prepare --match-applied --scan evidence/static-scan.json \
    --case "$case" --output "outputs/$case.json"
  for steps in 1 2; do
    result="outputs/$case-$steps"
    if ! python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
      --protocol "outputs/$case.json" --output "$result" --controller c-f32 \
      --startup back-emf --field-substeps "$steps"; then
      test -s "$result/summary.json" && test ! -e "$result/failure.json" || exit 1
    fi
  done
done
```
