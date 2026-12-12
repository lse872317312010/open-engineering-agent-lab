# T3 · 采样抖动与逆变器锁存

[交互时序台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-control-timing) · Python 3.12 · C++17 · model_simulated

## 问题和复用范围

稳速达标时是否仍会漏掉逆变器更新？提前启动计算能否在传感信息可用的前提下恢复原来的闭环轨迹？

在 `e42321a` 先固定试验，在 `83e7061` 建立边界反例，`9d23d8b` 接入仿真，`54d2b4c` 提供独立复核。后续的纯时序扫描在 `6ce529e` 单独登记，`de5cda0` 实现。固定 [三圈实验](../hu_turns/README.md) 的归档摘要，在隔离目录内应用 extension.patch。复用 SPMSM_001 分段二维场表、母线、逆变器死区、绕组热反馈、转轴、motulator 载波与速度 PI、OEAL 电流 PI 和 [Hu FSCD 双指令](https://doi.org/10.1109/TTE.2025.3619989)。本试验的任务调度、取样条件和时序判定属于项目扩展。

沿用三段转子，标称惯量 0.002 kg·m²，速度环跟踪参数 100 rad/s，积分参数 200 rad/s，无角度前馈。C 组初角 142.15°、分段间距偏差 +1.5%、原测量噪声种子 40423。每次 2.043 s，载荷连续重复三次，方向固定。每组含正反转、两种电流环，每开关驻留段 1 或 2 次积分。40 条轨迹不调参。

## 一拍怎样执行

1. 以 kT 为原点，T = 50 µs。编码器固定在 −25 µs。电流 A、B 相与直流母线共同偏移 0、±1.25 或 ±2.5 µs，独立 PCG64 种子 37641，第一拍按初态启动。判定只使用本次采样，控制器仍按标称延迟预测。偏移落在两个积分端点之间时，从左端点复制物理状态，按当前导通状态积分到采样时刻，随后舍弃该副本。主电磁、机械和热轨迹保持原网格。
2. 任务默认在 0 µs 启动，提前组从第 1 拍起在 −10 µs 启动，须等 ADC 的 2.5 µs 转换完成且前一任务结束。常规耗时 12 µs，压力组每 1 ms 刷新速度环时依次消耗 24、25、28、32 µs，每次负载变化后首四拍耗时 32 µs。均为合成压力条件。
3. 前半拍锁存上拍第二字 U2。任务必须严格早于 +25 µs 提交本拍第一字 U1。同一时刻到达按漏更处理，后半拍沿用原 U2，丢弃迟到的 U1。下一拍的 U2 仍须早于 +50 µs 提交。记录发出的字、实际锁存计数、原始拍号与字序，因果电流预测使用实际锁存字。状态更新保留。
4. 沿用独立电路与磁链、动量、轴功、母线及热平衡复核，新增采样子区间校验。物理门槛为 40,041 个连续 200 拍滑窗 RMS ≤ 0.12 rad/s、考核段峰值 ≤ 0.20 rad/s、行程 ≥ 1080°、同向运行及全程子步相峰 < 0.95 A。另行要求时序无漏更。两档都通过才能给出工况通过判定。控制器发出相同数值也不能消除漏更事件。
5. 所有方案用相同的压力组事件时刻对齐，取事件拍及随后四拍组成并集，重叠部分只计一次。比较拍末 dq 电流误差模长的 RMS、整段电流误差、相峰、铜耗与速度误差。两档变化同号且最小变化绝对值大于双方各自步长差之和加 10⁻¹⁰ 时才报告方向。

## 复算

在仓库先安装 benchmarks/hu_recovery/requirements.txt 中的依赖。用 Linux、Python 3.12、GNU patch 和 g++。也可从网页下载主包和五个波形包，解压到同一空目录，从清单校验开始。单工况重算只需主包。

```sh
base=experiments/hu_timing
python "$base/archive.py"
for f in "$base"/evidence/replay.zip "$base"/evidence/*/replay.zip; do unzip -q "$f" -d kit; done
cd kit
sha256sum --quiet -c SHA256SUMS
for f in *.sha256; do sha256sum --quiet -c "$f"; done
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
base=experiments/hu_timing
python "$base/test_clock.py"
python "$base/test_records.py"
python "$base/margin.py" 10000
python "$base/timing.py" single --cell joint-j2000-Cr40423-3ph-i200-2 --full
python "$base/timing.py" rebuilt --jobs 3
python "$base/inspect_timing.py" rebuilt --expected expected/timing
```

每个输出目录须为新路径。每条逐拍 NPZ 保留控制、时钟、传感与通电信息，`--full` 另存 87 个原始通道。参考环境逐数组比较 SHA-256、波形与判定。异平台在最后两行都加 `--portable`，沿用父实验验收包络，时钟与判定逐项一致，输出所有原始数组差异。建包时从仓库用 `python experiments/hu_timing/prepare.py isolated` 展开，再在 isolated 内跑批次，最后回到仓库运行 `python experiments/hu_timing/archive.py --build isolated/rebuilt`，不得覆盖原有证据。

## 观察和限制

40 条物理门槛全部达标。其中 late 与 joint 共 16 条未通过数字时序，每条 1,569 次漏更，含 507 次压线。3 条 joint 各有 1 次指令值恰巧相同，检查了实际字序，仍按迟到计数。例如反转 Hu 粗档第 14480 拍（零基，724 ms）三相比较值同为 [1818, 1162, 2934]。五组各 8 条，每条都按共同事件并集的 7,701 拍统计。

|工况|是否偏移 ADC|计算|提前 µs|最小锁存余量 µs|事件段电流误差 RMS 范围 mA|
|---|---|---|---:|---:|---:|
|fixed|否|常规|0|13|31.711–32.526|
|adc|是|常规|0|13|31.602–32.247|
|late|否|慢任务|0|−7|40.377–41.112|
|joint|是|慢任务|0|−7|40.274–41.136|
|early|是|慢任务|10|3|31.602–32.247|

8 条 fixed 的原 73 项通道摘要与父记录完全相同。early 的 8 条均复原对应 adc 的 84 个非任务时间通道，包括实际锁存与电磁、机械、热状态。joint 与 early 的速度误差变化在四对中均未超过步长分辨能力，事件段电流误差均可分辨地降低。该措施消除了本次注入的漏更，保留 ADC 偏移。

时序扫描仅改变统一的提前量，忽略实机中断抢占和温漂。按 1 ns 整数时钟，严格满足每个截止时刻且转换已完成的闭区间为 7001–20000 ns。只有 0 与 10000 ns 有对应的联合压力闭环仿真。测量抖动、任务负载和单一初角为合成条件，未验证实机最坏执行时间、端部三维效应和热稳态。后续需用独立初角与实测调度分布复核，并纳入器件压降与损耗。
