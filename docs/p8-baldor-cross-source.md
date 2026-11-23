# P8 Baldor 有限元磁链与实测点对照

## 首轮协议

目标为四极、5.6 kW Baldor ECS101M0H7EF4（PM-SyRM）。实验使用上游公布的无空间谐波 GradNet 正向磁链模型。上游训练示例从 `baldor_fem.npz` 取样，使用 PNorm、12 维嵌入、2000 轮、每 20 行取样，并提高 12 A 以下区域的权重。本轮直接使用该发布权重，以 `baldor_meas.npz` 作独立来源的对照。实测表已用于本仓库以往实验，因此本轮是模型权重固定后的跨来源对照，整项研究的盲测需要新数据。[上游训练例程](https://github.com/Aalto-Electric-Drives/motulator-gradnet/blob/940d3b2daf3abd3ecca157f93cf4cc5363f5bb80/examples/train_6kw_pmsyrm_flux_map_fem_no_harm.py) · [Li 等人的论文](https://research.aalto.fi/en/publications/gradient-networks-for-universal-magnetic-modeling-of-synchronous-/)

- [实验配置](../benchmarks/p8-baldor-cross-source.json)冻结上游提交、两个 NPZ 数据集、权重、许可证 SHA-256 和上游额定值。保留上游许可证与出处，本仓库通过固定版本检出读取原文件。
- 保留上游转子 dq 坐标，电流用峰值 A，磁链用 Wb。有限元源在每个整数 `id, iq ∈ [−30, 30] A` 处有 30 个电角度样本，按 0° 到 58°、2° 步长的完整网格验证后取等权均值。实测表的 567 个电流点都有同坐标有限元记录。
- 在同一批电流点计算三组磁链矢量误差 `abs(ψa − ψb)`，分别为 GradNet 对实测、GradNet 对有限元角度均值、有限元角度均值对实测。报告 MAE、RMSE、P95、最大值及标幺值。基值取 motulator 的 `BaseValues.from_nominal`。同一电流坐标对应两套来源的各自磁链值。
- 首轮研究门槛以额定范围 `|i| ≤ 1 p.u.` 的全部 121 个实测点计分。GradNet 对实测的磁链 RMSE 须 ≤ 2% 磁链基值，最大误差须 ≤ 5% 磁链基值。此研究门槛在读取残差前选定，用于筛查额定范围，工程用途的误差预算可另行制定。报告同时保留全部 567 点的统计。
- 实验按上游原坐标比较，温度和测量不确定度按缺失处理。实测表只有电流和磁链，物理转矩和增量电感需要各自的参考数据，本轮范围为正向磁链。任何门槛失败均保留原始比较与结果。

## 结果

额定范围为 12.4451 A 峰值，磁链基值为 0.996279 Wb。首轮两项门槛均未通过。冻结协议见提交 `ac21805`，本次使用 motulator 0.25.0 运行。

| 同点对照 | 额定 121 点 RMSE | 额定最大误差 | 全部 567 点 RMSE |
| --- | ---: | ---: | ---: |
| GradNet 对实测 | 0.095720 Wb（9.61% 基值） | 0.142601 Wb（14.31%） | 0.111145 Wb |
| GradNet 对 FEM 角度均值 | 0.008409 Wb（0.84%） | 0.020401 Wb（2.05%） | 0.007300 Wb |
| FEM 角度均值对实测 | 0.095842 Wb（9.62%） | 0.146968 Wb（14.75%） | 0.111699 Wb |

从原始角度样本按电流编号独立累加，复核了三组误差和额定点掩码。额定区 FEM 对实测的 d/q 分量 RMS 分别为 0.07046/0.06497 Wb。零电流 d 轴磁链实测为 0.44415 Wb，FEM 角度均值为 0.39410 Wb，GradNet 为 0.40572 Wb。同点结果把主要误差定位在 FEM 与实测的差异上。发布数据缺少足够的测量条件，具体物理来源仍待核对。本轮未将该模型送入控制仿真。

论文注明磁链由定速试验识别，发布表按 q 轴对称扩展。本页的 567 和 121 是完整表及额定范围内的网格点数。FEM 采用静磁求解。[论文第 IV-A、IV-B 节](https://arxiv.org/html/2602.14947v4)

## 复现

在 Python 3.12 环境安装 `motulator==0.25.0`，然后在本仓库根目录执行。

```bash
git clone https://github.com/Aalto-Electric-Drives/motulator-gradnet.git work/motulator-gradnet
git -C work/motulator-gradnet checkout --detach 940d3b2daf3abd3ecca157f93cf4cc5363f5bb80
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python benchmarks/p8_baldor_cross_source.py \
  --upstream-root work/motulator-gradnet --protocol benchmarks/p8-baldor-cross-source.json \
  --output outputs/p8-baldor-cross-source
```

当前基线预期退出码为 1，同时生成 `summary.json`、`point-results.npz` 和 `flux-error.png`。报告保存协议和逐点数据的 SHA-256。首轮逐点结果 SHA-256 为 `04519b565d46fa4bdaf2e5c52cd7fea28d5209baf210f3a581d1cfcac8f29452`。

## 差异诊断

在原命令追加 `--source-diagnostics` 并使用一个新的输出目录，可额外生成 `source-diagnostics.json`。诊断从同一批已知数据检查三个假设，原筛查结果、权重和门槛保持原样。

1. **转角采样和平均方式。** 对比全部 30 个固定电角度，并在每个电流点用三角不等式求误差下界。以 FEM 角度均值为圆心、样本最大偏离为半径，任何非负、归一化的已采样角度权重都落在圆内。实测到均值的距离减半径并在零处截断，给出该点的保守误差下界。这个界限只约束发布的 30 个角度样本。
2. **q 轴对称扩展。** 核对实测的镜像配对，再把 FEM 角度均值的 d 分量取 q 偶部、q 分量取 q 奇部，检验对称假设对同点误差的影响。
3. **零电流 d 轴差。** 仅使用零电流点的 d 轴差值给 FEM 施加常量平移，然后在其余 120 个额定区网格点对比平移前后的误差。该平移是诊断量，不写入磁图或控制入口。

| 诊断 | 额定范围结果 |
| --- | --- |
| 最佳固定采样角（0° 电角度，按 RMSE 选择） | 0.09461 Wb（9.50% 基值） |
| 任意组合已采样角度的保守误差下界 | RMSE 至少 0.08851 Wb（8.88%），最大误差至少 0.14045 Wb（14.10%） |
| FEM 角度均值对称化 | RMSE 由 0.09584151093 Wb 变为 0.09584151026 Wb。实测发布表镜像误差为 0 |
| FEM d 轴增加零电流差值 0.05004 Wb | 其余 120 点的 RMSE 从 9.65% 降至 7.97%，最大误差仍为 10.04% |

已采样角度的权重和 q 对称化均无法将残差降至原筛查预算。零电流 d 轴差只能解释部分误差。诊断运行的 `summary.json` 与 `point-results.npz` 字节级复现了原失败结果。

定速磁链识别通过电压和电流推算磁链，参考方法讨论了绕组电阻、逆变器压降、铁耗及温度的影响。Baldor 公布表缺少这次采集的原始电压、实际转速、温度和补偿记录，也缺少该 FEM 模型的几何及材料输入版本。要把残差归因到具体项，需要核对这些资料。 [Baldor 数据说明](https://arxiv.org/html/2602.14947v4#S4.SS1) · [定速识别参考方法](https://iris.polito.it/handle/11583/2507496)

已核对 motulator 0.25.0 的 `baldor_400rpm_map.npz` 与 GradNet 的 `baldor_meas.npz` 字节完全一致，SHA-256 均为 `de4df6ddf0dad5a93db0c9baff1f4b2d00e85c94ef3e8ba3737059d0cfec5845`。前者的文件名提供了名义 400 r/min 的来源线索。换算为机械弧度每秒后乘以两对极得到名义电角速度 83.78 rad/s，0.09584 Wb 的额定区 FEM 残差约相当于 8.03 V 的稳态反电势矢量差。文件没有逐点速度或电压记录，无法据此分配误差来源。 [motulator 定速数据](https://github.com/Aalto-Electric-Drives/motulator/blob/9971fcb77a08cc8d1f1603554a047ff5a59291e9/examples/drive/data/baldor_400rpm_map.npz)

## 定速辨识的电阻与电压偏置诊断

用复数表示转子 dq 量。定速稳态关系为 `u = R i + jωₑ ψ`。令 `ΔR = R辨识使用 − R试验实际`，`Δu = u辨识使用 − u试验实际`。以 FEM 角度均值作为条件参考，检查 `jωₑ(ψ实测 − ψFEM) = Δu − ΔR·i` 能解释多少残差。`ΔR` 为所有点共用的实数，`Δu` 为转子 dq 系中的恒定偏置。换算采用名义 `400 r/min`、两对极。厂商星形接线表的实测线间电阻为 `1.260 Ω`，对应每相 `0.630 Ω`，用来比较拟合量级。 [定速识别方法](https://iris.polito.it/handle/11583/2507496) · [Baldor 性能表 36WGA0021-B001](https://www.baldor.com/~/media/files/ec%20titanium%20performance%20data/ecs101m0h7ef4.ashx)

沿用[实测磁图留出](p8-baldor-measured-holdout.md)的 67/22/32 个额定点分组，仅取 `i_q > 0` 的 27/11/16 点，避免把镜像点当成独立数据，并避开对称轴上零 q 磁链的约束。正 q 是诊断采用的坐标约定，实际采集侧待原始记录核对。三种假设均在训练组拟合，随后在验证和留出组评分。该分析采用已公开的 FEM 和实测表，属于事后诊断。[冻结协议](../benchmarks/p8-baldor-identification-bias.json) · [论文第 IV-A 节](https://arxiv.org/html/2602.14947v4#S4.SS1)

| 残差模型 | 验证 RMSE (mWb) | 留出 RMSE (mWb) | 留出最大误差 (mWb) |
| --- | ---: | ---: | ---: |
| FEM 角度均值 | 105.38 | 92.43 | 108.99 |
| 电阻误差 | 99.19 | 80.18 | 103.83 |
| 恒定 dq 电压偏置 | 49.90 | 32.80 | 57.59 |
| 电阻误差与恒定 dq 电压偏置 | 49.63 | 32.68 | 57.52 |
| 额定区预算 | — | 19.93 | 49.81 |

联合模型从训练点得到 `ΔR = −0.0331 Ω`、`(Δu_d, Δu_q) = (−5.018, 4.472) V`。这些系数描述两张图之间的等效差值，实际试验中的电阻和电压偏差需要由原始采集数据核对。进一步在 16 个留出点直接求此模型的最小二乘误差，得到 RMSE 下界 `27.22 mWb`。这一计算只用于求下界，表中各项仍由训练系数预测。该下界高于 `19.93 mWb`，因此任意恒定 dq 电压偏置与单一相电阻误差的组合都无法在这批点上满足 RMSE 预算。逐点误差、回归系数和预算判定保存在诊断产物中。

已核对公开仓库和论文数据说明，现有发布表包含 dq 电流和磁链。Sarén 的同型号试验也采用 `0.630 Ω` 作为控制参数。其升速试验公开图给出转矩指令和估计量，定速辨识原始采样和独立转矩数据仍待取得。 [GradNet 发布数据说明](https://aalto-electric-drives.github.io/motulator-gradnet/examples/index.html) · [Sarén 论文表 1、图 19](https://aaltodoc.aalto.fi/server/api/core/bitstreams/000745d1-881a-43de-bbcf-a7e9d317ef81/content)

后续归因需要同机的实际有符号转速、同步 dq 电流与端电压、所用电阻和独立电阻测量或绕组温度，以及电角度零点与电压补偿记录。可在同一电流坐标与接近的绕组温度下采两档定速数据，比较 dq 电压随电角速度的斜率。电流、电阻和电压偏置在两档间恒定时，差分会消去电阻压降和恒定偏置。独立转矩验收还需同步的实测转矩。 [P8 独立来源评分](p8-independent-reference.md)

复用上文跨来源运行的 `point-results.npz` 和已完成的实测留出目录，执行下列命令生成 `summary.json` 与 `predictions.npz`。

```sh
python benchmarks/p8_baldor_identification_bias.py \
  --cross-run outputs/p8-baldor-cross-source \
  --cross-protocol benchmarks/p8-baldor-cross-source.json \
  --measured-run outputs/p8-baldor-measured-holdout \
  --protocol benchmarks/p8-baldor-identification-bias.json \
  --output outputs/p8-baldor-identification-bias
```
