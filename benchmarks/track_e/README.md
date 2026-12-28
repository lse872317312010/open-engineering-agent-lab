# 四篇论文的 OEAL 原生仿真

适用提交 `2afcdca77f75e93babd9d613a26ef5111f49a2e3`。四篇各有独立的参数、方程、检查和输出。下表链接到各自的推导记录，其中给出期刊链接、图表编号、单位、时间约定和未决条件。

| 论文 | 执行内容 | 结论边界 |
| --- | --- | --- |
| [Zhang · IP / IPF](../../examples/paper/track_e_zhang.md) | 29 组。归一化传递函数、表 3 反例、表 6 三种惯量下的理想转矩仿真 | 表 3 的比例增益与式 30、33 不符。实验阻尼参数和扰动幅值未确定 |
| [Liu · 连续扭转算法](../../examples/paper/track_e_liu.md) | 22 组。4 个负载试验，三种控制律和观测器输入、参考周期分支 | 刚性 PMSM 与平均 SVPWM。未验证开关波形。表 3 的增益不满足式 10 |
| [Wang · 双编码器](../../examples/paper/track_e_wang.md) | 两组原生关节，每组含 601 个控制采样和 31 个编码器采样。另算分辨率和延迟影响 | 仅验证式 14–17 的信号和独立代数。缺少力到角加速度的转换、增益及实测信号，未闭合 ADRC |
| [Kahsay · 双惯量速度环](../../examples/paper/track_e_kahsay.md) | 15 组。三种负载时间常数、表 5 增益和相关论文给定的条件分支 | 直接阶跃与图 10 启动峰值不符。观测器接线、参考波形和优化过程未确认 |

## 运行

从项目根目录执行。此处给出生成证据所用的 Python 3.12 环境。两个机械试验需要仓库 P6 指定的 SciPy 做独立参考。Lean 采用 `formal/hu-fscd/lean-toolchain` 所指定的 4.29.0，仅需标准库。没有该工具链时可省略 `--lean`，结果会记录 `not_run`。

```sh
python -m pip install numpy==2.2.6 scipy==1.15.3 jsonschema==4.26.0
export OPENBLAS_NUM_THREADS=1 PYTHONPATH=src:.
python -m unittest discover -s tests -p 'test_track_e_*.py' -v
python -m benchmarks.track_e outputs/e-small --lean
python -m benchmarks.track_e outputs/e-small --verify
python -m benchmarks.track_e outputs/e-full --lean --extended
python -m benchmarks.track_e outputs/e-full --verify
```

输出路径必须是新目录。可用 `--paper liu` 等参数单独运行，多个参数可重复。默认 Liu 只运行负载变化附近的 240 拍，使用局部平衡初值，无法计算全程峰值或调节时间。`--extended` 从零初值计算 65,600,000 拍，使用三个工作进程。每拍 5 µs，全程逐拍计算峰值、调节时间和二进制摘要。保存 20 ms 网格、事件窗口、末拍以及峰值和调节时间见证行。其余三篇均保存全部输出行。重新执行完整仿真方可核查未保留采样的摘要。

## 证据读法

* `results.json` 以 DOI 为键。`runs` 数的是导出的时间序列。Wang 的一次仿真提供两种采样率的时间序列。`manifest.json` 记录选中的论文、版本和索引摘要。
* 每篇的 `result.json` 包含输入、数值检查、限制、源码指纹、逐组元数据、CSV 列、单位、时点以及节点、信号和有向边。Liu 的纯 CTA 分支中，旁路观测器列为占位零，视图标记为未记录。
* `ledger/<sha256>.json` 通过 OEAL 的 `record_ledger_object` 保存完整记录，文件名是规范 JSON 去掉末尾换行后的摘要。源文锚点只覆盖仓库内的推导记录。核查出版物时请回到 DOI、图表和原始公式。
* `--verify` 只读校验索引、账本、源文锚点、代码摘要、视图、数据列和 CSV 字节。它不能替代复算、对照外部可信摘要或独立的论文审查。同一环境可比较每篇 `raw_sha256`，跨平台应检查数值误差和运行环境。
* `Algebra.lean` 仅证明写出的代数关系。`--lean` 编译并核查全部 12 条定理的公理依赖。数值程序、建模假设、控制稳定性、作者曲线和实验结论均未形式化证明。

## 原生接口和范围

Zhang 和 Kahsay 复用 `oeal.multiphysics` 的 `joint_terms`、`joint_rhs` 与 `rk4`。Liu 复用原生电流 PI、坐标变换、解耦、平均逆变器与 `_advance_stationary`。Wang 调用原生九状态 `run_joint`，再从同步状态计算传感器信号。矩阵指数只供独立对照。

这些实验组合超出当前固定的研究配置。脚本复用 `studies.stream`、IR 0.2 的 Stream 子模式、`model_view` 节点与信号、原生账本以及论文摄取与锚点验证。未添加可执行 IR 类型，未改模型注册、生产后端、验收门槛或 CI。所有证据级别为 `model_simulated`，科学验收状态为 `not_evaluated`。
