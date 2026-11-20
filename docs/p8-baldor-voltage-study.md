# P8 Baldor 母线偏差追查

在[参数扰动](p8-baldor-numerical-study.md)中，`300 rad/s` 指令、`378 V` 母线与高电阻/高惯量组合的 `0.8 s` 末端转速偏差最大。本轮冻结相同转速和外载，在名义、高电阻/高惯量下复跑三档母线至 `1.6 s`。比较 `0.7–0.8 s` 和 `1.5–1.6 s` 区间，区分短时跟踪误差与延长仿真后仍存的偏差。[电压协议](../benchmarks/p8-baldor-voltage-study.json)

由上游返回的理想平均逆变器实际电压、控制器原请求幅值、调制后幅值和采样时钟生成记录。实际线间电压最大差检查应不超过直流母线加 `1 μV`；调制后幅值比请求少 `1 μV` 以上记为受限采样。单独报告磁链参考、转矩参考、速度、母线利用率。由端电压、电流、速度和转矩计算电输入、定子电阻损失和机电转换功率，并用 `1.5 ∫ Re(conj(i) dψ)` 估计磁场储能变化，固定端点功率积分差限值为输入能量通量的 1%。这些数值核查以无铁损的理想模型为基础。

## 结果

六个工况都通过电压和能量检查。保存样本的线间峰峰电压至多超过母线 `1.14e-13 V`，归一化能量积分残差最大约 `0.0510%`。378 V、高电阻/高惯量工况在首个窗口末约 `267.0 rad/s`，后一个窗口末约 `299.99999 rad/s`。六个末端均在目标转速的 `6e-6 rad/s` 内。两个观察窗口均没有检测到调制幅值削减，378 V 的末窗磁链参考中位数为 `0.327 Wb`，540 V 则为 `0.468 Wb`。在这组 `1 Nm` 负载和 `300 rad/s` 设置下，低母线主要延长进入稳定跟踪的时间，晚窗内控制器采用更低的磁链参考。

## 复现

```sh
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_voltage_study.py --measured-run outputs/p8-baldor-measured-holdout \
    --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
    --protocol benchmarks/p8-baldor-voltage-study.json --output outputs/p8-baldor-voltage
```

各目录的 `voltage-trace.npz` 以模型与控制器各自的时钟留存原始电压与参考量，并用驱动摘要记录哈希。外层 `summary.json` 包含时窗统计以及分项能量积分。
