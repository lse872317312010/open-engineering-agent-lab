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

## 固定脉冲试验的窄能力门

这不是全仓后端路由。新入口 `run_pulse.py` 只接收本仓构建的冻结关节包；
不是任意 FMU 执行器，也不把用户提供的散列视作来源凭证。启动前核对构建提交、
散列、采样契约、Linux x86-64 二进制头、FMI 2.0 Co-Simulation 和固定端口顺序、
类型及单位。启动 MATLAB 后，在同一进程实际执行
[`license('checkout', 'Simulink')`](https://www.mathworks.com/help/matlab/ref/license.html)，
加载所需库并检查
[FMU Import 块可取得](https://www.mathworks.com/help/simulink/slref/getsimulinkblockhandle.html)。
`license('test', ...)` 不能证明可用席位。仅记录能力结果，不导出许可证服务日志。

| 行为 | 条件 |
|---|---|
| `--backend auto` 优先 Simulink | MATLAB R2026a 实际启动、Simulink 签出、所需库和块通过；用同一进程跑冻结脉冲，再独立查验波形和零仿真告警。 |
| `--backend auto` 明示回退到 FMPy | 兼容性门已通过，且可执行文件确定不存在，或同一次 MATLAB 调用明确报告 Simulink 未安装/签出未获准，且没有开始仿真的证据。 |
| `--backend simulink` / `--backend fmpy` | 只运行指定宿主；显式 FMPy 不探测 MATLAB。 |
| 拒绝替换 | 格式/时钟/运行版本不合，权限或启动未知、超时、接入报错、回执缺失/矛盾、仿真告警、数值或一致性失败。 |

本地已有正常许可证的 MATLAB 使用 `matlab -batch`；公开仓 CI 继续用 MathWorks
官方 **Run MATLAB Command** 授权路径来执行相同的 MATLAB 入口。CI 另用明确不存在的
可执行文件验证真实 FMPy 回退，并与独立 FMPy 基线比较。现有双宿主一致性检查仍须两个
宿主独立通过；回退结果不能冒充 MATLAB 结果。

```sh
python experiments/simulink-fmu/run_pulse.py \
  --bundle outputs/simulink-input --output outputs/auto-pulse \
  --expected-commit "$(git rev-parse HEAD)" --backend auto
```

输出目录必须是新目录。`host-selection.json` 包含请求、选择、失败/回退原因、阶段和
同一冻结包的身份；`matlab-attempt.json` 绑定本次尝试。成功仍由原有波形、负对照
与警告验收决定，不由启动或回执单独决定。

构建说明、试验时钟、启动回执、告警记录和宿主回执均按 UTF-8 JSON 读取。
同一对象内出现重复字段时立即停止，包括转义后同名的键和嵌套摘要。
若启动状态有歧义，不能据此判定 Simulink 不可用，也不能改用 FMPy。
核对失败时检查原始文件与生成步骤，保留失败记录，不手工选择其中一个值。
