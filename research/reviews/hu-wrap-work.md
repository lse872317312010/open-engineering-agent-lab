# 跨零干预与轴功核对的复用记录

[输入、方程与验收](../../experiments/hu_wrap_work/PROTOCOL.md) · [上游复用清单](hu-loaded-steps.md)

| 来源与版本 | 复用接口 | 适用边界 |
|---|---|---|
| Hu 等 [10.1109/TTE.2025.3619989](https://doi.org/10.1109/TTE.2025.3619989) 与 OEAL [#143 3d50c61](https://github.com/lse872317312010/open-engineering-agent-lab/tree/3d50c61dc40cee1c7f14bbbd614bbac8845e08c9/experiments/hu_loaded_steps)，代码 MIT | 沿用 plan、refine_drive.execute、independent.inspect、contrasts.compare。控制器沿用原定系数、双字和偏差估计。 | 采样预测、干预和轴功均为本项目试验。没有添加器件非线性或重新整定。 |
| [运动模型与来源](hu-load-prediction.md)，motulator 9971fcb，MIT。Pyleecan SPMSM_001，Apache-2.0。xFEMM P9 映射 | 原始 819 点周期表和 10.8 V 初始母线，复用 #134 模拟采样供体、独立重算、消隐位核查 | 本轮只调积分细分与指定测量入口，不对每一拍重解静磁场。实时控制不可获得供体轨迹。 |
| Python 3.12、NumPy 2.2.6、[SciPy 1.15.3](../licenses/SciPy-1.15.3.txt)，上游包固定运行依赖 | 复用 BSpline.antiderivative 与 integrate。角度坐标为度，积分结果乘 π/180。保留越过周期的完整积分。 | 时钟比对在含 16 和 32 次细分的相邻档使用 1 ns / 16384 的整数刻度。原 50 µs 控制与求解时间保持不变。 |

#143 的完整分发包、SHA-256 清单和版本号贯穿独立复算。归档原始文件按来源寻址，自选输入的生成和导出只在本地进行。负例和超限保留，默认值不变。
