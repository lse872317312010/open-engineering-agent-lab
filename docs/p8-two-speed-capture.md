# P8 两档定速台架验收

这条流程把同一台电机两档定速的同步 dq 窗口减为磁链参考，再用冻结的模型和预算评分。归档包含原始采集表、采集元数据、验数协议、逐点结果、参考 NPZ 和评分证据。Baldor 的合成回放覆盖 121 个额定工况和正反转采样，包含一次温漂拒收演练。

## 台架采集

1. 固定电机、接线、转子电角度零点、温度设定点和目标电流清单。试验前确定配对容差、仪器误差界和模型验收预算。记录同型号样机标识、采集程序版本和使用的校准记录。
2. 到达稳态后，按同一转子角度基准同步采集端电压、电流、实际有符号转速和温度。用整电周期窗口求 dq 均值，每个电流目标保留同一旋向但速度不同的两档。端电压使用线对中性点的峰值 dq 约定。若来自逆变器重建，记录压降和时序补偿及其误差界。
3. 记录每档温度下的每相电阻及测量或换算方法。若进行转矩验收，记录同步整机电磁转矩。使用轴端转矩时，由试验方记录从轴端到电磁转矩的带符号机械损耗修正及仪器误差界。
4. 采集后将原始 CSV 和元数据的 SHA-256 登记到协议。拿到合格的 reference NPZ 后，将其与模型摘要的 SHA-256 登记到评分协议，随后运行冻结评分。

CSV 表头如下，每个 `point_id` 恰好两行，`window_id` 在整批内唯一。转矩列可用于联合验收，磁链单项采集可省略该列。电流和电压按峰值标定，速度为有符号机械 rpm，电阻单位为欧姆。每档窗口均值是脚本的直接输入，原始波形及窗口索引随采集归档。

```csv
point_id,window_id,id_A,iq_A,ud_V,uq_V,speed_rpm,winding_temperature_C,rs_phase_ohm,torque_Nm
```

采集侧车沿用[开放点表元数据](p8-open-point-import.md)，`temperature_c` 填本批绕组温度设定点。`phase_sequence` 取 `abc` 或 `acb`，`reference_kind` 按来源填 `measured` 或 `synthetic`。另填 `acquisition_id`、`window_definition`、`angle_reference`、`voltage_basis`、`resistance_basis`。提供转矩时填 `torque_basis`，并声明 `torque_convention: electromagnetic_total_Nm`。

以下协议数值用于合成回放，实际试验按校准和任务预算制定。`voltage_v` 与 `current_a` 是每档 dq 矢量的绝对误差上界，其余误差是相应标量的绝对上界。

```json
{
  "capture_csv_sha256": "<raw CSV hash>",
  "capture_metadata_sha256": "<capture JSON hash>",
  "targets_current_dq_a": {"P001": [-2, 4], "P002": [0, 4]},
  "limits": {
    "min_speed_separation_rpm": 400,
    "max_current_mismatch_a": 0.015,
    "max_target_current_error_a": 0.010,
    "max_temperature_mismatch_c": 0.50,
    "max_temperature_deviation_c": 1.0,
    "max_flux_instrument_bound_wb": 0.002,
    "max_torque_mismatch_nm": 0.20
  },
  "instrument_error_per_window": {
    "voltage_v": 0.025,
    "current_a": 0.003,
    "speed_rpm": 0.15,
    "temperature_c": 0.10,
    "phase_resistance_ohm": 0.001,
    "torque_nm": 0.030
  }
}
```

## 反算与评分

每个工况按有符号转速排序，计算 `ωₑ = 2π p n / 60`，再由稳态电压差求 `ψ = [(u₂ − R₂ i₂) − (u₁ − R₁ i₁)] / [j(ω₂ − ω₁)]`。两档共有的 dq 电压偏置在差分中抵消。通过配对检查后以两档电流均值作为参考坐标，转矩保留两档原始电磁转矩的平均值。

仪器误差按最坏方向传播。令 `eᵤ、eᵢ、eᴿ` 为每档仪器界，分子误差上界 `Eᵤ = Σ[eᵤ + Rₖ eᵢ + eᴿ(|iₖ| + eᵢ)]`。两档总电角速度误差界为 `Eω`。磁链仪器界为 `(Eᵤ + |ψ| Eω) / (Δω − Eω)`。验数同时检查目标清单、旋向、可确认的速度差、电流和温度匹配、相电阻，以及可选的转矩一致性。

稳态差分依赖两档的磁状态等价。电流和温度通过配对容差约束，磁链随速度变化、铁耗与速度相关的逆变器误差需用实际台架复查。用同一电流点的第三档速度组成另一独立配对，可以检验两个速度区间得到的磁链是否一致。导出的仪器界只覆盖协议中列明的量；同机及同状态的证据由原始记录归档。

```sh
python benchmarks/p8_reduce_two_speed_capture.py \
  --capture capture.csv --metadata capture-metadata.json \
  --protocol capture-protocol.json --output outputs/capture-reduction
```

合格后生成 `reference.csv`、`reference-metadata.json`、`reference.npz` 和逐点 `summary.json`。预算超限会使整批退出为 1，输出保留逐点拒收报告。文件身份、字段或目标清单不合法时，入口报错并阻止参考产出。元数据携带原始采集哈希、观测温度范围和整批保守仪器界。

联合评分沿用[独立来源协议](p8-independent-reference.md)。参考携带仪器界时，评分按每点误差模长加减仪器界生成区间，并要求 RMSE 和最大误差的上界均满足预算。原 Baldor 拟合来源没有公布相序。为保留真实接线记录，评分可读取冻结的 `phase-alignment.json`。其中写入 `fit_summary_sha256`、`reference_sha256`、两份材料的 `fit_phase_sequence` 与 `reference_phase_sequence`，以及 `rotor_d_axis_evidence` 和 `positive_q_torque_evidence` 的实测记录编号或校准依据。将对齐记录的 SHA-256 登记为评分协议的 `phase_alignment_sha256`，评分时传入 `--phase-alignment phase-alignment.json`。可用空载反电势和小幅正 q 转矩试验确认坐标方向。相序已明确的两套数据按原有一致性检查比较。

## Baldor 复跑结果

固定前一轮独立 FEM 的 121 点作为种子。在 ±350 和 ±800 rpm 同旋向配对中，引入共模 dq 偏置、每档电阻差和有界仪器扰动。保留 FEM 电磁转矩来源，采样及对齐记录均标记为合成。

| 检查 | 实际结果 |
| --- | --- |
| 合成采集验数 | 121/121 对合格，全部进入训练凸包内评分 |
| 反算磁链对 FEM 种子 | RMSE 0.409 mWb，最大误差 0.660 mWb，全部低于各自仪器界 |
| 合成参考整批仪器界 | 磁链 1.519 mWb，转矩 0.030 Nm |
| 单点额外注入 2 °C 温漂 | 120/121 对合格，整批拒收，保留 P001 的温度判据 |
| 实测 GradNet 对合成参考 | 磁链 RMSE 上界 96.50 mWb，超 19.93 mWb 预算。转矩 RMSE 上界 1.384 Nm，通过 1.485 Nm 预算 |

先按[已冻结的 Baldor 独立 FEM 与拟合流程](p8-independent-reference.md#baldor-实测模型对照独立有限元)得到输入目录，再运行回放。

```sh
python benchmarks/p8_replay_baldor_two_speed_capture.py \
  --fem-run outputs/p8-baldor-independent-fem \
  --measured-run outputs/p8-baldor-measured-holdout \
  --output outputs/p8-baldor-two-speed-replay
```

`nominal/` 和 `temperature-drift/` 包含完整输入及结果，`nominal/comparison/` 保留真实 GradNet 推理的逐点结果。合成回放完成了软件验收。P8-E 的同机实测验收仍待台架定速原始记录、相位对齐和独立电磁转矩。
