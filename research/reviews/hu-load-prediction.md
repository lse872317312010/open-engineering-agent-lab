# 半拍采样在带载电流闭环中的复用评估

目标为判断预测和限压记忆能否同时保住脉冲、开关端点回带、相电流峰值与铜耗。登记、原始数据、命令和适用范围见 [T3 带载试验](../../experiments/hu_load_prediction/README.md)。当输入明确时，四配置与复核走固定命令，没有在线模型调用。

| 能力 | 复用版本与许可 | 本次接口与边界 |
|---|---|---|
| 论文电流控制 | [Hu 等人的论文](https://doi.org/10.1109/TTE.2025.3619989)，OEAL [3983d39](https://github.com/lse872317312010/open-engineering-agent-lab/blob/3983d39bfdd1a55cc12dc948160798e97aacfc8e/benchmarks/reproduce_hu_fscd.py)，项目 MIT | 保留双字、时钟、限压和标称匹配。预测、观测、回带与回算属于项目扩展。私有模块只恢复已有跟踪增益。 |
| 载波和消隐 | [motulator 9971fcb](https://github.com/Aalto-Electric-Drives/motulator/tree/9971fcb77a08cc8d1f1603554a047ff5a59291e9)，MIT 随包 | hu_motion.drive 调用 CarrierComparison，复用原死区与二极管方向，不增加导通损耗或新非线性。 |
| 公开电机与场 | [Pyleecan](https://github.com/Eomys/pyleecan) SPMSM_001，[Apache-2.0](../../benchmarks/hu_field/PYLEECAN-LICENSE)。OEAL P9 [85c2322](https://github.com/lse872317312010/open-engineering-agent-lab/tree/85c2322c3c9c6e2766e8f3e15cf7325fea71b1c7)，MIT | 由 hu_refinement/refinement.zip 内包含的原始几何、场表与代码按文件名和 SHA-256 提取。grid0-open 模型 7cd5ec4d0306fe3781cfa0bcf10382ad3afcc931134f1b2dddcf1b3118cf8a05。磁链与机械、电热均沿用 P9。 |
| 原生静磁 | [xFEMM 1dba5a3](https://github.com/crobarcro/xfemm/tree/1dba5a3133ad1619d6c767edd7f6aa52a6d7a085)，仓库 LICENSE 为 GPLv3 | 作为单独程序调用 femmcli，登记二进制 SHA-256，分发输入与解，用户自行编译可执行文件。使用既有 1 m 平面解至 50 mm 叠长换算和 xFEMM AGE 单位约定。只验证轨迹上的 6 个点，无网格独立性或硬件精度结论。 |
| 数值与验收 | [NumPy 2.2.6](https://github.com/numpy/numpy/blob/v2.2.6/LICENSE.txt)，[SciPy 1.15.3](../licenses/SciPy-1.15.3.txt)，BSD | 复用独立矩阵控制参考、场样条、电热收支和 ADC/编码器审计。对照测试核对切换时刻和未触发回算时的同一性。 |

新增范围限于因子组合、输入适配、独立配对比较、极值点选择、证据封装与导出。工具链不接触设备。单次电流脉冲通过无法评价转速跟踪或热耐久。跨积分步数的判定一致也可能伴随不同的开关分支和时域误差。
