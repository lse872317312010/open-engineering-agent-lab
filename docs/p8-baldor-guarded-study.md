# P8 Baldor 实测磁图的受保护仿真与特性筛查

本研究以[额定区空间留出](p8-baldor-measured-holdout.md)通过的正反向模型为输入。运行入口核对拟合、最终留出和冻结分组之间的哈希与误差预算。使用各自的训练点凸包与声明范围的交集守护磁图。凸包描述发布表的几何覆盖，额定电流来自上游铭牌。研究只在软件仿真内执行，额定区重建证据的范围沿用原协议。

[冻结配置](../benchmarks/p8-baldor-guarded-study.json)沿用上游 Baldor 示例的 `0.63 Ω`、`0.05 kg·m²`、`540 V` 直流母线和 `4 Hz` 转速环带宽。电流参考限幅和测量训练空间的电流检查均采用 `12.4451 A` 峰值。已有留出 RMSE 预算同样用于验证组的启动前检查。负载阶跃和转速指令为仿真工况。[上游 Baldor 电驱示例](https://github.com/Aalto-Electric-Drives/motulator/blob/9971fcb77a08cc8d1f1603554a047ff5a59291e9/examples/drive/flux_vector/plot_6kw_pmsyrm_gn_fvc_meas.py)

冻结静止、正反转、较高转速、正反向负载阶跃，以及缩窄 q 轴磁链的反例。各用例记录首次越界、初始化、RK45 内部评估和最终轨迹。运行结束后报告数值覆盖与退化。上游逆图构造从零磁链试探。若零磁链在训练域外，单独记录原构造拒绝，并只用几何域内的 d 轴区间和 SciPy 的 Brent 法求零电流磁链，再由上游类接入两张磁图。

初轮使用额定电流作为控制参考上限。上游在线参考生成器在初始化电压约束状态时给纯 d 轴电流加了 q 轴扰动，第一条拒绝记录为 `(-12.44507935, 0.00124451) A`。复核组在读取其轨迹前固定参考上限为额定的 95%，7 个工况及训练凸包和额定电流保护仍沿用初轮定义。该组用于检验显式控制余量。

静态数值筛查采用 `0.5 A` 的额定圆内电流格点。导出上游磁链和雅可比，检查两张独立拟合图的往返残差、增量电感对称性、特征值与三种中心差分步长。转矩采用无空间谐波的 `1.5 p Im(i conj(ψ))`，电压采用理想平均逆变器、电角速度 `p ω_m` 和稳态 `u = R i + j p ω_m ψ`。MTPA 与 MTPV 优先调用上游 `ControlLoci`。MTPA 另逐点与固定角网格上的转矩扫查对照，MTPV 保留域外探针，电压约束下的转矩只报告采样结果。

## 受保护仿真结果

逆图原构造在第一条 `0 + j0 Wb` 查询被拒绝。域内 Brent 法的括区间为 `[0.08458, 0.91398] Wb`，求得逆图零电流磁链 `0.483134 Wb`，剩余电流约 `2.84e-12 A`。正向模型在零电流处为 `0.478332 Wb`。初始化保留了两者的差异，电机状态与在线控制器采用逆图的零电流磁链。

| 参考上限为额定的 95% | 时长 | RK45 端内评估 | 保存末端转速 | RK45 最大电流 |
| --- | ---: | ---: | ---: | ---: |
| 静止 | 0.08 s | 4,480 | 0 rad/s | 0.174 A |
| 正向 / 反向 50 rad/s | 0.20 s | 各 11,207 | ±49.411 rad/s | 11.936 A |
| 正向 125 rad/s | 0.30 s | 16,807 | 123.752 rad/s | 11.993 A |
| 正向 / 反向及同向阻碍负载 | 0.25 s | 各 14,007 | ±49.711 rad/s | 11.936 A |

以上六例的原始评估状态均在训练磁链凸包和声明电流半径内。缩窄 q 磁链的反例在第 570 次 RK45 评估处被拒，`ψq = 0.01169 Wb`，该次未调用上游磁图。全部七个满额参考上限工况保留初始化拒绝。由保存的磁链和电流重算电磁转矩与上游结果一致，保存样本角动量冲量余额最大差约 `7.60e-5 N·m·s`。

## 采样特性结果

- 电流圆内的 1,941 个格点均能计算正向磁链，且预测磁链全部落在逆图训练凸包内。电流往返误差为 0.439 A RMS，80 点的反算电流离开额定圆。67 个额定训练磁链点中，59 点的反算电流仍在额定域内，其磁链往返误差为 0.01747 Wb RMS。
- 增量电感矩阵最小特征值为 16.85 mH。在全部格点，0.01、0.001、0.0001 A 中心差分的最大分量差依次为 `1.60e-7`、`1.60e-9`、`1.78e-11 H`。结果用于核查雅可比实现和模型结构。
- 上游 MTPA 求得 25 点，峰值转矩 32.04 N·m，与固定角度扫查的转矩最大差 0.00058 N·m。MTPV 的 25 个尝试均被逆图域保护拦截，第一条探针约为 `j0.2073 Wb`。报告保留这条缺口。稳态电压约束结果是已支持网格点中的最大采样转矩。

对 motulator 0.25 的 MTPV 根搜索初始角度 `π/2` 与 `π` 单独检查时，两个端点各有 `0/25` 个磁链输入落入逆图训练凸包。`mtpv_initial_brackets` 记录各端点的支持计数，当前磁图需要补足该方向的数据覆盖才能采用这条上游离线求解路径。

上游 `compute_mtpv_current` 以电流幅值为输入，仅使用正向磁图与雅可比。在等间距的 25 个正电流幅值上，两端点均在电流域内，25 次求解均返回无括根。报告单独记录 `mtpv_current_indexed_probes`。该结果描述 motulator 固定括区的返回状态。[厂家计算工况与采样包络](p8-baldor-vendor-envelope.md)

## 复现

先完成[实测表额定区空间留出](p8-baldor-measured-holdout.md)，再使用同一 Python 环境执行。

```bash
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_guarded_study.py \
  --measured-run outputs/p8-baldor-measured-holdout \
  --protocol benchmarks/p8-baldor-guarded-study.json --output outputs/p8-baldor-drive
MPLBACKEND=Agg OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python benchmarks/p8_baldor_magnetic_characteristics.py \
  --measured-run outputs/p8-baldor-measured-holdout \
  --protocol benchmarks/p8-baldor-guarded-study.json --output outputs/p8-baldor-maps
```

前者为两组工况保留所有配置、日志、审计记录和成功轨迹。后者导出 `characteristics.npz`、模型派生磁图、MTPA 和电压约束采样图。原实测留出和 FEM 跨来源失败继续保留。
