# 预测反馈与归零实验的调用边界

[预登记](../../experiments/hu_prediction/PROTOCOL.md) · [实验目录](../../experiments/hu_prediction/README.md) · [上一轮回算](hu-memory.md) · [归零分配器](hu-release.md)

问题是样本年龄会否改变回算的影响，以及局部可行是否足以满足 2 ms 回带。沿用论文 DOI [10.1109/TTE.2025.3619989](https://doi.org/10.1109/TTE.2025.3619989) 关联的 Hu 双字实现。预测传播、边沿锁存和回算试验是项目扩展。环境中未检出 MATLAB，未比较商业后端。

| 层 | 已有能力与许可 | 这次的使用 |
|---|---|---|
| 控制和调度 | [#117](../../benchmarks/hu_recovery/run.py)、[#138](../../experiments/hu_finite/simulate.py)、[#139](../../experiments/hu_release/policy.py)、[#140](../../experiments/hu_memory/run_memory.py) 均采用项目 MIT 许可 | run_factorial 调用 execute。外推只读取当前已有的样本和上一拍送出的 U₁。两个时钟相等时共用同一记录。 |
| 物理与数值复核 | [NumPy 2.2.6](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt)、[SciPy 1.15.3](../licenses/SciPy-1.15.3.txt) | 用实际占空比和指数矩阵复算采样、电流与记忆。分段电压用已有 Gauss–Legendre 积分核算。真实分配器作中心差分，独立复指数矩阵算特征根。 |
| 数学核验 | [Lean 4.29.0](https://github.com/leanprover/lean4/blob/v4.29.0/LICENSE) 与 [Mathlib](https://github.com/leanprover-community/mathlib4/blob/8a178386ffc0f5fef0b77738bb5449d50efeea95/LICENSE) 为 Apache-2.0 | 复用 [Schur](../../formal/hu-fscd/HuFSCD/Schur.lean) 和 [瞬时回零因子](../../experiments/hu_release/OneStep.lean)，对两状态条件推导作内核检查。 |
| 参数与边界 | [python-flint 0.9.0 和 FLINT 3.6.0](../licenses/Python-Flint-0.9.0.txt) | 192 位 Arb 对十进制尺度的精确有理表示计算衰减与判据。导出整数区间，分母 10¹²。 |

新增代码限于实验组合、已知证据复算、条件推导和诊断。命令及审查可以独立离线执行。数学、实现、物理可信度和硬件能力各有边界。对饱和、有限时域、热漂移及 P7 场表不作局部定理外推。
