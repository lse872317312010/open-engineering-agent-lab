# P8 独立来源的磁链与转矩评分

P8-E 的评分入口接受独立来源在相同 dq 电流点提供的磁链和总电磁转矩。它核对原训练/验证文件、模型权重和来源清单，并检查参考文件是否复用了清单中记录的 CSV 或上游 NPZ。可比较的独立来源允许与拟合样本使用相同电流坐标，报告同时给出精确与 q 轴镜像坐标的重合点数。

参考可通过[开放点表导入](p8-open-point-import.md)生成 NPZ。CSV 需包含 `id_A`、`iq_A`、`psi_d_Wb`、`psi_q_Wb` 及 `torque_Nm`。来源侧车增加 `reference_kind`，取 `measured`、`fem` 或 `synthetic`，并声明 `torque_convention: electromagnetic_total_Nm`。如有上游 NPZ，保留其哈希 `upstream_npz_sha256`。评分核对机型、极对数、dq 约定和相序，报告温度是否相同、不同或未知。数据独立性和测量来源由记录与提供方证据支持，文件校验覆盖已声明的来源身份。[两档定速验收](p8-two-speed-capture.md)可从采集窗口生成带原始来源哈希和仪器误差界的参考，并为相序未知的公开拟合来源登记独立相位对齐证据。

评分协议登记拟合摘要的 `fit_summary_sha256`、参考 NPZ 的 `reference_sha256`，以及 `limits` 内的四项正数预算 `flux_rmse_wb`、`flux_max_wb`、`torque_rmse_nm` 和 `torque_max_nm`。在查看误差前保存协议。

```sh
python benchmarks/p8_evaluate_independent_reference.py \
  --fit-dir outputs/fit --train splits/train.npz --validation splits/validation.npz \
  --reference reference.npz --protocol protocol.json --output outputs/independent-reference
```

评分只在正向训练凸包内调用上游 GradNet，用 `1.5 p Im(i conj(ψ))` 计算角度平均模型的电磁转矩。报告保存四项数值门槛与覆盖判据，另列磁链直接换算与原参考转矩的差值。域外点保留在 `predictions.npz`，其预测为空值。若有点超出覆盖或任一预算失败，`summary.json` 与逐点数据仍然发布，命令出口为 1。

## Baldor 实测模型对照独立有限元

这次复跑固定实测拟合摘要、原有两类数据哈希和标幺预算。选择 FEM 和实测网格共有的 121 个额定电流点。实测文件只提供电流坐标用于选点，参考磁链、转矩都取自 FEM 的 30 个电角度样本均值。FEM 的 `tau_m` 为每极对电磁转矩，平均后乘以 2 得到总转矩。[上游数据单位](https://github.com/Aalto-Electric-Drives/motulator-gradnet/blob/940d3b2daf3abd3ecca157f93cf4cc5363f5bb80/README.md#usage) · [冻结预算](../benchmarks/p8-baldor-independent-fem.json)

| 指标 | 121 点结果 | 冻结预算 | 判定 |
| --- | ---: | ---: | --- |
| 磁链 RMSE | 95.03 mWb | 19.93 mWb | 失败 |
| 磁链最大误差 | 136.30 mWb | 49.81 mWb | 失败 |
| 转矩 RMSE | 1.359 Nm | 1.485 Nm | 通过 |
| 转矩最大误差 | 2.931 Nm | 4.455 Nm | 通过 |

121 点全部落在正向训练凸包内。相同或 q 轴镜像的电流坐标在训练和验证集中分别有 67 和 22 个。由参考磁链直接换算的转矩与原 FEM 转矩的 RMSE 为 0.080 Nm。联合评分失败，报告保留各项目结果和未知温度状态。P8-E 独立实测验收待取得同机试验的转矩证据。

在 120 个非零电流点，磁链误差沿电流方向与垂直方向的 RMS 分别为 79.12 和 52.78 mWb，由 `(ψ预测 − ψ参考) conj(i) / |i|` 的实部和虚部分别计算。电磁转矩公式只使用垂直于电流的磁链分量，磁链向量误差与转矩误差因此需要分别验收。

```sh
python benchmarks/p8_baldor_independent_fem.py \
  --upstream-root /path/to/motulator-gradnet \
  --measured-run outputs/p8-baldor-measured-holdout \
  --cross-protocol benchmarks/p8-baldor-cross-source.json \
  --protocol benchmarks/p8-baldor-independent-fem.json \
  --output outputs/p8-baldor-independent-fem
```

先按[实测留出协议](p8-baldor-measured-holdout.md)取得固定拟合。脚本保存参考 CSV、元数据、转换后的 NPZ、评分协议与 `comparison/`，并按评分结果退出。重复运行的参考 NPZ、预测 NPZ 和评分摘要逐字节一致。
