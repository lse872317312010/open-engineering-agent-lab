# SPMSM_001 轻载下的静态测角偏差边界

上轮在 40 mN·m 阻力矩下，零偏差通过，低读 0.03° 未通过降速。本轮固定真实起始角
0.28°、查表目标 −120 mN·m、1.00 A 指令限幅和同一 C PI。仅改变控制器的恒定
机械角读数偏差。真实转角仍由场电路与机械方程求解。模型与坐标系见 [扰动复验](p7-slotted-torque-disturbance.md)。

用上轮 0° 与低读 0.03° 两点的速度变化线性估算，零点约在低读 0.0152°。据此冻结
0.014° 和 0.016° 两个低读量，各计算一个原场步和一个半驻留场步。半步沿用原门极序列
生成规则、同一采样时钟和独立回放。按既有 30 mA 与 1 mN·m 指标检查采样电流和窗末
转矩差，同时检查两种场步的降速判定。区间由实算点给出，割线过零点供读图。

## 整步实算与速度收支

| 机械角低读量 | 窗末工作 / 复核转矩 | 载后速度变化 | 三相峰值 | 降速 |
|---:|---:|---:|---:|:---|
| 0°（存档） | −81.145 / −78.187 mN·m | −1.651 mrad/s | 0.7288 A | 通过 |
| 0.014° | −72.318 / −69.340 mN·m | −0.1255 mrad/s | 0.7090 A | 通过 |
| 0.016° | −71.035 / −68.053 mN·m | +0.0892 mrad/s | 0.7061 A | 未达 |
| 0.030°（存档） | −62.158 / −59.156 mN·m | +1.613 mrad/s | 0.6862 A | 未达 |

两个新端点均通过电流与窗末转矩验收。低读从 0.014° 增至 0.016° 时，载后电磁转矩积分
贡献从 +8.879 升至 +9.094 mrad/s。阻力矩贡献均为 −9.000 mrad/s，阻尼贡献约
−0.0046 mrad/s。三个分量的和与速度记录由独立脚本核对。

## 半驻留复核

| 机械角低读量 | 半步载后速度变化 | 采样 q 轴电流最大差 | 窗末转矩差 | 载后速度变化差 |
|---:|---:|---:|---:|---:|
| 0.014° | −0.1257 mrad/s | 0.209 µA | 0.116 µN·m | 0.228 µrad/s |
| 0.016° | +0.0890 mrad/s | 0.208 µA | 0.115 µN·m | 0.226 µrad/s |

整步与半步的电流、转矩、降速和网格验收判定均一致。四个新算例的 q 轴指令幅值峰值
小于 0.901 A，实际三相峰值小于 0.710 A。对应固定 40 mN·m 阻力矩与 −120 mN·m
查表目标，实算两点将过零区间夹在 0.014°–0.016°。局部割线的零点估计为 0.01517°，
每增加 0.001° 低读对应的载后速度变化增加约 0.1073 mrad/s。

此区间适用于所述二维模型、20 kHz 采样、恒定读数偏差和 0.80 ms 离线工况。
后续边界验证可扫不同阻力矩并注入按时间变化的角度误差，以核对当前临界附近的降速判定。

## 复现

将复现包的 `source.zip` 解压到 `model/` 和 `evidence/` 所在目录。环境版本见
[带载反向](p7-slotted-reversal.md#本地复现)。

```bash
set -e
export OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/src"
mkdir -p outputs
python benchmarks/p7_slotted_encoder_margin.py evaluate --scan evidence/static-scan.json \
  --calibration evidence/calibration --disturbance evidence/disturbance --runs evidence/runs \
  --bundle model --point evidence/point --web-output outputs/replay.js > outputs/report.json
```

复跑时可用 `prepare --case low` 和 `prepare --case high` 从同一扫描冻结输入。
整步和半步使用同一份输入 JSON。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
for case in low high; do
  python benchmarks/p7_slotted_encoder_margin.py prepare --scan evidence/static-scan.json \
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

场循环的退出状态记录场解与基本指标，加载后速度是否下降由独立报告判定。
