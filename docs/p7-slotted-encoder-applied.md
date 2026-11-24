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

## 复现

将 `source.zip` 解压到 `model/` 和 `evidence/` 的同级目录。环境版本见
[带载反向](p7-slotted-reversal.md#本地复现)。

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
