# 同一个关节 FMU：Simulink / FMPy 主机试验

Open Lab 负责编排、实验规格和证据。某项实验所需的 MATLAB/Simulink 能力可用时
优先用它；不具备能力、且开源途径覆盖所需语义时才用开源后端。开源基线持续可跑，
也可在两者均可用时做独立对照。明确指定 Simulink 或专用工具箱的实验不能静默替代。
安装、授权和平台缺失与实际仿真失败分开记录；数值或一致性失败不转成开源通过。
本试验没有把一个可选主机注册成通用后端，原有 FMI 接入和必需检查保持不变。

## 要验证什么

复用 `benchmarks/validate_joint_fmi.py` 构建现有 Linux x86-64 FMI 2.0 Co-Simulation
关节模型。FMPy 与 MATLAB R2026a/Simulink 在同一提交上运行同一个 SHA-256 的
`oeal-joint.fmu`。不需要源码重写、FMU 导出、MATLAB Engine、Simscape、Coder 或 WSL。
只尝试公开仓库 GitHub-hosted runner 的 [官方 MATLAB CI](https://github.com/matlab-actions/setup-matlab)，
不假设用户许可证；私有仓库不触发这里的 Simulink job。

- 用 5 µs 通信步长，运行 1.5 ms。输入 q 轴 +1 V 方波保持 `[50,250)` µs，其他输入为零。
- 比较 301 个不插值、不移位的时间点、输入边沿、`id`、`iq`、轴转矩。每个状态的
  同二进制绝对差门槛为 `1e-8`（A 或 N·m），不是物理精度定义。
- 分别再跑一次故意延迟 50 µs 的输入。正确脉冲在 100 µs 的 `iq` 约 61.875 mA，
  延迟脉冲应为零；要求两主机各自同工况一致，并拒绝把相移后的结果当作正确时序。
- 输出保留 raw CSV、FMU 和源码哈希、实际 MATLAB 版本与结果；开源证据独立生成。
- 电压、负载转矩和板端热功率分别使用独立零源与显式 `V`、`N*m`、`W` 单位。
  固定试验要求 `SimulationMetadata.ExecutionInfo.WarningDiagnostics` 为空，并记录两次
  仿真的告警数量；数值相等不能掩盖单位告警。

单位设置和告警验收复用 Simulink 官方接口：
[Signal Specification](https://www.mathworks.com/help/simulink/slref/signalspecification.html)、
[SimulationMetadata](https://www.mathworks.com/help/simulink/slref/simulink.simulationmetadata.html)。
`UnitsInconsistencyMsg` 仅支持 `warning` / `none`，因此保留告警并由试验检查实际诊断。

这是**主机时序和单位互操作证据**，同用一个 C 植物，不是独立电机方程验证、闭环 PI
对照、开关级仿真、已验证的 Simulink 专用工具箱支持或实机结论。

## 两个宿主分别验收

CI 先单独构建并发布同一份 FMU、冻结工况与构建元数据。这里仍使用 FMPy 的 FMI
头文件、XML 校验和解包工具，**不执行 FMPy 仿真**。此后 FMPy 和 Simulink 各自只下载
该输入工件，分别运行并检查自己的波形、时钟和脉冲负例。开源宿主的执行失败不会阻止
Simulink 的验证；任何输入、宿主或数值对照失败不得自动切换后端或当作验证通过。
这不是 MATLAB 首选路由器、授权检测或等价回退的验收。

两个宿主通过后才运行一致性检查。它重新校验原始波形、宿主验收记录、构建提交和 FMU
散列，不以结果文件存在等同通过。Simulink 原始元数据必须明确记录两次零仿真告警。
一致性报告的 `passed` 和命令退出状态都须为成功，任何数值超差会保存 `passed: false`。

本地仍支持旧的组合 `prepare --bundle ...` 和历史布局的 `compare --bundle ... --output ...`。
新流程使用 `build-fixture`、`run-open` 和 `check-simulink` 三段；
提供 `compare --fmpy-dir ...` 时会额外比对两份宿主校验记录。归档重算请用 `--report`
写入单独的路径，不覆盖原工件。早期缺少仿真告警字段的归档不能充当新版验收证据。
