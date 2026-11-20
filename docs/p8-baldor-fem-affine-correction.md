# P8 Baldor 有限元与实测的低阶差异诊断

[首轮跨来源结果](p8-baldor-cross-source.md)显示额定区偏差主要来自 FEM 和实测两套磁链源。此前零电流磁链差的常量平移给出部分解释。本次在同一 FEM GradNet 上比较三种低阶修正，依次为 d 轴磁链偏置、偏置加各向同性电感增量、偏置加 d/q 不同电感增量。两轴修正均来自二次共能项的梯度。[冻结协议](../benchmarks/p8-baldor-fem-affine-correction.json)

只从冻结分组中额定范围的 67 个训练点最小二乘求系数。以 22 个额定验证点的矢量磁链 RMSE 排序，同分优先参数更少的模型。记录选择后再计算 32 个留出点。使用首轮磁链预算，比较同点的原始模型、选中修正、实测 GradNet 与线性插值。另对额定电流格点检查修正后的增量电感矩阵所具有的对称性和最小特征值。

修正的系数只刻画已有公开源表的低阶差异，试验条件归因仍需要原始测量输入。此研究重用已有公开的分组，原始跨来源门槛保留原评分，修正后的模型也没有用于电驱实验。

## 结果

验证点选择 d/q 独立电感方案。最小二乘所估计的 d 轴磁链偏置为 `56.08 mWb`，d/q 轴电感增量分别为 `7.317` 和 `10.200 mH`。22 个验证点上，原始模型、偏置模型、各向同性增量模型、独立轴增量模型的 RMSE 分别为 `107.26`、`89.83`、`45.00` 和 `37.65 mWb`。

| 32 点留出模型 | RMSE（mWb） | 最大误差（mWb） |
| --- | ---: | ---: |
| 原始 FEM GradNet | 88.02 | 109.37 |
| 修正 FEM GradNet | 29.10 | 50.75 |
| 实测 GradNet | 13.85 | 22.54 |
| 实测线性插值 | 25.18 | 32.71 |

修正后仍超过 `19.93 mWb` 和 `49.81 mWb` 的冻结预算。1,941 个额定电流格点的修正雅可比最小特征值为 `16.37 mH`。低阶修正解释了部分差异，剩余空间误差仍需更完整的来源信息或新复核数据。

## 复现

先完成[跨来源运行](p8-baldor-cross-source.md)和[实测留出](p8-baldor-measured-holdout.md)，再执行：

```sh
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_fem_affine_correction.py --upstream-root work/motulator-gradnet \
    --cross-run outputs/p8-baldor-cross-source --cross-protocol benchmarks/p8-baldor-cross-source.json \
    --measured-run outputs/p8-baldor-measured-holdout \
    --protocol benchmarks/p8-baldor-fem-affine-correction.json --output outputs/p8-baldor-fem-correction
```
