# 带速接管的载波分频与预置偏差验证

在前一轮 48 rad/s、12 V 母线、65 °C、首拍零电流的固定场模型上，
将 50 µs 电流控制窗口等分为 1、2、3、4 个载波周期，得到 20、40、60、80 kHz。
同一控制拍内保持三相占空比。C PI 命令仍经过一个完整的 50 µs 延时。
电机、电路、机械积分和预置算法沿用上一轮。

在单个零电压驻留段，忽略电阻和角度变化时，沿 q 轴电流变化近似为
`Δiq = −ω ψpm Δt / Lq`。同一占空比用更短的载波周期时，每次驻留的电流变化应减小。
同一 50 µs 窗口内的平均电压由占空比决定。估计偏差仍会对周期末电流形成净积分。
先验证三个载波周期的时序和平均电压，再执行原生 XFEMM 比较。

固定比较 40 kHz 的标称预置、60/80 kHz 的 0.97/1.00/1.03 倍预置和 60 kHz 的
0.80/1.20 倍预置。上一轮 20 kHz 数据为对照。首拍驻留端点峰值须不超过 0.20 A，
周期末电流绝对值须不超过 0.05 A。通过用两子步复算，判定应一致。
电压和电流的放行门槛只适用于此仿真。

## 仿真结果

| 载波 | 标称首拍峰值 | 周期末电流 | 两项判定 |
|---|---:|---:|---|
| 20 kHz | 0.43082 A | −7.64 mA | 峰值超限 |
| 40 kHz | 0.21074 A | −2.02 mA | 峰值超限 |
| 60 kHz | 0.13937 A | −0.83 mA | 通过 |
| 80 kHz | 0.10411 A | −0.39 mA | 通过 |

60 kHz 的标称首拍峰值下降 67.65%。反电势预置偏差为 −3% 和 +3% 时，峰值分别为
0.17517 A 和 0.18624 A，周期末为 −47.46 mA 和 +45.80 mA。三个点减半场步长后
判定一致，峰值最大差 0.41 mA，末值最大差 0.40 mA。测试只覆盖这些离散偏差点。

60 kHz 的 ±20% 预置点均超限，末值幅值约 0.30 A。
80 kHz 在所测 ±3% 点的峰值低于 60 kHz，末值幅值仍约 46–47 mA。
提高载波频率主要压低周期内纹波。周期平均施压的偏差需靠反电势估计精度降低。
实际带速接管还需验证死区、最小脉宽与采样同步，并测量器件开关损耗及热响应。
本轮只仿真接管第一拍，电流环正常投递的多周期稳定性需另外验证。

## 复现

沿用 [XFEMM 构建步骤](p7-live-field-loop.md#复现)。两条命令分别运行 60 kHz 和场步长减半的对照。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" \
  --group high-speed-near --carrier-cycles 3 --output outputs/takeover-60k
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" \
  --group high-speed-near --carrier-cycles 3 --substeps 2 --output outputs/takeover-60k-half
```

用 `--carrier-cycles 4` 得到 80 kHz，用 `--carrier-cycles 2 --group high-speed-nominal`
得到 40 kHz 标称点，用 `--carrier-cycles 3 --group high-speed-bias` 复跑 ±20%。
完整电流环的工况 JSON 可设置 `"pwm_cycles_per_sample": 3`，
继续使用 50 µs 采样与一个控制样本的投递延迟，未设置时沿用单载波周期。
控制环多周期工况需要另外跑验收。
