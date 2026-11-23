# 电机参数曲线与闭环轨迹

## 固定工况

- 高速时域使用同一公开无槽模型、12 V 直流母线、48 rad/s 初速、65 °C 初始绕组温度、
  25 °C 环境、C binary32 PI 和一个 50 µs 控制样本的 PWM 投递延迟。初始电流为零，
  两个运行均采用反电势预置。只改变每个控制样本的载波周期数，20 kHz 为 1，60 kHz 为 3。
  共 16 个控制样本。q 轴参考在 0.10 ms 从 0 变为 +0.45 A，在 0.40 ms 变为 −0.35 A。
  负载在 0.45 ms 增至 3 mN·m。热场每 4 个控制样本更新一次。
- 有槽静态使用固定的公开 PYLEECAN SPMSM_001、12 槽 8 极、50 mm 叠长及粗网格。
  机械角零点为原生 22.5°，电角由零流磁链定相，增量是机械角增量的四倍。
  零流下按 7.5° 采样至 90°。每个节点的三相磁链、应力转矩和指定空间点气隙场由 XFEMM 求解。
  600 rpm 的开路反电势采用已有周期中心差分 `−ω dψ/dθm`，标示为由磁链派生的量。
- 有槽电流特性固定机械角 0°，d、q 轴各在 −4、−2、0、2、4 A 上扫描，共 25 点。
  直接记录磁链与应力转矩。从电流网格的有限差分得到局部斜率 `∂ψd/∂id` 与
  `∂ψq/∂iq`，两侧边点使用一侧公式。只在已求解网格点画斜率，不外推。

## 核对

时域分别独立回算电路磁链、转子和热平衡。比较时确认两个输入 JSON 只差载波时钟。
由开关轨迹重新积分一个控制周期的端电压并与延迟队列命令比较，误差限为 4 mV。
首拍报告驻留段峰值与周期末采样值，分别按既有 0.20 A 与 0.05 A 门槛判定，后续有参考电流
的控制周期保持其自身的跟踪和纹波指标。参数偏差、运行超限和求解异常应保留。

有槽侧首个开路点与已经取证的 FEMM 空载点交叉检验。机械角 90° 与 0° 的三相磁链
相对闭合误差限为 0.2%。dq 图检查 25 个实际电流点、相电流平衡、正局部斜率，
以及零 d 轴电流截面上转矩随 q 轴电流递增。解析参考沿用现有正弦磁链差分测试和
三载波保持一个控制样本延迟的门极测试。

以上为固定离线工况。静态曲线取有槽模型，48 rad/s 动态取无槽模型。

## 结果

| 48 rad/s 闭环指标 | 20 kHz 载波 | 60 kHz 载波 |
|---|---:|---:|
| 首拍 q 轴电流峰值 | 0.4308 A | 0.1394 A |
| 首拍终点电流 | −7.636 mA | −0.829 mA |
| 最大单拍 q 轴峰峰值 | 0.9429 A | 0.4111 A |
| 三相最大电流幅值 | 0.7990 A | 0.4983 A |
| 0.80 ms 终点 q 轴电流 | −0.25790 A | −0.25844 A |
| 0.80 ms 窗口铜耗能量 | 44.07 µJ | 20.60 µJ |
| 窗口末态最大绕组平均温升 | 0.772 µK | 0.365 µK |
| 由 PWM 轨迹回算的延迟电压误差 | 1.520 mV | 1.603 mV |

60 kHz 将该窗口内的最大拍内峰峰值降低 56.4%。到 0.80 ms 时，两组仍距
−0.35 A 的指令约 92 mA。铜耗能量仅覆盖绕组电阻和这个短窗。器件开关损耗与热稳态
需要专门的模型与长窗验证。

公开有槽模型的 13 个机械角点与 25 个电流网格点共享零角度零电流点，共 37 次独立
原生求解。90° 与 0° 的三相磁链相对差为 1.93×10⁻⁷。开路基准与已取证 FEMM 的原点
比较差约 0.0115%。该静态数据保留指定气隙点径向、切向磁通密度以及应力转矩。
保留三相原始磁链，并按幅值不变 Clarke/Park 变换计算 dq 磁链。网页可查看二维
增量电感矩阵的四个分量，均来自同一网格的有限差分。

## 复现

使用 [XFEMM 和 C SIL 环境](p7-live-field-sil.md#复现方式)，准备 GCC 及固定的求解器。
下列命令须使用新的输出目录。公开有槽夹具来自已核验的 PYLEECAN 原生 FEMM 证据，
可直接解压网页证据包中的 `pyleecan-native` 目录使用。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --controller c-f32 --startup back-emf \
  --protocol benchmarks/p7-highspeed-curves.json --carrier-cycles 1 --output outputs/curves-20
python benchmarks/p7_live_field_loop.py --xfemm "$solver" --controller c-f32 --startup back-emf \
  --protocol benchmarks/p7-highspeed-curves.json --carrier-cycles 3 --output outputs/curves-60
python benchmarks/p7_slotted_curves.py --xfemm "$solver" --bundle pyleecan-native \
  --output outputs/curves-slotted
python benchmarks/p7_export_parameter_curves.py --baseline outputs/curves-20 \
  --fast outputs/curves-60 --slotted outputs/curves-slotted --output outputs/data.js
```

证据包提供每组输入、求解摘要、门极事件与端点场量、控制采样、热窗、公开角度与 dq
电流扫描，以及有限元首末态文件。导出器会从这些数值列回算电路、延迟、机械和热平衡。
页面上保留三类时钟，电压和门极用阶梯线，磁链与电流线连接求解端点，离散温度点按原始
热更新时间展示。
