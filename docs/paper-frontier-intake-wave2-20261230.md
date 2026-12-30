# 第二轮前沿论文输入与限定验证（2026-12-30）

本批九个新 DOI 记录存放在
[`research/paper-intake/frontier-dec30-wave2-discovery.json`](../research/paper-intake/frontier-dec30-wave2-discovery.json)。
该文件是发现元数据，不是可执行模型示例；独立放置以避免无关物理报告流水线被发现清单触发。
与第一轮 12 条、既有 60 篇工作台分开统计。

```sh
PYTHONPATH=src:. python -m oeal paper-discover --offline \
 examples/paper/hu-discovery.json examples/paper/motor-control-discovery.json \
 examples/paper/drive-control-discovery.json examples/paper/drive-observers-discovery.json \
 examples/paper/frontier-dec30-discovery.json \
 research/paper-intake/frontier-dec30-wave2-discovery.json --output /private/new-queue.json
```

基准 `83b1d5979d25245c1b502a1c8b1b190599795238` 上实测 64 个元数据候选，
零拒绝、失败和跳过，两次输出字节一致。九条新增均有可读确切正文或明确标记的作者稿/预印本。
以下是根代理独立运行过的有限范围结果，不代表原论文整体、原作者同工况或独立真机验收。

| DOI | 限定结果和未决条件 |
| --- | --- |
| 10.2528/PIERB26011701 | LO-DPCC，21 条轨迹/8008 固定速周期，独立精确电流解误差 4.70e-10 A；原文 Eq5/6 误差映射与前馈时序争议，保留 1 条合成保护停止。 |
| 10.48550/arXiv.2608.14937 | Pozo Fortunić 等预印本 v1，72 条/10080 周期；物理修正候选独立端点 1.54e-12 A；字面公式反例，正文缺实验章节，非关节全系统复现。 |
| 10.3390/electronics14224542 | ST-MFCC，30 条/6000 周期，独立精确端点 3.09e-10 A；Eq14 与 Eq16 审计，原作者增益/时序及自适应参数不完备。 |
| 10.3390/en18112894 | LC-ADRC，1200 频点 + 3200 行独立数学参考；部分原文裕度近似，其他差异保留；当前没有完整 LC 原生滤波端口植物。 |
| 10.1109/IECON58223.2025.11221072 | Bauer 两节点润滑剂温度观测器，一份确切 86401 行作者数据，四路 × 86400 步，未知初温 MAE 从 6.351 K 到 1.563 K；用实测摩擦功率，非原文完整摩擦/KF/Table II 复现。 |
| 10.1109/ICIT63637.2025.10965256 | Bauer 摆线传动误差 15 份原始 CSV，1559099 点，12 校准+3 独立留出，正向周期去偏置 RMSE .027951 mrad，完整 .051482 mrad；21 编译组件，75 点独立差 2.17e-19 rad。未复现全 224+19 工况或关节闭环。 |
| 10.15607/RSS.2026.XXII.159 | NeuralActuator 作者公开 1950 行，542 留出中437 有效；独立 force-x 线性诊断 MAE .5015 N。不是原 Transformer、关节转矩或闭环。 |
| 10.1007/s10846-025-02303-7 | SCARA 摩擦 8815 点独立高精度参考、耦合虚功1000点，最大分别2.84e-14 Nm和1.78e-15 W；原始数据许可/内容尚未获得，完整原生耦合机制未确认。 |
| 10.1109/ACCESS.2025.3609303 | Hsu observer FFT：11 条原生轨迹/22272 周期；分开 −90° 与 −3 dB，保留相位折叠、电感减半不稳定及原文单位问题。 |

## 可复用入口（均限定范围）

- [Hsu FFT delay benchmark](frontier-hsu-fft-delay.md)：只认可明确的 coherent-bin 输入、独立已知延迟域、非弱激励、增益和稳定性边界。不得将作者所报 −90° 带宽解读为 −3 dB。
- [Bauer lubricant observer holdout](../benchmarks/bauer_lubricant_observer.md)：操作者提供确切公开原始 CSV，文件身份、输入时钟与符号约定、原生 RK4 与独立闭式 ZOH、结果完整性均核查。仅一个独立实测留出，不自动注册为全部热网络或原论文完整观测器。

报告不提交原始作者文件、运行波形或其他受限资料。源码/参数歧义不得由未经证实的解释静默替换；真实缺失状态与失败记录始终保留。

## 后续两个作者数据实验入口

- [Bauer transmission-error subset](../benchmarks/bauer_transmission_subset.md)：仅使用经字节身份核验的15个原始CSV，12个正向辨识条件训练、3个独立留出；严格区分周期误差与DC柔顺性。原生模型编译算术通过，不代表完整关节闭环或作者全部试验。
- [NeuralActuator force-x diagnostic](../benchmarks/neuralactuator_force_diagnostic.md)：操作者提供准确作者提交的四个CSV和schema，仅训练两条明确训练轨迹；留出独立，未测量哨兵不计误差，原生编译与独立标量计算一致。独立诊断不等同Transformer或真实执行器扭矩。

## 独立二次审计：端口/时序组件与模型边界

- `benchmarks.frontier_delay_audit` (`python -m benchmarks.frontier_delay_audit --output /private/new-export`)：LO-DPCC、ST-MFCC、Pozo v1 的九个源绑定规格转录放在 `research/paper-intake/frontier_delay/`；两个量纲不成立的规格明确拒绝。独立复核 36 条受限固定速分支、38766 个物理区间、1465 个 CLI 映射时刻，113 个可比文件字节一致；不是论文原作者整机、关节或硬件验收。
- [SCARA source-scoped port study](../experiments/boschetti_scara/README.md)：使用现有编译器、study 与证据账本检验两种传动比方向、摩擦坐标、虚功与读图。不引入平滑或编造温度参数；独立复跑21个CSV共1490行（18个原生端口计算、18个独立参考、其余为辅助读图、代数扫描与反例）。完整动态植物/闭环与硬件均未准入。
