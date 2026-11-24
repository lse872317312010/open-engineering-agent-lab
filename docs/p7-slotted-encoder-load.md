# SPMSM_001 测角时序与降速负载边界

沿用 [窗内同低读量试验](p7-slotted-encoder-applied.md)。初始真实角为 0.28°，母线为 12 V，
控制频率为 20 kHz，查表目标为 −120 mN·m。固定两条误差时序和 C PI，只改变 0.35 ms 之后
的恒定阻力矩。用 0.80 ms 窗末相对加载时的转速变化判断降速，同时保留电流和总验收判定。

## 筛选与独立确认

机械方程为 `J dω/dt = Tₑ − Tₗ − bω`。在 40 mN·m 存档点冻结电磁转矩和阻尼积分，
估计负载变化 `ΔTₗ` 对载后速度变化的影响为 `−ΔTₗ(tₑₙd − tₗ)/J`。载后窗长为 0.45 ms，
惯量为 0.002 kg·m²，故每增加 1 mN·m 阻力矩，筛选值降低 0.225 mrad/s。筛选只用来冻结
估计过零点两侧的整 mN·m 工况。随后每个新点从相同初始化重新运行 XFEMM、电路、开关、
C 控制、机械和热反馈闭环。预计早段大低读需要较大的外加阻力矩，才能在固定窗内净降速。

所有载荷值表示外加阻力矩。过零区间取同一时序速度一正一负的原生点。区间内的割线过零值
用来读图，电流跟踪和转矩验收继续沿用已有阈值。

## 实算与验收

| 低读安排 | 外加阻力矩 | 筛选 / 实算速度变化 | 连续合格拍 | 降速 | 总验收 |
|:---|---:|---:|---:|:---|:---|
| 大低读在早段 | 40 mN·m（存档） | +0.3134 / +0.3134 mrad/s | 1 | 未达 | 未达 |
| 大低读在早段 | 41 mN·m | +0.0884 / +0.0886 mrad/s | 1 | 未达 | 未达 |
| 大低读在早段 | 42 mN·m | −0.1366 / −0.1363 mrad/s | 1 | 通过 | 未达 |
| 大低读在晚段 | 38 mN·m | +0.0973 / +0.1018 mrad/s | 2 | 未达 | 未达 |
| 大低读在晚段 | 39 mN·m | −0.1277 / −0.1279 mrad/s | 2 | 通过 | 通过 |
| 大低读在晚段 | 40 mN·m（存档） | −0.3527 / −0.3527 mrad/s | 2 | 通过 | 通过 |

早段大低读的降速切换区间为 41–42 mN·m，晚段大低读为 38–39 mN·m。实算点的局部
割线给出 41.3938 和 38.4433 mN·m，约相差 2.95 mN·m。按两个夹逼区间计算，边界间隔
在 2–4 mN·m。四个新点的最大筛选误差为 4.536 µrad/s，出现在晚段组 38 mN·m。

实算在 42 mN·m 给出了早段组的机械净降速，电流跟踪仍为 1 拍，低于窗末连续 2 拍的要求。
六个工况的转矩均反向，窗末网格复核均通过。加载前的 7 条控制、49 条开关场和 3 条热记录
逐列一致。四个新负载点使用每门极驻留一场步并保留窗末双网格快照；40 mN·m 的半步证据
见前次试验。结论限于本轮模型、误差时序、加载时刻与观察窗，后续可改变加载相位复核区间。

## 复现

将 `source.zip` 解压到 `model/` 和 `evidence/` 的同级目录。依赖与求解器构建见
[带载反向](p7-slotted-reversal.md#本地复现)。本轮新增四个工况对应源码提交 `3c4f44c`。
两个 40 mN·m 点和筛选用报告来自 [窗内同低读量试验](p7-slotted-encoder-applied.md)。

```bash
set -e
export OPENBLAS_NUM_THREADS=1 PYTHONPATH="$PWD/src"
mkdir -p outputs
python benchmarks/p7_slotted_encoder_load.py prepare --scan evidence/static-scan.json \
  --anchor-report evidence/anchor-report.json --output outputs/input
cmp outputs/input/plan.json evidence/screening-plan.json
python benchmarks/p7_slotted_encoder_load.py evaluate --scan evidence/static-scan.json \
  --anchor-report evidence/anchor-report.json --plan evidence/screening-plan.json \
  --calibration evidence/calibration --anchors evidence/anchors --runs evidence/runs \
  --bundle model --point evidence/point --web-output outputs/replay.js > outputs/report.json
```

重新运行四个负载点时采用原场步，验收脚本另行判定载后降速与电流跟踪。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
for case in late-38 late-39 early-41 early-42; do
  result="outputs/$case"
  if ! python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
    --protocol "outputs/input/$case.json" --output "$result" --controller c-f32 \
    --startup back-emf --field-substeps 1; then
    test -s "$result/summary.json" && test ! -e "$result/failure.json" || exit 1
  fi
done
```
