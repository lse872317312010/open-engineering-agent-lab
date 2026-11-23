# 60 kHz 载波下的 q 轴反向跟踪整定

## 固定对照

沿用 48 rad/s 初速、12 V 母线、65 °C 初温的无槽机参数曲线工况。载波为 60 kHz，
电流环为 20 kHz，三次载波更新共用一个控制采样。保持一个控制样本的 PWM 延迟、
反电势预置、原生 C binary32 PI 内核、场求解器、负载和指令时序。
将记录窗延长至 1.60 ms。0.10 ms 命令 +0.45 A，0.40 ms 反向至 −0.35 A，
0.45 ms 施加 3 mN·m 负载。

四组只改变 PI 的带宽参数 4,000、6,000、8,000、10,000 rad/s。
沿用原整定关系 `Kp=L·带宽` 与 `Ki=R·带宽`，两轴参数从同一初始场切线与电阻得到。
这些数值是模型里的整定参数，闭环频响另需测定。

## 预先固定的比较方法

每组重新核对开关电压、控制延迟、场电路、机械和热平衡。反向整定定义为
反向指令之后，第一次在控制周期末进入 ±0.05 A 并在剩余采样点保持的时间。
每组另验首拍峰值 ≤0.20 A、首拍末值幅值 ≤0.05 A、全窗三相峰值 ≤0.60 A、
正向和反向的采样过冲各 ≤0.05 A。两种过冲均沿指令方向计算，并与拍内纹波分开。

候选组需满足上述项，并比 4,000 rad/s 原整定至少快 0.10 ms。
满足条件时，以最短反向整定时间为先，时间并列时选带宽较低的一组。
优先检查重复的基础工况，后续温度、网格与测量误差另行验证。
三相峰值及误差带在本章用作仿真对照条件。

## 仿真结果

| PI 带宽参数 | 反向整定 | 0.80 ms 误差幅值 | 反向采样过冲 | 三相峰值 | 判定 |
|---|---:|---:|---:|---:|---|
| 4,000 rad/s | 0.55 ms | 91.56 mA | 0.00 mA | 0.4983 A | 基线 |
| 6,000 rad/s | 0.25 ms | 27.04 mA | 1.34 mA | 0.5585 A | 通过 |
| 8,000 rad/s | 0.30 ms | 44.62 mA | 101.89 mA | 0.6255 A | 三相峰值与过冲超限 |
| 10,000 rad/s | 0.45 ms | 81.88 mA | 244.47 mA | 0.7180 A | 三相峰值与过冲超限 |

本轮选择 6,000 rad/s。反向整定比基线快 0.30 ms，缩短 54.5%，
在 0.80 ms 时的误差从 91.56 mA 减为 27.04 mA。其反向采样过冲为 1.34 mA，
三相峰值为 0.5585 A。8,000 与 10,000 rad/s 在采样过冲和相电流峰值两项超限。
四组首拍峰值均为 0.1394 A，符合冻结的接管判据。

四组均完成了 32 个控制样本，原生开关、电路、机械和热日志通过独立核对。
延长的 4,000 rad/s 基线与上一轮 60 kHz 的前 16 个控制样本、304 个驻留段和
4 个热窗逐列一致。建议复跑此工况时只改 `controller_bandwidth_rad_s` 为 6,000。
本结论适用于已复跑的 48 rad/s、65 °C 初温和 1.60 ms 观察窗。

## 复现

沿用 [C SIL 与 XFEMM 联合仿真环境](p7-live-field-sil.md#复现方式)。生成四个固定输入，
用新目录运行。目录中的 `summary.json` 记录实际 PI 系数，`switching.csv` 保留逐驻留段输出。

```bash
study=outputs/p7-gain-study
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
python benchmarks/p7_reversal_tuning.py prepare "$study"
for bandwidth in 4000 6000 8000 10000; do
  python benchmarks/p7_live_field_loop.py --xfemm "$solver" \
    --protocol "$study/inputs/$bandwidth.json" --controller c-f32 --startup back-emf \
    --output "$study/$bandwidth"
done
python benchmarks/p7_reversal_tuning.py evaluate "$study" --web-output "$study/data.js"
```

证据包含上一轮 60 kHz 的前 0.80 ms 原始数据。加入
`--previous-60khz evidence/previous-60khz` 会逐列比较开关、控制及热日志前缀。
