# SPMSM_001 转角偏差与轻载复验

在原 0.28°、0.80 ms 带载反向工况上检查转角偏差与较小阻力矩如何改变降速余量。
标称查表转矩目标 −0.12 N·m，12 V 母线、20 kHz 控制、q 轴指令限幅 1.00 A、原 C PI
与双网格场模型沿用 [反向转矩查表控制](p7-slotted-torque-control.md)。

## 扰动和冻结输入

令机械转角读数为 `θ̂ₘ = θₘ + δ`。控制器的电角为 `φ̂ₑ = φ₀ + 4θ̂ₘ`。
同一读数用于反向查表、Park 测量、逆 Park 调制与初始反电势预置。
真实转角用于场求解、转子方程和物理 dq 验收，零位标定与 C PI 增益沿用原工况。
`control.csv` 的拍首 dq 来自控制器坐标系，拍末 q 为真实转子坐标系。
`sensor-angle.csv` 留存每拍真实转角、读数和估计电角。

0.03° 负偏差对应 −0.12° 电角。把固定相电流从真实转子坐标系转入估计坐标系时，
其 dq 向量额外旋转 `−4δ`。对转子方程，若电磁转矩轨迹与阻尼反馈相同，把 0.35 ms
后的阻力矩由 50 降到 40 mN·m，对窗末转速变化的直接贡献为 +2.25 mrad/s
（`10 mN·m × 0.45 ms / 0.002 kg·m²`）。原闭环的加载后速度变化为 −3.900 mrad/s，
据此选取小幅降载和转角低估，分别测试单独与叠加效果。

| 工况 | 机械转角偏差 | 阻力矩 | 查表目标 |
|:---|---:|---:|---:|
| 标称存档 | 0° | 50 mN·m | −120 mN·m |
| 转角低估 | −0.03° | 50 mN·m | −120 mN·m |
| 轻载 | 0° | 40 mN·m | −120 mN·m |
| 叠加 | −0.03° | 40 mN·m | −120 mN·m |
| 叠加并增加反向目标 | −0.03° | 40 mN·m | −140 mN·m |

第五组作为事先冻结的余量试验。目标额外增加 20 mN·m，约对应 0.05 A 指令，
与原查表在 −0.03° 偏差下的局部减量同级。所有工况的验收沿用连续两拍 ±0.12 A 电流带、
≤1.00 A 三相峰值、窗末低于 −40 mN·m 以及加载后窗末降速。电流指令边界保持 1.00 A。

## 实算结果

| 工况 | 窗末总转矩 工作 / 复核 | 加载后转速变化 | q 指令幅值峰值 | 三相峰值 | 铜耗 | 结论 |
|:---|---:|---:|---:|---:|---:|:---|
| 标称 | −81.175 / −78.217 mN·m | −3.900 mrad/s | 0.9234 A | 0.7288 A | 93.00 µJ | 通过 |
| 转角低估 | −62.189 / −59.187 mN·m | −0.636 mrad/s | 0.8734 A | 0.6862 A | 83.48 µJ | 通过 |
| 轻载 | −81.145 / −78.187 mN·m | −1.651 mrad/s | 0.9234 A | 0.7288 A | 93.01 µJ | 通过 |
| 叠加 | −62.158 / −59.156 mN·m | +1.613 mrad/s | 0.8735 A | 0.6862 A | 83.48 µJ | 降速未达 |
| 叠加并增加反向目标 | −81.175 / −78.217 mN·m | −1.649 mrad/s | 0.9236 A | 0.7281 A | 93.00 µJ | 通过 |

五组的电流、转矩方向与末态双网格均通过，查表和电压没有触及限幅。两对只改变负载的工况各有
7 个控制拍、49 条场记录和 3 个热窗在加载前逐项一致。叠加与加大目标的两个工况在新占空比
进入门极前共用 5 个控制拍、42 条场记录和 3 个热窗。

转角低估单独使载后转速变化增加 3.264 mrad/s，轻载单独增加 2.249 mrad/s。将两个变化
叠到标称值得到 +1.613 mrad/s，与组合实算相符。组合工况的电磁转矩积分贡献 +10.618 mrad/s，
轻负载贡献 −9.000 mrad/s，黏性阻尼贡献 −0.0046 mrad/s。把目标改到 −140 mN·m 后，
电磁项降为 +7.356 mrad/s，组合重新达到窗末降速，铜耗增加约 9.52 µJ（11.4%）。

这是二维离线模型在恒定偏差和这一短时窗口的结果。后续可将载荷和角度偏差作分段扫描，
并在降速临界点复核半驻留场步与随时间变化的角度读数。

## 复现

依赖和模型版本沿用 [带载反向](p7-slotted-reversal.md#本地复现)。将复现包内的 `source.zip`
解压到 `evidence/` 和 `model/` 所在目录。可从归档轨迹直接重建验收与网页数据。

```bash
set -e
export OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD/src"
mkdir -p outputs
python benchmarks/p7_slotted_torque_disturbance_report.py evaluate \
  --static-scan evidence/static-scan.json --calibration evidence/calibration \
  --nominal evidence/nominal --runs evidence/runs --bundle model --point evidence/point \
  --web-output outputs/replay.js > outputs/report.json
```

下列命令分别冻结输入并调用原闭环。正常完成的受扰工况都生成 `summary.json`，独立验收
会另行判定加载后是否降速和其他验收项。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
for case in angle-bias light-load combined reserve; do
  python benchmarks/p7_slotted_torque_disturbance_report.py prepare \
    --static-scan evidence/static-scan.json --case "$case" --output "outputs/$case.json"
  result="outputs/$case"
  if ! python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
    --protocol "outputs/$case.json" --output "$result" --controller c-f32 --startup back-emf; then
    test -s "$result/summary.json" && test ! -e "$result/failure.json" || exit 1
  fi
done
```

独立验收利用上一拍真实相电流和转角回算传感器坐标系的 dq、电压前馈与占空比，并重建
门极延迟、查表指令、电磁与转子方程、热反馈和窗末双网格。载后速度变化从加载时刻算起，
将相邻场步端点的转矩与黏性阻尼按梯形积分，再加实际阻力矩项。
