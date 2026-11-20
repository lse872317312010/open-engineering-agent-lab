# P8 Baldor 求解器细化与参数扰动

以[守护仿真](p8-baldor-guarded-study.md)的实测训练模型及 95% 额定参考电流组为基线。训练凸包、机器电流半径与硬边界全部沿用。数值协议在运行前冻结。[数值协议](../benchmarks/p8-baldor-numerics.json)

## 数值核查

- 在六个完成的基线工况上重跑三档 RK45 最大步长 62.5、31.25 和 15.625 µs。控制采样仍为上游 125 µs，比较这些采样时刻的实际保存状态。每个基线和细步都与最细步对照，速度、磁链、电流和转矩分别使用协议中的绝对数值容差。
- 在无外载和阶跃负载正反转对中，比较转速和转矩的反号对称、电流与磁链的 q 轴共轭。使用相同控制时刻配对，按各自 SI 单位报差。用实际保存的转矩积分、已给定负载冲量和角动量变化独立复核机械输出。
- 参数扰动对示例的电阻、惯量和母线使用固定的三档乘数。四组转速与负载波形共 108 个仿真工况。记录完成、受保护拒绝和其他电驱错误，以及各自最大电流、终值、首次越界及原始日志。名义元件参数来自示例，扰动系数为研究工况。

## 结果

六个基线工况的 18 次细步重跑均完成，全部通过预先固定的差值和机械冲量检查。观测的最大默认步与最细步差异出现在负载阶跃，分别为 `2.86e-4 rad/s`、`2.20e-4 A`、`2.51e-5 Wb`、`4.13e-4 Nm`。两组反转镜像差值在各 SI 单位下至多 `7.55e-13`。全部基线和细步的角动量冲量残差不超过 `7.60e-5 Nm·s`，由电流和磁链重算的保存样本转矩一致。

补充使用上游 `SolverCfg(method="DOP853")` 复核 `load_forward` 与参数失配中速度误差增量最大的 `voltage_limited_22`。保持各自配置、控制时钟与误差容差。两组都通过内部磁图域审计，在同控制时刻相对 RK45 的最大转速差分别为 `2.16e-4` 与 `9.21e-5 rad/s`，电流、磁链及转矩差也在已冻结的数值容差内。[参数失配工况](p8-baldor-parameter-mismatch.md)

108 个扰动工况的 `4,158,000` 次求解器评估全部通过磁链域与电流半径审计。端点最大电流为 `12.188 A`。正反向 `50 rad/s` 与 `180 rad/s` 的最大末端速度偏差分别为约 `0.00014` 与 `0.0276 rad/s`。`300 rad/s` 组的偏差随母线降低增大：

| 直流母线 | 9 个组合中的最低末端速度 | 最大末端偏差 |
| ---: | ---: | ---: |
| 378 V | 266.985 rad/s | 33.015 rad/s |
| 459 V | 291.414 rad/s | 8.586 rad/s |
| 540 V | 298.868 rad/s | 1.132 rad/s |

表中各项为 `0.8 s` 结束时的模型值。仿真完成和轨迹域检查已通过，转速跟踪偏差另行报告。[母线偏差追查](p8-baldor-voltage-study.md)

## 复现

```sh
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python benchmarks/p8_baldor_numerics.py --measured-run outputs/p8-baldor-measured-holdout \
  --guarded-run outputs/p8-baldor-drive --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
  --protocol benchmarks/p8-baldor-numerics.json --phase convergence \
  --output outputs/p8-baldor-convergence
python benchmarks/p8_baldor_numerics.py --measured-run outputs/p8-baldor-measured-holdout \
  --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
  --protocol benchmarks/p8-baldor-numerics.json --phase sensitivity --jobs 3 \
  --output outputs/p8-baldor-sensitivity
```
