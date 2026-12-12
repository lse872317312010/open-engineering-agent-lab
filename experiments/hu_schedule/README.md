# T3 · 导入控制任务时钟

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-inverter-thermal#external) · [下载时钟工具](controller-clock.zip) · [下载 v78 模型主包](../hu_device/evidence/replay.zip) · [合成样例与两档原始记录](sample-run.zip)

## 适用问题

同样的输入电流环和速度环，实际调度的取样与计算时刻能否按时更新 PWM？日志导入重放的是任务的时间关系。反馈电流、比较寄存器字、端电压、磁场、温度、轴速都在闭环重新计算。没有实物驱动连接。CSV 来源不做认证，输出始终为 model_simulated。

在 `57def90` 预登记时钟边界和两档验收，`33eb644` 加入反例，`b6f1052` 将时钟接口和复核嵌入只读归档的隔离副本。复用 [v78](../hu_device/README.md) 的全部物理与热反馈模块、工具依赖和许可。只修改输入适配与采样时间表示。原载波格距 125/1024 ns，采样时间乘 1024 后与端点整数计数乘 125 比较。位于两个端点之间时使用原积分器求取该时刻状态副本。主轨迹积分网格不变。额定参数、测量噪声与编码器时钟仍固定。

## CSV 契约

UTF-8 文本，可选 BOM。首行严格为 `k,adc_time_ns,release_ns,compute_ns`。其后连续 40860 行，零基，列值为十进制整数，不带引号、空格或单位。时间单位均为 ns。频率 20 kHz，T = 50000 ns。

|列|含义|
|---|---|
|k|按时序连续编号 0–40859|
|adc_time_ns|电流与直流母线共用的绝对采样时刻，相对于第 0 拍起点。首拍 0，以后须在 kT − 25000 ± 2500 ns 内|
|release_ns|相对 kT 的启动偏移，可负。首拍 0，之后必须等采样转换 2500 ns 完成，并等上个任务结束|
|compute_ns|从启动到控制结果可提交的时间，严格为正，含等待和抢占开销|

提交时刻相对 kT 为后两列之和。恰好 +25000 ns 也算错过 U1，后半拍沿用上拍 U2。达到 +50000 ns、数据未就绪、缺拍或任务重叠均拒绝。启动和提交不等同于绝对 ADC 时刻。日志需先对齐时钟原点，工具不会静默取整、补点或截断。

## 操作

Linux、Python 3.12、g++ 与 GNU patch。下载两个 ZIP 到同一目录，保留文件名。主包校验值在 [契约](contract.json)。将环境依赖安装到独立环境。使用已有日志时跳过生成示例命令。

```sh
unzip -p replay.zip requirements.txt > requirements.txt
python -m pip install -r requirements.txt
python controller-clock.zip --example clock.csv
python controller-clock.zip --check clock.csv
python controller-clock.zip --kit replay.zip --clock clock.csv --out board-run --direction -1 --inner hu_dual
```

`--direction` 取 1 或 −1，`--inner` 取 pi 或 hu_dual。工具使用独立临时目录校验主包、编译、运行粗细两档并执行逐步审计。输出目录必须是新路径。加 `--full` 保存 93 个原始通道。每个 run 产生输入副本、两份逐拍 NPZ、带输入/工具/主包和原始通道散列的 result.json。可在工作台导入该目录中的 clock.csv、result.json 和逐拍 NPZ。物理不通过或 U1 漏更时保留失败结论，生成报告成功不等于联合验收通过。

## 固定参照

使用反转 Hu 双指令，分别运行从 v78 提取的原始时钟和固定的合成压力日程。后者 k > 0 时采样偏移为 (137k mod 5001) − 2500 ns。每 1000 拍的第 219、220、221 拍分别在截止时刻前 1 ns、压线和迟到 1 ns。其他拍任务耗时 12 µs。该算例不代表实测调度。

- 原始时钟在两档均精确复现 v78 热反馈工况 93 个通道及逐拍文件，时序与物理均通过。
- 合成压力日程分别有 40851 拍落在积分端点之间。每档各漏更 82 拍，41 次压线。两档最差滑窗速度误差 RMS 分别为 0.100147 和 0.100112 rad/s。物理通过、时序失败。轨迹与验收摘要保留在 sample-run.zip 和 example.json 中。
- 回放只支持两项采样合用时间的同步任务。异步采样、多队列、超出第二截止时间、目标处理器精度、实际板端表现不在结论内。

### 从源码复核

在本目录运行以下命令。跨环境重跑可在最后一步加 `--portable`，要求时钟与判定一致，报告所有不同的原始通道，并沿用 v78 的数值包络。对应 CI 见 [工作流](../../.github/workflows/t3-clock-input.yml)。

```sh
python pack.py --check
python test_clock_input.py
python verify.py --export original.csv
python controller-clock.zip --example boundary.csv
python controller-clock.zip --kit ../hu_device/evidence/replay.zip --clock original.csv --out baseline
python controller-clock.zip --kit ../hu_device/evidence/replay.zip --clock boundary.csv --out synthetic
python verify.py --baseline baseline --example synthetic
```
