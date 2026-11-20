# P8 Baldor 拟合反向图与迭代逆解对照

两张分别训练的 GradNet 在额定网格上有非零往返误差，且部分反算电流越过额定圆。[守护仿真与采样特性](p8-baldor-guarded-study.md)提供原始模型和已冻结的检查范围。

[本次配置](../benchmarks/p8-baldor-inverse-comparison.json)固定相同模型和域。对比源训练、验证、最终留出中额定范围内的点，以及正向模型生成的额定格点磁链。迭代方法使用 motulator 的 `SaturatedSynchronousMachinePars.iterate_i_s_dq`，其中仅提供原正向磁图与雅可比，沿用上游初值和求解器。逐次保护全部正向试探，保留拒绝。对正常返回的解核验额定电流域和正向残差，要求残差至多 `1e-6 Wb` 才计入共同成功点。

报告全部已支持磁链点、迭代的失败与拒绝数、两个方法在同一成功点的电流误差，以及直接拟合反向图的全覆盖误差。本次对照按既有数据诊断映射一致性，最终留出只报告数值，不改变原模型的选择或验收结果。

## 结果

| 输入 | 完成迭代 | 域拒绝 | 拟合反向图 RMSE（A） | 迭代逆解 RMSE（A） |
| --- | ---: | ---: | ---: | ---: |
| 额定正向模型网格 | 1,941 | 0 | 0.43934 | 7.91e-10 |
| 额定训练点 | 64 | 3 | 0.74099 | 0.75295 |
| 额定验证点 | 22 | 0 | 0.63529 | 0.78757 |
| 额定留出点 | 32 | 0 | 0.38502 | 0.46751 |

误差列仅比较迭代成功的共同输入点。额定网格的磁链由正向图生成，迭代结果回代的最大磁链误差为 `2.75e-10 Wb`。在发布数据的留出点上，拟合反向图的电流误差更低。拟合反向图为所有已支持磁链返回电流，其中额定网格 80 点和额定训练 8 点所得电流越过已声明的额定域。

## 复现

在已完成实测留出和磁特性筛查后，使用相同 Python 环境运行：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_inverse_comparison.py \
    --measured-run outputs/p8-baldor-measured-holdout \
    --characteristics-run outputs/p8-baldor-characteristics \
    --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
    --protocol benchmarks/p8-baldor-inverse-comparison.json \
    --output outputs/p8-baldor-inverse-comparison
```

`summary.json` 连接协议、训练文件、特性数据和模型的 SHA-256。`inverse-comparison.npz` 留存各输入、两种反算、可回代点的磁链误差、迭代探针数和首次拒绝坐标。
