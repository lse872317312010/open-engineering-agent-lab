# 回算代价的工具审查

问题来自 #139 的 14 个脉冲送达退化。使用原 #117 控制与 #138/#139 调度。保留上游调用的增益、时钟和限幅。只将原有 `tracking_beta` 置零。独立路径设置 Hu 参考实现的回算因子为零，同时验证其余矩阵相同。未引入新的控制器或在线决策。

数值栈沿用 [前一轮](hu-release.md) 的 Python 3.12、NumPy 2.2.6、SciPy 1.15.3 和 jsonschema 4.26.0。计算与复核无需 Lean 或 FLINT。首次安装或手工重放上轮定理时按上轮指引另行准备。SciPy 的 [roots_legendre](https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.special.roots_legendre.html) 与 [expm](https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.linalg.expm.html) 复用现成求积点与指数矩阵。[许可证](../licenses/SciPy-1.15.3.txt) 和固定输入随包提供。

## 独立验收

* 解析零速常值、无源衰减、正反转对称、故意错误电压与终点见 [测试](../../experiments/hu_memory/test_energy.py)。原反馈重建、控制器记忆与触发检验沿用已冻结的 #139。仅增加成对因果时序比较、已有指数参考的分段能量积分和归档。
* 4、8 点积分复核和能量平衡提供内部交叉检查。该物理端口的电压、恒速、参数和 dq 标度相同，不是独立的场求解器。峰值为两段边界抽样，不能当作连续峰值。温升还需时变热模型与标定。
* 平均逆变和恒速合成电机模型不可替代台架、开关级器件、P7 电磁场表或机械负载。现有基准已经具备所需能力，本试验不引入商业工具依赖，不以仿真通过声明商业工具等效。
