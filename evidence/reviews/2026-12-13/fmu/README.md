# 两次同模型跨宿主实验的波形复核

2026-12-13（北京时间）。[T0 审计](../../../../docs/t0-toolkit-audit-2026-12-10.md)记录了
[#104 的固定脉冲试验](../../2026-12-10/fmu/run-48476387365/README.md)。这里复核它的两个后续草稿。
两次运行的输入和宿主产物原本只保留七天，GitHub 标记的过期日均为 2026-12-17 UTC。
本目录保留逐点复算所需的文本。两个草稿和底层选择器均未随本记录合入主线。

| 草稿与源码 | 原运行与作业 | 证据 |
| --- | --- | --- |
| [#111](https://github.com/lse872317312010/open-engineering-agent-lab/pull/111) · [798081a9](https://github.com/lse872317312010/open-engineering-agent-lab/tree/798081a9ff85bcff8b4cc09282651f65987ec18a/experiments/simulink-fmu) | [48509966690](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48509966690) 的四个作业均通过 | 构建工件单独供给 FMPy 与 Simulink，两个宿主各自验收后再[对照](run-48509966690/parity.json) |
| [#116](https://github.com/lse872317312010/open-engineering-agent-lab/pull/116) · [951d971b](https://github.com/lse872317312010/open-engineering-agent-lab/tree/951d971b517cf8ba55c7c9b966a09a493d5da195/experiments/simulink-fmu) | [48597656109](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48597656109) 的四个作业均通过 | [宿主对照](run-48597656109/parity.json)和[指定启动程序不存在时的显式回退](run-48597656109/fallback/host-selection.json)分别记录 |

## 归档时核对的内容

1. 对两次运行各自的输入、FMPy、Simulink、对照报告共八份 ZIP，逐个核对 Actions 记录的提交、运行号、字节数及 SHA-256。原工件 ID、到期时间和哈希见 [provenance.json](provenance.json)。
2. 每次运行内，构建记录、两个宿主回执与对照报告指向同一个 FMU。两次运行的 FMU 容器哈希不同。分别从容器中读取六个同名成员，二进制、模型描述、源码、契约及许可文件的 SHA-256 逐一相同。容器哈希差异的原因未作推断。
3. 按宿主回执验证四份 CSV 和运行信息，在两次运行之间逐字节比较。相同材料只在 [shared](shared/) 保留一份。FMPy 原文件用 CRLF，Simulink 用 LF。目录属性保留原始字节。每次运行自己的回执与报告分开保存。
4. #116 的 [Simulink 作业](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48597656109/job/149335138717) 记录了同进程签出和执行。启动回执只保留非随机字段。另一个 [FMPy 作业](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48597656109/job/149335138527) 明确指定不存在的启动程序，记录 `matlab_missing`。其回退 CSV、时序和宿主回执与 FMPy 基线逐字节一致。未据此推断用户机器的可用许可。
5. 仅读取静态数据，未装载 FMU。按原始行序独立复算后，两个完整对照报告分别与云端记录逐字段相等。

## 冻结条件与结果

5 µs 通信步长，共 301 个采样点。q 轴 1 V 方波在第 10 至 49 拍有效。
延迟组将两个边沿都向后移 10 拍。保留 2 ps 的时间戳容差，不插值、不平移。
同一 FMU 配对的每个通道仍须满足原来的 `1e-8` 绝对误差上限。

| 比较 | 最大 d 轴电流差 A | 最大 q 轴电流差 A | 最大轴转矩差 N·m |
| --- | ---: | ---: | ---: |
| 正常脉冲，两宿主 | 4.87891e-19 | 4.99600e-16 | 4.85723e-17 |
| 延迟脉冲，两宿主 | 4.87891e-19 | 4.99600e-16 | 4.85723e-17 |

100 µs 处，正常脉冲的 q 轴电流约为 0.06187507 A，延迟脉冲为 0 A。
两个宿主都能区分该负例。两次运行各自记录的两次 Simulink 仿真诊断告警数均为零。
此范围只涵盖同一模型的时钟、输入和输出对照。独立电机方程、真实硬件与通用后端切换仍需分别验证。

## 重查留存的数据

在仓库根目录使用 Python 3.10 及以上版本，复用现有 unittest 入口。

```sh
python -m unittest discover -s tests -p 'test_archived_joint_pulse.py' -v
```

[回归测试](../../../../tests/test_archived_joint_pulse.py)复算原始时间序列、延迟负例和逐通道峰值差，
并与两次运行各自的提交、回执及云端报告核对。它也检查记录中的回退分支。
原始 ZIP、FMU 可执行文件和随机调用标识未纳入此目录。工件过期后仍可重查上述波形，
仅凭这些文本无法重新核验原 ZIP 或重新执行 MATLAB 签出。
