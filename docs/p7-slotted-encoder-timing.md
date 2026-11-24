# SPMSM_001 测角低读时序复验

沿用真实起始角 0.28°、40 mN·m 阻力矩、−120 mN·m 查表目标和原 C PI。恒定低读的
降速分界在 0.014°–0.016°，见 [轻载测角边界](p7-slotted-encoder-margin.md)。
本轮固定每拍低读量的平均值，检验把较大的低读放在加载后早段或晚段是否改变窗末速度。

每拍开始用 `θ̂ₘ = θₘ + δ[k]` 生成读数。该拍控制和查表采用
`φ̂ₑ = φ₀ + 4θ̂ₘ`，真实角仍用于电磁、机械与电流验收。PWM 指令仍延迟一拍。
零偏差序列与恒定零偏差等效。两条时序在 0.35 ms 前都低读 0.015°。
加载后，早段大低读依次采用 0.027°、0.015°、0.003°，晚段大低读交换首尾。各持续三拍。
两组的平均、峰值、最小值及均方根低读相同。预计较早的低读会更明显减小累计制动效果。

| 控制拍起点 | 早段大低读 | 晚段大低读 |
|:---|---:|---:|
| 0.00–0.30 ms | 0.015° | 0.015° |
| 0.35–0.45 ms | 0.027° | 0.003° |
| 0.50–0.60 ms | 0.015° | 0.015° |
| 0.65–0.75 ms | 0.003° | 0.027° |

最后一个控制拍始于 0.75 ms，其控制输出在 0.80 ms 才到达门极。验收按固定观察窗内的
实际响应判定，独立回算核对加载前七拍和差异电压生效前的场步，以及各拍读数与查表指令。
首个差异指令在 0.40 ms 进入 PWM。两种场步的首次实际电压分叉均在约 0.403015 ms。
加载后九拍输入的低读均值均为 0.015°。按指令在窗内有非零作用时间的八拍输入统计，
早段与晚段的低读均值分别为 0.0165° 和 0.0135°。固定窗与一拍延迟属于本试验条件。

## 整步结果

| 时序 | 窗末工作 / 复核转矩 | 载后速度变化 | 三相峰值 | 电流跟踪 | 降速 |
|:---|---:|---:|---:|:---|:---|
| 早段大低读 | −73.699 / −70.723 mN·m | +0.4098 mrad/s | 0.7121 A | 1 拍，未达 | 未达 |
| 晚段大低读 | −69.554 / −66.569 mN·m | −0.4472 mrad/s | 0.7027 A | 3 拍，通过 | 通过 |

电流跟踪要求窗末至少连续 2 拍的 q 轴采样电流误差在 ±0.12 A 内。两组总转矩均反向，
工作与复核网格的结果也均达原容差。早段大低读组虽然在窗末取得更大的负转矩，加载后
电磁转矩积分对转速的贡献更大，为 +9.4144 mrad/s，晚段为 +8.5574 mrad/s。
阻力矩和阻尼分别贡献约 −9.0000 与 −0.0046 mrad/s，载后净速度变化相差 0.8570 mrad/s。

## 半驻留复核

| 时序 | 半步载后速度变化 | 采样 q 轴电流最大差 | 窗末转矩差 | 载后速度变化差 |
|:---|---:|---:|---:|---:|
| 早段大低读 | +0.4096 mrad/s | 0.203 µA | 0.113 µN·m | 0.220 µrad/s |
| 晚段大低读 | −0.4474 mrad/s | 0.215 µA | 0.119 µN·m | 0.234 µrad/s |

两种场步的电流、转矩、降速、指令限幅和网格判定均一致。每组七条控制记录和四条热记录
与对照组逐列相等，电压可能变化前的场记录在整步和半步下分别有 56 和 112 条，两组亦逐列相等。
四组的 q 轴指令峰值低于 0.919 A。结果适用于二维 SPMSM_001、理想开关、12 V 母线、
20 kHz 采样和 0.80 ms 窗口。下一次仿真可固定两个时序的末拍误差，核对窗内生效指令
也覆盖同一组低读量时的顺序效应。

## 复现

将 `source.zip` 解压到 `model/` 和 `evidence/` 的同级目录。依赖见
[带载反向](p7-slotted-reversal.md#本地复现)。
四组原始运行对应提交 `e5dde90`，每组的输入、求解器和 C 库摘要随包保留。

```bash
set -e
export OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/src"
mkdir -p outputs
python benchmarks/p7_slotted_encoder_timing.py evaluate --scan evidence/static-scan.json \
  --calibration evidence/calibration --runs evidence/runs --bundle model --point evidence/point \
  --web-output outputs/replay.js > outputs/report.json
```

使用同一份输入分别进行整步与半步计算。场循环的运行状态和降速验收由各自的报告记录。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
for case in early late; do
  python benchmarks/p7_slotted_encoder_timing.py prepare --scan evidence/static-scan.json \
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
