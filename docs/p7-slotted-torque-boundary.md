# SPMSM_001 反向转矩边界

沿用公开有槽电机、XFEMM 工作和复核网格以及 0.80 ms C 软件在环工况。目标是定位固定转子的
静态转矩门槛，并检查真实场电路联合仿真中的起始角变化会怎样影响总转矩和带载速度。

## 工况和符号

- 机械角以公开模型的 0° 参考位置为零。电角为 `φₑ = φ₀ + 4θₘ`，`φ₀` 由 0° 零流磁链标定。
  两网格使用相同的电角及三相激励。`id` 与 `iq` 使用峰值安培。
- 静态固定 `id = 0`，对 0° 至 1° 每 0.10° 的转角与 `iq = 0、−0.2、−0.4、−0.6、−0.8、−1.0 A`
  组合求解。对 −0.60 A 指令和 −1.00 A 指令限幅，分别在 0 与 −40 mN·m 的双网格交叉区附近
  补齐每 0.01° 的实算点。临界区间记录相邻场解两侧的角和转矩。双网格区间取两者端点的外包络。
- 总转矩 `Tₑ(θ, iq)` 取自 XFEMM 转子分组的加权应力积分，零流与通电场同角度求解。励磁变化为
  `Tₑ(θ, iq) − Tₑ(θ, 0)`。静态网格差为求解分辨率对照。
- 带载工况沿用 12 V 母线、20 kHz 控制采样、一拍门极延迟、2 rad/s 初速、65 °C 初温
  和 0.002 kg·m² 转动惯量。0.25 ms 发送 −0.60 A 指令，0.35 ms 加载 50 mN·m。
  转子方程为 `J dω/dt = Tₑ − Tₗ − Bω`，正 `Tₗ` 为阻力矩。绕组温度与相电阻每 0.10 ms 更新。
- 0° 和 1° 使用已存证据。用相近的窗末电流 `id = 0.004 A`、`iq = −0.553 A` 做三个
  静态试点，再选取 0.16°、0.22°、0.28° 验证 −40 mN·m、零转矩和加载后降速。
  三个新窗口仅改变机械起始角。独立验收逐项核对电流轨迹、门极电压、场电路平衡、机械和热反馈，
  并回比 C 库 SHA-256、PI 参数与原生场解零位标定。

模型来源、软件版本、许可证和运行环境见 [公开有槽电机带载反向](p7-slotted-reversal.md)。
上一轮的 0° 与 1° 对照见 [起始角与转矩边界](p7-slotted-start-angle.md)。

## 实算结果

静态共 102 个角度与电流组合，含 66 个粗扫点、36 个加密点。每点用两网格，共 204 次原生场解，
其中同角同电流的最大网格差为 5.304 mN·m。新的 1° 六组双网格转矩与上一轮各点数值一致。

| 固定 q 轴电流 | 转矩门槛 | 工作网格角区间 | 复核网格角区间 | 两网格外包络 |
|---:|---:|---:|---:|---:|
| −0.60 A | 0 | 0.35°–0.36° | 0.35°–0.36° | 0.35°–0.36° |
| −0.60 A | −40 mN·m | 0.29°–0.30° | 0.29°–0.30° | 0.29°–0.30° |
| −1.00 A | 0 | 0.60°–0.61° | 0.59°–0.60° | 0.59°–0.61° |
| −1.00 A | −40 mN·m | 0.54°–0.55° | 0.53°–0.54° | 0.53°–0.55° |

在 0.60°、−1.00 A，两网格得到 −1.664 与 +1.772 mN·m。区间用相邻实算点界定。
当量级接近两网格差时，单网格结果的符号需要复核。

| 起始角 | 窗末角 | 窗末 q 轴电流 | 窗末总转矩 工作 / 复核 | 加载后转速变化 | 总体验收 |
|---:|---:|---:|---:|---:|:---|
| 0° | 0.092042° | −0.552340 A | −158.954 / −156.459 mN·m | −29.119 mrad/s | 通过 |
| 0.16° | 0.253022° | −0.552743 A | −51.576 / −48.630 mN·m | −5.011 mrad/s | 通过 |
| 0.22° | 0.313390° | −0.552675 A | −11.329 / −8.260 mN·m | +4.018 mrad/s | 转矩与降速未达 |
| 0.28° | 0.373757° | −0.552755 A | +28.678 / +31.888 mN·m | +13.023 mrad/s | 转矩与降速未达 |
| 1° | 1.098062° | −0.554026 A | +497.581 / +502.399 mN·m | +118.505 mrad/s | 转矩与降速未达 |

五组均通过电流验收和末态双网格验收。三个新闭环的同拍 q 轴电流最大差为 0.192 mA，
反向容差带内各有连续三拍。0.22° 工况的两网格末态转矩均为负且高于 −40 mN·m，
窗末转速也高于加载前。0.16° 与 0.22° 是总体验收结论不同的一对实算起始角。

本轮单工位静态扫点耗时约 24 分钟，与三组闭环同时运行。在保留已有原生记录后，用四个线程重新
校验全部 204 点，约 1 秒产生相同的静态 JSON。新闭环的工作网格调用次数为 453、453、454。

结论覆盖公开二维模型、理想开关、固定短窗和本表中的离散起始角。后续可在 0.16°–0.22°
之间补充闭环起始角，并在最接近门槛的工况复核半驻留步长的结果。

## 本地复现

解压复现包，将其中的 `source.zip` 解到 `evidence/` 与 `model/` 所在目录。安装 XFEMM、GCC
和 Python 依赖后，在同一目录运行。预置 `baseline` 指向离线证据中的 0° 闭环存档。

```bash
set -e
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
export OPENBLAS_NUM_THREADS=1
mkdir -p outputs
baseline=evidence/baseline
python benchmarks/p7_slotted_torque_boundary.py sweep --baseline "$baseline" \
  --bundle model --samples outputs/samples --xfemm "$solver" --jobs 4 > outputs/static.json

for angle in 16 22 28; do
  python benchmarks/p7_slotted_torque_boundary.py prepare --angle-cdeg "$angle" \
    --output "outputs/angle-$angle.json"
  result="outputs/run-$angle"
  if ! python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
    --protocol "outputs/angle-$angle.json" --controller c-f32 --startup back-emf --output "$result"; then
    test -s "$result/summary.json" && test ! -e "$result/failure.json" || exit 1
  fi
done

python benchmarks/p7_slotted_torque_boundary.py evaluate --baseline "$baseline" \
  --offset evidence/offset --runs outputs --bundle model --point evidence/point \
  --samples outputs/samples --web-output outputs/replay-data.js > outputs/report.json
```

重复执行静态命令时，采样器逐点校验已有原生记录并重用完整的结果。并发任务在隔离目录运行，
验证后再提交场解文件。闭环的退出码 1 包含验收未达的工况，独立验收从原始数据确定每项门槛。

用归档的场解日志和轨迹可以直接回算网页。证据还包含运行时的输入、源码版本和两个网格模板。

```bash
mkdir -p outputs
python benchmarks/p7_slotted_torque_boundary.py evaluate --baseline evidence/baseline \
  --offset evidence/offset --runs evidence --bundle model --point evidence/point \
  --samples evidence/samples --web-output outputs/replay-data.js > outputs/report.json
```
