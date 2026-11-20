# P8 Baldor 有限元磁链与实测点对照

## 首轮协议

目标为四极、5.6 kW Baldor ECS101M0H7EF4（PM-SyRM）。实验使用上游公布的无空间谐波 GradNet 正向磁链模型。上游训练示例从 `baldor_fem.npz` 取样，使用 PNorm、12 维嵌入、2000 轮、每 20 行取样，并提高 12 A 以下区域的权重。本轮直接使用该发布权重，以 `baldor_meas.npz` 作独立来源的对照。实测表已用于本仓库以往实验，因此本轮是模型权重固定后的跨来源对照，整项研究的盲测需要新数据。[上游训练例程](https://github.com/Aalto-Electric-Drives/motulator-gradnet/blob/940d3b2daf3abd3ecca157f93cf4cc5363f5bb80/examples/train_6kw_pmsyrm_flux_map_fem_no_harm.py) · [Li 等人的论文](https://research.aalto.fi/en/publications/gradient-networks-for-universal-magnetic-modeling-of-synchronous-/)

- [实验配置](../benchmarks/p8-baldor-cross-source.json)冻结上游提交、两个 NPZ 数据集、权重、许可证 SHA-256 和上游额定值。保留上游许可证与出处，本仓库通过固定版本检出读取原文件。
- 保留上游转子 dq 坐标，电流用峰值 A，磁链用 Wb。有限元源在每个整数 `id, iq ∈ [−30, 30] A` 处有 30 个电角度样本，按 0° 到 58°、2° 步长的完整网格验证后取等权均值。实测表的 567 个电流点都有同坐标有限元记录。
- 在同一批电流点计算三组磁链矢量误差 `abs(ψa − ψb)`，分别为 GradNet 对实测、GradNet 对有限元角度均值、有限元角度均值对实测。报告 MAE、RMSE、P95、最大值及标幺值。基值取 motulator 的 `BaseValues.from_nominal`。同一电流坐标对应两套来源的各自磁链值。
- 首轮研究门槛以额定范围 `|i| ≤ 1 p.u.` 的全部 121 个实测点计分。GradNet 对实测的磁链 RMSE 须 ≤ 2% 磁链基值，最大误差须 ≤ 5% 磁链基值。此研究门槛在读取残差前选定，用于筛查额定范围，工程用途的误差预算可另行制定。报告同时保留全部 567 点的统计。
- 实验按上游原坐标比较，温度和测量不确定度按缺失处理。实测表只有电流和磁链，物理转矩和增量电感需要各自的参考数据，本轮范围为正向磁链。任何门槛失败均保留原始比较与结果。
