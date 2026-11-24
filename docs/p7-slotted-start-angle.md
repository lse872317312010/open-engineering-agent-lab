# 有槽电机起始角与电流、转矩边界

沿用 PYLEECAN SPMSM_001 的 0.80 ms 带载反向工况，对照相对机械起始角 0° 和 1°。
待验证的是 1° 工况的 q 轴跟踪、总电磁转矩反向和施加负载后的速度变化。
两组均使用二维公开模型、理想逆变开关和离线 C PI。固定输入、模型与许可证见
[带载反向证据](p7-slotted-reversal.md)。

## 坐标与冻结条件

用相对机械角 0° 的零流 XFEMM 三相磁链计算电角零位 `φ₀ = atan2(ψβ, ψα)`，以同角原生 FEMM
零流结果核对。电角为 `φₑ = φ₀ + 4θₘ`。1° 起步时，从 1° 的实际零流场开始，把预置电压和每拍
坐标变换放到相应电角。工作网格的局部磁链切线用于隐式场电路求解。
比例增益仍取机械角 0° 的已校准切线，积分增益由同一绕组初始相电阻设置。验证时逐项比较两组
C 参数和二进制 SHA-256。两组原始协议仅改变 `initial_theta_mechanical_rad`。

1° 首拍的实际平均电压与按起步电角计算的预置差 1.596 mV。用同一个门极记录回比 0°
方向的预置，差为 37.110 mV。两个值均取 αβ 平均电压最大分量差，门槛沿用 4 mV。

沿用原验收。电流方向、末段 ±0.12 A 连续两拍、三相峰值与门极延迟属于电流链路。总转矩反向
和加负载后的速度变化按同一物理阈值记录。原生场解记录、独立平衡回算及末态双网格边界仍保留。

补做 1° 的静态电流余量，用已校准的同一电角令 `id = 0`，分别在工作与复核网格计算
`iq = 0、−0.2、−0.4、−0.6、−0.8、−1.0 A` 的总转矩。该过程中每点转角固定，1.0 A
为本工况 q 轴指令幅值上限。点值用于本角度和电流切片的比较。

## 1° 静态场求解

| q 轴电流 | 工作网格总转矩 | 复核网格总转矩 |
|---:|---:|---:|
| 0.0 A | +656.599 mN·m | +661.903 mN·m |
| −0.2 A | +576.856 mN·m | +581.980 mN·m |
| −0.4 A | +497.113 mN·m | +502.056 mN·m |
| −0.6 A | +417.369 mN·m | +422.131 mN·m |
| −0.8 A | +337.624 mN·m | +342.205 mN·m |
| −1.0 A | +257.878 mN·m | +262.279 mN·m |

六个点的总转矩均为正。工作与复核网格的最大差为 5.304 mN·m。
励磁相电流通过同一零位逆变换生成，因此本表固定的是 `id = 0` 和相同的 `iq`，用于检验
该角度下、该电流切片里的转矩方向。

## 零角度回归

以新入口重跑已有 4 拍零角度工况，4 个控制记录、22 个开关驻留段和 4 个热记录的共同字段
与历史记录逐项一致。既有 0.80 ms 网页数据从原档重新生成后字节一致。

## 本地复现

解压证据包内的 `source.zip` 到含有 `model/` 与 `evidence/` 的目录。XFEMM、GCC 和 Python
环境沿用 [有槽带载反向](p7-slotted-reversal.md#本地复现)。包内保留两组原始 CSV、零位与起步
场解日志，以及两组实际运行的源码哈希。与本次源码有差别的历史文件存于 `source-as-run/`。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
export OPENBLAS_NUM_THREADS=1
mkdir -p outputs
python benchmarks/p7_slotted_start_angle_report.py prepare --output outputs/start-one.json
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
  --protocol outputs/start-one.json --controller c-f32 --startup back-emf --output outputs/offset
```

场求解完成后写入 `summary.json`。工况超过设定验收门槛时，该入口以退出码 1 返回，原始轨迹可
继续用于回算。另用归档 0° 基准和同一电角校准计算静态电流切片。

```bash
for grid in grid0-open grid1-open; do
  python benchmarks/p7_slotted_start_angle_report.py sweep --baseline evidence/baseline \
    --bundle model --xfemm "$solver" --grid "$grid" --output outputs/sweep
done
python benchmarks/p7_slotted_start_angle_report.py evaluate --baseline evidence/baseline \
  --offset outputs/offset --bundle model --point evidence/point --sweep outputs/sweep
```

已有证据也可直接重算整页数据。

```bash
python benchmarks/p7_slotted_start_angle_report.py evaluate --baseline evidence/baseline \
  --offset evidence/offset --bundle model --point evidence/point --sweep evidence/sweep \
  --web-output replay-data.js
```
