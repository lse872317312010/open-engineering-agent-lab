# 带速接管的反电势预置误差扫描

固定 12 V 母线、20 kHz PWM、65 °C 定子初温、0.2 rad 初相角与零电流。
保持实际转子速度和电磁模型，在第一次 PWM 周期把预置电压
`ω ψpm` 乘以比例 `k`。比例可代表幅值综合误差，负值复现估计符号反向。
首拍的一拍延迟保持。来自控制器的新命令在该窗口之外应用。

每个门极驻留段实际调用 XFEMM，返回磁链和转矩，再按耦合电路与机械方程推进。
热阻采用上一工况相同的温度系数，首个 50 µs 窗口内保持 0.34716 Ω。
可把场步长二分，核对峰值与采样值离散敏感性。

12 rad/s 检查比例 −1、0、0.6、0.8、1.0、1.2、1.4。
−12 rad/s 检查比例 1.0，验证运动方向反转。
48 rad/s 检查比例 0、0.8、1.0、1.2，独立观察较高反电势与 PWM 纹波。
所有窗口以 `|iq|≤0.20 A` 与首拍终点 `|iq|≤0.05 A` 为固定实验判据。
这些值用于同台模型对照。相邻通过点之间的连续覆盖、硬件保护阈值与实物安全性需要单独验证。

首轮测试完成后在 +12 rad/s 加测 0.90、1.10 两个中间点，用两子步复算，判据保持一致。
比例 0 使用中心对齐的零电压矢量，等效相端电压为零。它保留载波引起的驻留划分。

## 结果

本轮 14 个独立工况中有 4 个通过。+12 rad/s 的预置比例 0.90、1.00、1.10 与 −12 rad/s 的
标称点通过。+12 rad/s 的 0.80 点峰值为 0.154 A，首拍末值为 −80.7 mA。
1.20 点的峰值为 0.212 A，首拍末值为 +75.4 mA。符号反向点的首拍峰值增长至 0.764 A。

48 rad/s 的标称点首拍末值为 −7.64 mA，驻留段峰值达到 0.431 A。
这个工况只看周期末采样值会漏掉拍内超限。该转速在测试的四个预置值均未通过峰值判据。

+12 rad/s 的 7 个原始点把驻留段场步长减半后，判定全部一致。峰值最大差 1.025 mA，
首拍末值最大差 1.045 mA。网页导入前从原始驻留段重算了门极电压、周期平均电压、峰值和末值。

## 复现

沿用 [Linux XFEMM 环境](p7-live-field-loop.md#复现)。每条命令使用新输出目录。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" --group nominal-speed --output outputs/takeover-nominal
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" --group nominal-speed --substeps 2 --output outputs/takeover-half
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" --group near-nominal --substeps 2 --output outputs/takeover-near
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" --group reverse-speed --output outputs/takeover-reverse
python benchmarks/p7_takeover_sensitivity.py --xfemm "$solver" --group high-speed --output outputs/takeover-high
```

C PI 的连续波形和有槽短窗见 [上一阶段实跑记录](p7-live-field-sil.md)。
本轮的首拍由预置值决定，沿用该阶段的开关载波与真实场求解链。长时转矩、热与硬件误差仍需独立工况。
