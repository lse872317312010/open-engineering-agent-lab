# T3 · 相电流、有限母线与速度跟踪

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-phase-limits) · `model_simulated` · Python 3.12

本轮研究两个不同的问题。转轴能否朝目标方向跨过首个 15° 机械角？即使跨过，最后 200 个速度采样值能否留在误差带内？保留上轮速度、相电流和物理平衡门槛。用 `contract.json` 在实现前登记控制器、工况和起步诊断。偏移组跨越后仍跟踪失败，故在计算末段必要条件前另登记 `window-contract.json`。

## 模块与输入

- `limits.py` 调用上轮的采样和桥臂仿真。1 ms motulator 速度 PI 可选择在转矩限幅前加入 −T(θ̂, 0, 0)。θ̂ 来自 18 位编码器，留出组用原半拍预测。前馈只访问同一张公开电机场表的零电流切片。PI 带宽参数 100 rad/s，q 轴指令限制 ±0.88 A。两策略共用限幅与抗积分饱和。
- Hu FSCD（DOI 10.1109/TTE.2025.3619989）双字电流环每 50 µs 调用，motulator 两个半载波连接带死区的逆变器、有限母线、SPMSM_001 静态 xFEMM 场表、负载、自由轴和绕组温度反馈。保持历史依赖和许可证。角度前馈与速度工况是本项目扩展。
- 5 工况 × 2 策略 × 每段开关驻留 1 或 2 次积分。41 ms，1 ms 阶跃，末 200 个真实轴速端点 RMS ≤ 0.12 rad/s、绝对峰值 ≤ 0.20 rad/s，所有积分端点 |iabc| < 0.95 A。两档均须通过。留出组在其他工况完成后运行。
- `audit_limits.py` 重建传感器、PI、前馈、双字命令与逐段物理量。独立以转矩、负载与摩擦做功核对动能变化，绝对误差上限 10⁻⁷ J。`verify_records.py` 对照上轮两条反转原始记录，变更 14 个通道做拒绝测试，并用独立平衡三相样本核验转矩上界。

## 读数与判断

| 工况 | PI 速度 RMS | 加前馈 RMS | 两档联合验收 |
|---|---:|---:|---|
| 反转 52.30° | 17.3511 | 16.5010 | 两者折返，均未通过 |
| 反转 59.50° | 1.9445 | 1.7050 | 两者越过 15°，均未通过 |
| 正向短行程 | 0.1922 | 0.0306 | 仅前馈通过 |
| 反向短行程 | 0.1932 | 0.0349 | 仅前馈通过 |
| 留出短行程，55 °C，750 ns 死区，半拍延迟 | 0.2112 | 0.0384 | 仅前馈通过 |

表中为每段两次积分的 rad/s。留出验证了同一场表下的新工况。三次短行程均小于 0.5°，不能外推至连续转动或场表失配。

**起步**。`envelope.py` 沿 15° 机械角逐段以三次 Bernstein 控制值和电流单元双线性插值包络转矩。先放宽为 dq 矩形，再交三相带，最后由母线充电速率和 q 轴磁链积分限制零电流起步。假定平衡相电流全程 ≤ 0.95 A、R ≤ 0.45 Ω，Vdc ≤ min(13.9, 10.8 + 0.95t/80µF) V。有时间上界的区间才收紧母线条件。20 和 100 格/度配合 24 和 120 个 d 轴分段，均低于 −1 µJ 才排除单向跨越。原反转起点的上界为正，尚无可达结论。按两条细步长记录截取状态，从此刻起放开母线并允许瞬时改电流，首次能排除单向跨越的**已查时点**分别是 2 ms 和 5 ms，未求精确分界时刻。

**跟踪**。`speed_window.py` 允许任意电压。由相邻采样与转矩上界推得连续偏差 D。对任意 90° 周期内起点，取最短行程内确定包含的整格，计算每一子弧上的必需净功，再取各起点最有利值。若两档均比允许动能跨度 2J|ω*|D 多 1 µJ 以上，则这一模型及连续相限下无从维持原峰值带。−10 rad/s 的细网格需至少 17.67 mJ，允许约 9.08 mJ。正转两档有分歧，保留不确定。端点相电流审计本身无法保证连续相限。数值界只适用于登记的插值、转动惯量、阻尼与恒载，未做严格区间舍入证明、在线瞬态场求解或台架验证。

## 复现

在仓库根目录执行 `python experiments/hu_limits/bundle_limits.py check experiments/hu_limits/evidence` 可核对源文件和包索引。解压 `experiments/hu_limits/evidence/replay.zip` 到新目录后，在解压根目录执行以下命令。运行只需要包内源码与指定 Python 依赖。

```sh
sha256sum --quiet -c SHA256SUMS
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python experiments/hu_limits/test_limits.py
python experiments/hu_limits/test_window.py
python experiments/hu_limits/limits.py check expected
python experiments/hu_limits/verify_records.py expected --parent parent
python experiments/hu_limits/limits.py run rebuilt --jobs 3
python experiments/hu_limits/limits.py audit rebuilt
python experiments/hu_limits/verify_records.py rebuilt --expected expected
```

`expected/manifest.json` 绑定合同与原始波形，`report.json` 保存两档指标和判断。复算允许跨平台的微小数值差异，要求逐工况判定、事件和物理诊断一致。所有结果只供模型评审。
