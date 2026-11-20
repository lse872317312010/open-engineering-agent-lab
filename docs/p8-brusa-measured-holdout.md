# P8 Brusa 实测磁图留出

使用 motulator-gradnet 的公开实测数据 `brusa_meas.npz`，机型为 Brusa HSM1.10.18.04，极对数为 5。额定基值直接沿用同一提交的磁图示例配置 `283 V rms`、`78 A rms`、`408 Hz`、`25 kW`、`49 Nm`，来源标题中的 `28 kW` 是机型描述。固定数据、示例源文件和许可证的哈希。[来源协议](../benchmarks/p8-brusa-measured-source.json)

开始拟合前冻结空间留出。整条 `|iq| = 20 A` 用于验证，整条 `|iq| = 45、65、85 A` 从训练排除，其中额定电流圆内的 210 点用于留出，其余 144 点不进入训练、验证或评分。训练 3,009 点，验证 118 点。固定种子、训练轮数、误差预算及双凸包覆盖判据均沿用 Baldor 实测筛查。各指标按 Brusa 上游示例基值换算。[留出协议](../benchmarks/p8-brusa-measured-holdout.json)

留出只使用配对 `i_s_dq` 和 `psi_s_dq` 两列。发布文件附有 `tau`，其测量链、单位及标定依据尚未从该文件确认。磁图留出只用于报告这组已公开测量内的空间泛化，适用范围包括所记录的留出几何和模型版本。

## 留出结果

GradNet 的四项误差预算和两个训练凸包覆盖检查均通过。两个方向的共同留出点均为 210 点。

| 方向 | GradNet RMSE | 同点线性插值 RMSE | GradNet 最大误差 |
| --- | ---: | ---: | ---: |
| 电流 → 磁链 | 0.420 mWb | 0.269 mWb | 0.945 mWb |
| 磁链 → 电流 | 2.320 A | 0.651 A | 5.649 A |

GradNet 的两个 RMSE 分别为对应基值的 0.466% 和 2.103%。线性插值在这组密集网格留出上的两项误差都更低。报告保留二者同点表现及覆盖诊断。GradNet 模型仍可提供连续雅可比供上游控制和特性分析使用。

## 额定区静态特性

[静态协议](../benchmarks/p8-brusa-magnetic-characteristics.json)固定额定电流半径、训练凸包、二维网格、雅可比差分和 MTPA/MTPV 探针。机型数据表提供 `400 VDC` 性能图、额定转速和转子惯量。与公开磁图匹配的定子电阻、温度和测试台负载惯量未确认，当前计算仅覆盖磁图特性。[Brusa 机型资料](https://www.brusatechnology.com/wp-content/uploads/2024/10/Datasheet_HSM1-10.18.04-A03_V1.pdf)

额定区 `6,125` 个电流格点均可计算正向磁链且预测量落在逆图训练凸包内。电流往返 RMSE 为 `2.450 A`，有 `116` 个格点反算后越出额定圆。增量电感最小特征值为 `0.168 mH`，最细中心差分与雅可比的最大分量差为 `3.62e-13 H`。上游 MTPA 得到 25 点，额定电流采样的峰值转矩为 `53.810 Nm`，与独立角度扫查的最大差为 `0.00108 Nm`。MTPV 的 25 个尝试均被域保护拦截，第一条拒绝是超额定电流的雅可比请求 `(-118.487 + j1.318) A`。

MTPV 初始角度 `π/2` 和 `π` 的逆图输入分别有 `25/25`、`3/25` 个落在训练凸包内。这些输入的反算电流全部超出 `110.309 A` 的额定圆，两个端点均通过的磁链幅值数为 0。域内 MTPA 与 MTPV 探针缺口分别留档。

改用上游正向磁图接口 `compute_mtpv_current` 对 25 个正电流幅值试探时，所有括区端点均在电流域内，25 次均返回无括根。此状态与以磁链幅值为输入的域拒绝分别记录。

## 复现

使用 Python 3.12、motulator 0.25.0、固定的 motulator-gradnet 上游提交与 PyTorch 2.8.0 CPU，在仓库根目录运行：

```sh
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python benchmarks/p8_measured_holdout.py --upstream-root /path/to/motulator-gradnet \
  --source-protocol benchmarks/p8-brusa-measured-source.json \
  --protocol benchmarks/p8-brusa-measured-holdout.json \
  --output outputs/p8-brusa-measured-holdout
python benchmarks/p8_magnetic_characteristics.py \
  --measured-run outputs/p8-brusa-measured-holdout \
  --protocol benchmarks/p8-brusa-magnetic-characteristics.json \
  --output outputs/p8-brusa-characteristics
```

`frozen-inputs.json` 保存数据和划分哈希。`holdout/` 包含同点预测、误差图与逐项预算结果。[上游公开实测示例](https://aalto-electric-drives.github.io/motulator-gradnet/examples/index.html)
