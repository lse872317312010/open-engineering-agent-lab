# P8 Baldor 实测表额定区空间留出

FEM 训练的磁图在[跨来源筛查](p8-baldor-cross-source.md)中未通过额定区预算。本实验改用发布的 Baldor 恒速实测磁链表拟合正反向磁图，检验它对暂扣的额定区条带的重建精度。整张表已用于以往研究，这次证据限于固定分区的单来源重建。源表的正负 q 侧有镜像关系。[上游数据说明](https://arxiv.org/html/2602.14947v4#S4.SS1)

## 首轮冻结条件

- 使用[跨来源协议](../benchmarks/p8-baldor-cross-source.json)锁定的实测 NPZ、上游提交和额定参数。训练与评分保留转子 dq 的峰值 A 和 Wb 约定。
- 按 `|iq|` 分组，将两个符号一起保留。`|iq| = 4 A` 为验证组。`|iq| = 8 或 10 A` 的整条带从拟合和验证中移出，其中 `|i| ≤ 1 p.u.` 的点进入最终留出，其余只记源行号。其他网格点用于拟合。预期分组依次为训练 441、验证 42、留出 32、排除 52，合计 567 个发布表网格点。
- [冻结配置](../benchmarks/p8-baldor-measured-holdout.json)固定 CPU、2000 轮和现有入口的上游固定种子 42 与默认训练配置。每个方向只训练一次，最终留出用于计算误差及同点 SciPy 线性基线。预算失败时保留原结果。磁链 RMSE 和最大误差分别限于基值的 2% 和 5%，电流分别限于 5% 和 15%。这些是研究筛查门槛。
- 通过筛查要求正向电流空间和反向磁链空间均覆盖全部留出点，并满足四项误差预算。凸包是训练点的几何证据。当前证据范围为发布表的数值重建，控制仿真与物理精度另行验收。FEM 跨来源门槛沿用原协议。

## 复现

沿用[最终留出专项](../.github/workflows/p8-final-holdout.yml)的 Python 3.12、CPU 依赖和上游源码检出。在本仓库根目录执行。

```bash
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_measured_holdout.py \
  --upstream-root work/motulator-gradnet \
  --protocol benchmarks/p8-baldor-measured-holdout.json \
  --output outputs/p8-baldor-measured-holdout
```

运行器检查源文件哈希并保留全部发布网格点的原行号和角色。先写入 `frozen-inputs.json` 和分组文件，再调用现有拟合入口，最后调用最终留出入口。`summary.json` 综合误差和覆盖判据。`fit.log`、`holdout.log`、模型、逐点预测和同点基线均保留在输出目录。筛查失败时，命令返回 1。

## 首轮结果

实验协议在 `b3120c5` 冻结。32 个最终网格点全部落在正向电流和反向磁链训练凸包内，四项研究预算均通过。点数包含发布表中的 q 轴镜像。

| 磁图 | GradNet RMSE | GradNet P95 | GradNet 最大误差 | RMSE / 最大误差预算 | 同点 SciPy RMSE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 正向磁链 | 0.01385 Wb | 0.02194 Wb | 0.02254 Wb | 0.01993 / 0.04981 Wb | 0.02518 Wb |
| 反向电流 | 0.3850 A | 0.6753 A | 0.6873 A | 0.6223 / 1.8668 A | 0.6430 A |

从源 NPZ 的原行号复核分组与 52 个排除点，独立对照两个凸包的半空间不等式，重算逐点预测的 RMSE、P95 和最大误差。两次完整运行的两张模型、逐点预测和评分摘要字节一致。逐点预测 SHA-256 为 `b3700704f09dfa654fb605e0a762ba6993ca584536134b2bdd949f54077a9d93`。结果表明实测训练方案能重建这批规定留出点。FEM 对实测的差异和真实电机物理精度仍需独立证据。
