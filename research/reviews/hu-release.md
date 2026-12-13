# 回算与归零策略的调用边界

[验收设计](../../experiments/hu_release/PROTOCOL.md) · [实验审查](../../experiments/hu_release/README.md) · [数学假设](../../experiments/hu_release/release_math.json)

痛点是名义一拍计划、真实电流回带和脉冲送达可能不一致。保持已有控制、调度、传感与电机模型不变，增加四种已有策略的接线、归因和独立审查。环境未提供 MATLAB 可执行文件，没有比较商业后端。

| 组件 | 版本与许可 | 本轮调用与交叉验证 |
|---|---|---|
| OEAL 双字、回算、两种有界归零 | [#117 生产器](../../benchmarks/hu_recovery/run.py)，MIT，散列由 #138 继续锁定 | `calibrate` 按有符号电频率计算，`Loop.issue` 保持上拍排队电压。参数只用标称值，独立偏置组只提供记录的已知常数。 |
| OEAL 时钟与反馈 | [#138](../../experiments/hu_finite/simulate.py)，MIT，提交 `1202521` | `trace` 未改动。额外记录 3 列触发和计划状态。旧组直接比较原始电流，复算包从旧生产器重跑。 |
| NumPy 2.2.6、SciPy 1.15.3 | [NumPy 许可](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt) 与 [SciPy 许可](../licenses/SciPy-1.15.3.txt) | 由六个三相占空比重建实际施加电压，指数矩阵独立复核，另用最小二乘投影和实坐标可达圆复核规划。 |
| Lean 4.29.0 与 Mathlib | [Lean Apache-2.0](https://github.com/leanprover/lean4/blob/v4.29.0/LICENSE) 与 [Mathlib Apache-2.0](https://github.com/leanprover-community/mathlib4/blob/8a178386ffc0f5fef0b77738bb5449d50efeea95/LICENSE) | 复用 #137 的工具链与依赖锁。条件导数、模方、局部序和充分条件在独立文件编译。 |
| python-flint 0.9.0、FLINT 3.6.0 | [许可记录](../licenses/Python-Flint-0.9.0.txt) 与 [上游核查](hu-poles.md) | 192 位 Arb 实数球核查物理衰减及边界。与独立差分和指数矩阵逐系数组对照。 |

便携包包含 MIT 项目源文件、冻结输入、审查记录和依赖声明。外部求解器与工具链按版本安装。任何连续时刻、热或实机结论仍需独立证据。
