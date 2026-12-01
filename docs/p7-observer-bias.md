# SPMSM_001 周期转矩观察器的相位偏差

使用同一电磁场表和转矩包络模型。19 ms 制动电流建立时间、0.65 周期反馈增益、幅值不变 dq、电流 PI、逆变器、负载及热回路沿用 96 ms 工况。唯一处理变量是观察器每完成一个 15° 窗口后，从估算均值扣除的固定偏差。角度来自已采样的编码器，实时控制不使用验证轨迹的真实转矩。

## 标定与核验

从直接给定工况（0.28°、0.042 N·m）最先完成的六个绝对编码器窗口标定，窗口终角为 30°、45°、60°、75°、90°、105°。覆盖 90° 机械角，等于本机一个电周期。每个系数 b = 原估算均值 − 同一时间窗电磁场均值，单位 N·m。窗口结束时按终角对 90° 取余，再从均值扣除 b，送入原反馈公式。q 轴限幅、采样和 PWM 逻辑保持原设置。初始场表与包络的 SHA-256 和训练 horizon.json 的 SHA-256 写入标定表。单位、机械角与电角度及 q 轴电流的约定沿用项目 Sul 知识约束。

每组实际运行原、修正两条独立闭环轨迹。独立回放用电流、编码器、直接积分及六个固定系数重建控制日志。首个更新前的开关和控制记录逐行比较。评价只比较成对覆盖的完整窗口。观察器误差是估算值减同窗实际值。周期跟踪误差从请求角起算，与 −120 mN·m 目标比较，每个完整周期等权。以下 RMS 单位均为 mN·m。

| 初始机械角 / 负载 | 估算误差 RMS（原 → 修正） | 实际周期跟踪 RMS（原 → 修正） |
|---|---:|---:|
| 0.28° / 42 mN·m | 9.472 → 0.091 | 9.51 → 8.16 |
| 5.28° / 84 mN·m | 9.142 → 0.124 | 21.92 → 20.34 |
| 7.78° / 63 mN·m（新增） | 9.420 → 0.222 | 21.67 → 20.40 |
| 10.28° / 42 mN·m | 9.455 → 0.135 | 12.31 → 11.00 |

四组均没有主桥封锁，周期跟踪 RMS 改善，96 ms 冲量绝对误差在四组中均略增。故意分开报告估算精度、周期跟踪与整个制动窗的实际减速。标称修正工况积分步长减半后，估算误差 RMS 从 0.09062 变为 0.09054 mN·m，末轴速从 20.88217 变为 20.88218 rad/s。标定与验证使用相同场表，验证范围为 26 rad/s 初速、此电机与这些工况。对样机应用仍需测得真实转矩和编码器相位。

## 可复现实验

在完整包根目录运行。新输出路径会保留本次模型、有效协议、控制拍、开关、热与能量日志。

```bash
bash brake-horizon.sh outputs/learn --brake-ramp-ms 0 --initial-angle-deg 0.28 --load-nm 0.042
PYTHONPATH=src .drive-runtime/venv/bin/python benchmarks/p7_observer_bias.py outputs/learn outputs/bias.json
bash brake-horizon.sh outputs/before --initial-angle-deg 7.78 --load-nm 0.063
bash brake-horizon.sh outputs/after --initial-angle-deg 7.78 --load-nm 0.063 --observer-bias outputs/bias.json
PYTHONPATH=src .drive-runtime/venv/bin/python benchmarks/p7_bias_validation.py outputs/before outputs/after outputs/scores.json
```

model/observer-bias.json 是本次发布的固定标定表。信号包包含训练记录、四组前后配对和一条半步长复核的全精度 horizon.json、有效协议、控制拍、观察器更新与热记录。网页可导出每组观察窗与各工况的汇总 CSV。网页连续波形显示 1 ms 网格，全精度审计按开关驻留积分。
