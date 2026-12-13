# 积分分辨率、时钟与历史回放的复用范围

[试验契约](../../experiments/hu_loaded_steps/PROTOCOL.md)冻结后，只改变开关驻留区间的积分细分数和指明的诊断输入。默认驱动、模型参数和控制周期保持原状。判据由确定性 Python 命令执行，正常运行无需外部 Agent 或在线服务。

| 已有资产 | 复用点、版本与许可 | 适用边界 |
|---|---|---|
| 论文算法与运动闭环 | Hu 等 [10.1109/TTE.2025.3619989](https://doi.org/10.1109/TTE.2025.3619989)，OEAL #117 与 [#142 e1c0fcd](https://github.com/lse872317312010/open-engineering-agent-lab/tree/e1c0fcdcac9739a5895ab0a4c06f4702ce0f3c88/experiments/hu_load_prediction)，MIT | 复用双字、标称带宽、量化、运动、热反馈、偏差估计。半拍预测与边沿回带是项目扩展。保留 10.8 V 初始母线和实际消隐时间，不引入器件损耗。 |
| 载波、公开电机和场表 | [上轮版本与许可表](hu-load-prediction.md)。motulator 9971fcb，MIT。Pyleecan SPMSM_001，Apache-2.0。P9 周期表由原有 xFEMM 解产生 | 沿用 819 点静态映射和原有载波。每个接收端独立推进状态。未逐子步调用原生求解器。 |
| 回放隔离 | [OEAL #134](../../experiments/hu_replay/isolates.py)，MIT。文件摘要见 contract.json | 复用 capture、diagnostics、threshold、rails_expected 与 split。自定义整数纳秒死区采用 1 ns / 4096 的时间格对齐事件，不能直接套用旧长轨迹的固定长度。 |
| 数值与独立检查 | Python 3.12、NumPy 2.2.6、SciPy 1.15.3，沿用 #142 的镜像检查与磁场插值，许可随复算包 | 独立读取器从原始端点重建测量和控制历史。R 轨迹按自然电平核对门极，再以实际强制位核对全部物理量。 |

没有修改求解器、控制算法、换相规律或验收门槛。固定历史下的干预用于识别模型机制，不能部署为控制策略。预选依据已知两档的峰差，不能外推到未知负载，更不能据此估计全局误差概率。
