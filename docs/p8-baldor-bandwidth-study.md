# P8 Baldor 速度环带宽搜索与工况留出

磁图、在线磁链矢量控制、额定电流保护和 95% 参考电流限幅沿用[守护仿真](p8-baldor-guarded-study.md)。速度环基线为 `4 Hz`。使用上游 Optuna `GridSampler` 搜索八个已冻结的带宽，固定五个训练工况、五个独立保留的仿真工况和数值验收条件。[速度环协议](../benchmarks/p8-baldor-bandwidth-study.json)

在参考阶跃后，用上游控制时钟采样速度。每个工况用归一化绝对转速误差积分评分，分母为评分时段长度乘以目标转速幅值。训练目标取五个工况中最差分数，分数越小越好。候选须完成所有训练工况，无域拒绝，且沿指令方向的超调不超过 `max(2.5 rad/s, 5% × |目标转速|)`。同分时取较低带宽。训练结束先写出包含所有候选成绩及其身份的选择记录，再从该记录进行留出评估。

两个控制器在相同留出工况下对照。通过需同时满足：仿真域审计和超调约束均通过，最差工况积分误差至少下降 5%，单个工况积分误差增加不超过 5%，单个工况保存轨迹中的电流峰值增加不超过 `0.25 A`。会保留每个协议工况及其失败证据。这些是同一磁图与理想逆变器内的仿真工况，物理实验仍需独立测量。

## 结果

40 次训练仿真均完成，八个候选都满足域与超调约束。最差训练积分误差由 4 Hz 的 `0.417436` 降到 12 Hz 的 `0.417158`，故冻结选中 12 Hz。训练阶段的相对降幅约 0.066%。

| 留出工况 | 4 Hz 积分误差 | 12 Hz 积分误差 |
| --- | ---: | ---: |
| 慢速反转 | 0.12908 | 0.10288 |
| 正向助力负载 | 0.17805 | 0.16868 |
| 反向阻碍负载 | 0.22291 | 0.21438 |
| 正向阻碍负载 | 0.34657 | 0.34380 |
| 低母线高速反转 | 0.51423 | 0.51423 |

两组的最差留出分数一致，降幅 `0%`。该低母线高速反转的 10,400 个保存样本中，两组的转速、电流、磁链和转矩数组完全一致。十次仿真均通过域与超调检查，峰值电流最大增量 `0.0154 A`。冻结的最差工况改善条件失败，仍采用 4 Hz 基线。

## 复现

使用同一拟合结果、Optuna 4.5.0 和单线程数值环境。依次执行选择与最终评分；保留最终命令的退出状态及摘要。

```sh
export MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
run_bandwidth() {
  python benchmarks/p8_baldor_bandwidth_study.py \
    --measured-run outputs/p8-baldor-measured-holdout \
    --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
    --protocol benchmarks/p8-baldor-bandwidth-study.json "$@"
}
run_bandwidth --phase tune --output outputs/p8-baldor-bandwidth-tune
run_bandwidth --phase holdout --selection outputs/p8-baldor-bandwidth-tune/selection.json \
  --output outputs/p8-baldor-bandwidth-holdout
```
