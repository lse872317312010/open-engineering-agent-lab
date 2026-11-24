# SPMSM_001 轻载下的静态测角偏差边界

上轮在 40 mN·m 阻力矩下，零偏差通过，低读 0.03° 未通过降速。本轮固定真实起始角
0.28°、查表目标 −120 mN·m、1.00 A 指令限幅和同一 C PI。仅改变控制器的恒定
机械角读数偏差。真实转角仍由场电路与机械方程求解。模型与坐标系见 [扰动复验](p7-slotted-torque-disturbance.md)。

用上轮 0° 与低读 0.03° 两点的速度变化线性估算，零点约在低读 0.0152°。据此冻结
0.014° 和 0.016° 两个低读量，各计算一个原场步和一个半驻留场步。半步沿用原门极序列
生成规则、同一采样时钟和独立回放。按既有 30 mA 与 1 mN·m 指标检查采样电流和窗末
转矩差，同时检查两种场步的降速判定。区间由实算点给出，割线过零点供读图。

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
