# P8 Baldor 控制器参数偏差

[既有扰动](p8-baldor-numerical-study.md)让仿真对象与控制器共享每组电阻、惯量。新实验把控制器的估计值固定在 `0.63 Ω` 与 `0.05 kg·m²`，仅改变对象的电阻、惯量和供电母线。配对比较原间隔、原外载、原目标下的 108 例，不改变 `4 Hz` 速度环基线及磁图保护。使用的是冻结的研究场景。[参数偏差协议](../benchmarks/p8-baldor-parameter-mismatch.json)

各工况对比末端转速绝对误差的增加量、保存轨迹的电流峰值增加量和成功/域拒绝状态。较原组新增的允许末端偏差按四个工况组冻结为 `0.5`、`0.5`、`1.5` 和 `10 rad/s`，每例电流峰值增加上限 `0.5 A`。当对象与名义电阻、惯量完全相等时，还比较两次运行的终值转速、峰值电流及峰值转矩，差异限值在对应 SI 单位下为 `1e-9`。所有判据分别披露。

## 结果

固定估计的 108 次回放全部完成，所有配对达到冻结的误差增量条件。12 个无参数偏差对照的终值速度与电流、转矩峰值均一致。

| 工况 | 配对通过 | 最多增加的终值绝对速度误差 | 最多增加的电流峰值 |
| --- | ---: | ---: | ---: |
| 正向带载 50 rad/s | 27/27 | 0.000593 rad/s | 0.2497 A |
| 反向带载 50 rad/s | 27/27 | 0.000593 rad/s | 0.2497 A |
| 正向带载 180 rad/s | 27/27 | 0.03481 rad/s | 0.1028 A |
| 母线扰动 300 rad/s | 27/27 | 1.40467 rad/s | 0.1387 A |

新增误差是与同一对象参数、时长及参考的匹配组相减所得。低母线下原有的短时跟踪差仍单独报告。[末端速度与母线电压](p8-baldor-numerical-study.md#结果)

对新增速度误差最大以及新增电流峰值最大的两例，分别用 `31.25 µs` 最大步长复核匹配与固定估计轨迹。最大增量相对原步长的变化为 `9.77e-7 rad/s` 和 `3.38e-5 A`，仍满足原冻结条件。

## 复现

先运行匹配参数敏感性批次，再用同一实测拟合结果执行：

```sh
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_parameter_mismatch.py \
    --measured-run outputs/p8-baldor-measured-holdout --matched-run outputs/p8-baldor-sensitivity \
    --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
    --numerics-protocol benchmarks/p8-baldor-numerics.json \
    --protocol benchmarks/p8-baldor-parameter-mismatch.json --output outputs/p8-baldor-mismatch
```
