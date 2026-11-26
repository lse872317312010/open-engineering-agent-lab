# 齿槽基波电流补偿的制动试验

沿用 SPMSM_001、50 µs 控制拍、C 电流内环、20 rad/s 初始机械速度、42 mN·m 阻力矩、−120 mN·m 制动请求和 120 ms 轨迹。保持第 31 版周期反馈增益 0.65，按 11.4 / 12.6 / 22.8 V 理想开关及 11.4 V 含器件压降、死区四种功率级复算。对每组使用 0、0.24、0.48 A 三档补偿幅值，0 A 复用既有轨迹。

用同一电机的零电流静态转矩场表，以 0.5° 机械角采样 90°，投影到 24 次机械谐波（每 15° 一周）。保留余弦和正弦相位并归一化。每个采样拍按编码器读角反向注入 iq 基波。可用幅值取配置与剩余对称电流余量两者较小值，iq* 限制 ±0.88 A。每完整窗口反馈只调整基值。齿槽基波低于 1e−9 N·m 时不注入。控制器仅访问场表、采样电流与读角，回放独立重构指令。

先定工程门槛：末三完整正向窗口每窗平均制动力矩偏差 ≤12 mN·m，全程开关驻留边界三相绝对峰值 ≤1 A，而且每个末窗的峰峰值较同功率级、同机械角区间的零注入结果至少下降 10%。缺少匹配窗口即不判通过。另报纹波 RMS、转矩网格差与非理想桥结果。首轮 12 组为确定性模型工况，尚缺台架对照。

在看到 0.48 A 的结果后追加 0.42 A，目标是降低铜耗并保留 10% 的峰峰值改善。四档都在额外的 11.4 V 非理想桥、26 rad/s 初速上按相同条件复验。这组独立速度工况不参与选择 0.42 A，门槛保持不变。报告三相绕组铜耗为热模型逐窗 I²R 输入能量之和。

## 本地复算

完整 Linux/WSL2 实验包包含电机几何、场表、C 电流 PI、死区与器件模型、原生 XFEMM 接口和本轮请求。首次运行的依赖见包中《开始》。在同一目录运行以下命令，每次试验使用新的输出目录。

```bash
bash drive.sh cycle-wide requests/ripple-device-0.json --output outputs/base
bash drive.sh cycle-wide requests/ripple-device-48.json --output outputs/trial
PYTHONPATH=src .drive-runtime/venv/bin/python benchmarks/p7_ripple_review.py outputs/trial/result.json outputs/base/result.json ripple-review.json
PYTHONPATH=src .drive-runtime/venv/bin/python benchmarks/p7_ripple_extrema.py outputs/trial/result.json model .drive-runtime/xfemm/cfemm/bin/femmcli outputs/extrema --workers 2
```

原生抽查在场表选出的末三窗峰、谷状态，用相同电流和转角独立求解 grid1-open，对比两点间的转矩差。它可衡量选中峰谷对空间离散的敏感度，尚未在细网格上重新搜索整条闭环的极值。网页角域轮廓以 0.05° 等距抽样；验收依据为原始开关驻留点及窗口边缘。

26 rad/s 复验中 0.42 A 纹波改善略低于 10%，0.48 A 的场表峰值超过 1 A，随后增设区间中点 0.45 A。五个工况均实算这一幅值，作为使用第二种转速结果后的校准；26 rad/s 已参与这一步的选择。并对该速度下 0.45、0.48 A 两档的场表峰值所在控制拍做原生驻留重放。

不同控制策略可能在 120 ms 内跨越不同数量的齿槽。复核零注入轨迹时，可给 p7_ripple_extrema.py 附加 `--also-match outputs/trial/result.json`，同时核对试验末三窗覆盖的同角度区间。
