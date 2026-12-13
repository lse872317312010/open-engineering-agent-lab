# 有限电压与反馈采样 · 工具核查

[输入冻结](../../experiments/hu_finite/contract.json) · [复算与失败](../../experiments/hu_finite/README.md) · [适用域](../../experiments/hu_finite/PROTOCOL.md)

目标是区分固定采样年龄的局部极点、有限电压下的实际恢复、预测可用的因果输入和自由电压可达性。版本化适配仅传递时钟、旋转坐标、命令、状态和证据。没有 MATLAB 可执行文件，未假定任何商业后端等价性。

| 组件 | 版本与许可 | 使用与核验 |
|---|---|---|
| OEAL Hu 论文实现 | #103 `3983d39`，MIT | [原论文 DOI](https://doi.org/10.1109/TTE.2025.3619989)，从 #117 归档按成员散列读取。保留论文 G=0.4。实测指标属于新增合成实验。 |
| OEAL 时间和命令接口 | #117 Loop、Reference 与 Reachability，#137 `d9df782` 绑定，MIT | 原始静止保持、圆形限幅和双字命令直接调用。独立参考通过既有五阶指数矩阵和反馈内存逐拍核验。原始整轨、错字、用错参考系、共轭、分段合成均有检查。 |
| OEAL 采样预测 | [hu_speed/feedback.py](../../experiments/hu_speed/feedback.py)，MIT | 复用前一 U₁ 因果关系，改接已有标称保持方法以支持 0–25 µs。矩阵和采样时间单独重建。P7 量化、机械状态和误差估计不在此实验。 |
| NumPy 2.2.6 | [BSD-3-Clause 及所含代码](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt) | 一维数值列与 NPZ 无对象读取，验证时钟、形状、类型、有限性与散列。 |
| SciPy 1.15.3 | [BSD-3-Clause 及所含代码](../licenses/SciPy-1.15.3.txt) | 既有 `scipy.linalg.expm` 和 `eig` 的左特征向量。取 #137 的根区间作外部交叉核验。 |
| CPython 3.12 | [PSF](https://docs.python.org/3.12/license.html) | 标准库完成输入校验、报告与命令行。外部依赖用固定 requirements 安装，复算包不含这些二进制文件。 |

不向预测器提供真实 L、未来电压或后续状态。可达见证只由审查侧读取真实参数。校准组单独给定初始保持电压。任何结果都不能用于确定实机时限、器件额定或保护阈值。后续切换至带载场表前须重新核对采样、执行器、外回路和能量约束。
