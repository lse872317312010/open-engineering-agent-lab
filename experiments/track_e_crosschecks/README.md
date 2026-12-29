# Track E · 独立复核与归档复算

与 [E 组采样闭环工作台](../../benchmarks/track_e/swarm/README.md) 共用检出守卫、原生模型和四个 DOI。这个入口可以在没有历史 ZIP 的情况下执行短试验。另可提供外部 ZIP，按原始字节检查所选证据。原有 45 个合成工况与本目录的独立复核分开计数。

## 从仓库根目录运行

使用带完整 Git 历史的受审检出。下面两项只需要 OEAL 的基础环境。输出为 JSON，诊断写到标准错误。

```sh
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m experiments.track_e_crosschecks preflight
python -m experiments.track_e_crosschecks smoke --doi 10.3390/machines13070573
```

四篇可用 `--paper zhang`、`liu`、`wang`、`kahsay` 或对应的完整 `--doi` 单选。短试验默认依次执行四篇，各用独立进程。Liu 的开关启动需要 GNU patch。Wang 需要 Pillow。Kahsay 需要 SciPy 和 Pillow。缺少所选研究依赖时命令会报错。Lean 是短试验的可选项。

```sh
python -m experiments.track_e_crosschecks smoke
python -m experiments.track_e_crosschecks smoke --lean
python -m unittest discover -s tests -p test_track_e_crosschecks.py -v
```

历史环境为 CPython 3.12.14（含 XZ）、NumPy 2.2.6、jsonschema 4.26.0、SciPy 1.15.3、Pillow 13.0.0、GNU patch 2.8、Lean 4.29.0 Std，Linux x86-64。逐字节比较可能受平台、库和 Lean 版本影响。Lean 采用仓库 [固定工具链](../../formal/hu-fscd/lean-toolchain)。基础 CI 不强制安装这些研究工具。

## 两份可选外部归档

| 文件 | SHA-256 | 内容 |
| --- | --- | --- |
| `OEAL-E-Crosschecks.zip` | `d191aa50af85ce493f841635bb9c9b8fb48f27862913f56c176f4a855c812527` | 321 个清单成员，168 份新增 CSV，共 725,034 行，另存旧对照与期刊图像出处 |
| `OEAL-E-Closed.zip` | `dc7b3e107eebbf141ee7cbcf3e7ad98b90d7d24d898274dab53e8daddee67bc7` | 186 个清单成员，45 个合成闭环工况及其报告、波形和账本 |

归档由原交付方另行提供。目录名和文件名可变，内容必须与上述摘要一致。下面的 `A`、`B` 指向已有的本地 ZIP。入口离线运行，无需下载图像或解压到仓库。

```sh
A=/path/to/OEAL-E-Crosschecks.zip
B=/path/to/OEAL-E-Closed.zip
python -m experiments.track_e_crosschecks check --archive "$A" --closed "$B"
python -m experiments.track_e_crosschecks smoke --archive "$A" --lean
python -m experiments.track_e_crosschecks replay --archive "$A" --paper wang
```

* `check` 用 Python 3.11+ 标准库核对整包摘要、完整文件清单、历史索引、源码及 DOI 对应关系。可省略 `--closed`。筛选 DOI 只筛选展示结果。若要独立重算两包的历史配对指标，请把两包按原文件名放在同一目录，调用 [原只读审计](archive_audit.py) 的 `python experiments/track_e_crosschecks/archive_audit.py DIRECTORY`。该脚本只读包内数据。
* `smoke --archive` 在当前实际检出上重算选定短试验，逐一比对原 CSV 的表头、指定行数、数据和换行。使用 `--lean` 时同时比对原始形式核查回执。不带归档的短试验只报告本地对照结果和摘要。
* `replay` 要求单选一篇，使用上述历史环境和 Lean。先检验原包，在临时目录中用仓库内已核对的脚本和原包资料复原工作目录，再用本地 Git 临时副本分离检出历史基准，调用原 [verify.py](source/verify.py)。原有 HEAD 检查保留。全过程不改当前分支、外部归档或历史账本。这个命令会按选定论文重跑原测试、数学复核与必要的短仿真。Zhang 重算连续模型与区间检查，Liu 从保留状态重启选定窗口，Wang 重算通信时钟试验，Kahsay 校验投影、校准与对照测试。入口不提供整段长跑生成选项。

## 各论文的可验证范围

[E 组原始组件](../../benchmarks/track_e/README.md)、本目录的复核和 45 个合成闭环有各自的输入和时钟。[archive.json](archive.json) 的 `by_doi` 关联期刊页面、复核摘要、闭环报告、实际入口和每个工况的历史分类。相对路径 `crosscheck.summary`、`crosscheck.readme` 以复核包为根，`synthetic.report` 以闭环包为根，`synthetic.cli` 以仓库为根。输出中的 `historical_by_doi` 始终来自锁定索引。只在实际运行后读取 `samples`、`checked_members`、`compared_to_archive` 或 `readback` 作为本次执行证据。

### [Zhang · 10.3390/machines13070573](https://www.mdpi.com/2075-1702/13/7/573)

[短试验](source/zhang/sampled.py) 取等惯量 IP 和载荷比约 0.56 的 IPF。初态静止，50 rad/s 指令，外负载为零。50 µs 角差分，额外一拍理想转矩延迟，5 µs 原生积分步长。各比对 181 行及去延迟反例。作者转矩符号对应原生 `load_nm = −TL`。表 3 的归一化比例增益为 0.521，式 30 给出约 1.521523，沿用公式支路。[勘误](https://www.mdpi.com/2075-1702/14/12/1507) 针对式 8。

历史连续理想模型在等惯量时，两侧速度持续进入 ±5% 的时间为 IP (69,75] ms、IPF (44,49] ms，表 7 为 150 和 57 ms。约 0.56 的载荷比在 ±1 ms 的读数假设下无法排除共同时标。图 14 用于选择编码间距候选。实机阻尼、反馈链、载荷与电流环未辨识。[合成闭环](../../benchmarks/track_e/swarm/zhang/closed/README.md) 另有 6 项失跟。

### [Liu · 10.3390/en17122974](https://www.mdpi.com/1996-1073/17/12/2974)

[复核](source/liu/diagnostics.py) 取试验 1 的改进观测器，控制周期 5 µs。开关驱动从静止启动 240 拍，10 kHz 载波，角差分置于实际反馈路径。另用独立的平均驱动局部平衡初值，在 8 s、0 至 3 N·m 负载阶跃附近取 240 拍，离线角差分检查半冲量关系，并拒绝直接转速替换和反号载荷。两段不拼接。归档字节比较仅覆盖开关启动与门极区间。

历史开关试验的 12 条轨迹共 34,800,000 拍，仅保留选定状态、窗口和摘要。表 4–7 的恢复时间仍相差最多 158.22 ms。试验 4 改进支路截至下一次运动和直至结束的结果分别为 0.468085、2.067990 s。图 1 测速器、编码器、电流输入及真实开关时序未确认。[合成闭环](../../benchmarks/track_e/swarm/liu/closed/README.md) 中三种控制在 4.5 N·m 下均失跟。

### [Wang · 10.3390/app15105476](https://www.mdpi.com/2076-3417/15/10/5476)

[双编码器时序](source/wang/wang_timing.py) 使用 1 ms 帧、40 µs 串行传输和 50 µs 电流环，电机优先、读取最新值。直接状态对照和包反馈各取 601 行，另取 600 行调度与 30 行传输记录。检查混帧、Park 方向和电压保持。[独立平衡输入](source/wang/observer/check.py) 在式 28 显式提供真实扰动时得到零创新和非零误差。同一驱动下式 29 无此平衡点。

作者力到加速度的转换、接线、整定及六轴实测记录未确认。此处不能判断作者实现和整机减振效果。[合成闭环](../../benchmarks/track_e/swarm/wang/closed/README.md) 的图 6 支路触发保护，三组高速试验饱和。保护案例只比较共同前缀。

### [Kahsay · 10.3390/en18081914](https://www.mdpi.com/1996-1073/18/8/1914)

[原生双惯量](source/kahsay/native.py) 取表 5 的 f7、T₂ = 0.285 s、0.5 p.u. 目标，1.5 s 时施加 0.65 p.u. 反向负载。0.5 ms 网格，共 6,001 行。以[独立传递函数](source/kahsay/transfer.py) 比较四个归一化通道和反号负载。90/s 观测器来自相关论文的候选值。图 9b 用于估计 0.20 s 指令时间常数，排除在留出面板外。

历史 2 倍惯量条件下，f5 与 f7 电机速度 MAE 差的条件上界 0.00083806 p.u. 小于表值要求的 0.001300 p.u.。命令原波形、观测器、比较器和优化记录仍不确定。[合成闭环](../../benchmarks/track_e/swarm/kahsay/closed/README.md) 使用 PMSM，保留转矩不足、低压和估计偏差，不能据此验证作者的双直流电机装置。

## 历史来源与证明界限

原适配器来自 `2afcdca77f75e93babd9d613a26ef5111f49a2e3`，证据基准为 `1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f`。入口使用 E 组检出守卫和[原 18 项摘要](original.sha256)，输出当前提交和入口代码摘要。实测检出为 `c340fac66a908c93c8885e49b299a55327d19f92`。

[source](source/) 收录原包 31 个 Python 文件、5 个 Lean 文件和两份 Liu 增量。短试验与历史复算均先在临时目录复原脚本。为兼容 Git 空白检查，复原时给 `feedback.patch` 加回六个空白上下文标记，给 `wang_figures.py` 加回末尾的空行。提供原包时逐文件对回原摘要。三个局部 Ruff 配置保持归档脚本的独立导入顺序。大数据、账本、期刊图像和截图读数保留在外部原包。图像的许可、显示版本和署名见原包各篇 README 及 `legacy/README.md`。

Lean 在 Zhang、Liu、Wang 时序、Wang 观测器和 Kahsay 中分别检查 6、2、4、5、5 项命题。Zhang 的 6 处结论修改和 Liu 的 2 处符号修改预期会失败。形式结果只覆盖列明的代数和不等式。数值积分、区间算法、图像读数与论文绑定均需独立审查。四项仍为 `model_simulated` 和 `not_evaluated`，实验性准入限制保持不变。
