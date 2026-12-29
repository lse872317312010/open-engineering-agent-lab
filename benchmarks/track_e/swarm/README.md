# OEAL E 组 · 四项采样闭环实验

基线为 [OEAL 1bf3f1e](https://github.com/lse872317312010/open-engineering-agent-lab/tree/1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f)。本目录只新增研究入口、薄适配、核查与只读展示。四个入口沿用已有 `benchmarks/track_e` 控制律、原生求解器、`studies.stream`、`record_ledger_object` 和 `model_view` 元数据。没有变更模型注册、科学门禁或硬件后端。

## 结论范围

| 论文与细节 | 原生闭环 | 试验矩阵 | 可以检查的现象 |
|---|---|---|---|
| [Zhang · 10.3390/machines13070573](https://www.mdpi.com/2075-1702/13/7/573) · [实现](zhang/closed/README.md) | IP / IPF、角度差分、带延迟的电流 PI、PMSM 和双惯量 | 6 组匹配条件 × 2 | 等惯量时，两侧速度首次持续回到目标 ±5% 的时间为 73.90 / 45.80 ms。加载后为 70.55 / 40.50 ms。0.75 A 限流、12 V 欠压和 200 rad/s 指令均导致末段失跟。 |
| [Liu · 10.3390/en17122974](https://www.mdpi.com/1996-1073/17/12/2974) · [实现](liu/closed/README.md) | 连续扭转算法、标准与改进观测器、平均 SVPWM、刚性 PMSM | 3 组运动与加载 × 3 | 改进观测器快速运动时峰值误差约 0.59803°，限流 189 拍，限压 32 拍，末段误差降到 0.000133° 以内。4.5 N·m 超过 4 A 指令的稳态转矩能力，三支路均失跟。 |
| [Wang · 10.3390/app15105476](https://www.mdpi.com/2076-3417/15/10/5476) · [实现](wang/closed/README.md) | 双编码器、速度 PI 或 ESO / ADRC 分支、电流 PI、柔性关节 | 100 rpm 下 6 组和 1500 rpm 下 3 组 | 100 rpm 下，改变补偿符号时，相对滤波参考的速度 RMS 从 PI 基线 2.33230 降到 0.49994 rad/s。真实角度残差 RMS 从 0.10170 增至 0.10251 rad，不能据速度推断减振。图 6 反号支路触发保护。 |
| [Kahsay · 10.3390/en18081914](https://www.mdpi.com/1996-1073/18/8/1914) · [实现](kahsay/closed/README.md) | f7 增益、DOB 或直接状态反馈、电流 PI、PMSM 和双惯量 | 7 对同输入对照和 1 组接线负例 | 标称末速 49.99977 rad/s。3 A 限流后恢复。1.5 A 限流时末速 −7.93312 rad/s。图 4 接线虽达到约 50 rad/s，末 200 ms 轴转矩估计 MAE 仍为 0.650015 N·m。 |

以上来自特定合成闭环。四种论文绑定均有离散反馈、物理状态演化、限幅和对照。状态 `model_simulated` 仅表示执行层级，科学验收仍为 `not_evaluated`。继承的 `simulated_bounded_component` 与 `blocked_experimental_binding_only` 是原 Track E 的准入边界。报告对运行条件作分类，不升级既有状态。直接状态反馈的零估计误差来自定义。

论文设置与合成设置分开记录。Zhang 未给出完整采样链、载荷幅值和电流环。Liu 的此处运动及限流取自合成试验，保留论文刚性电机。Wang 的振动力系数、整定和接线均有条件。Kahsay 的硬件为两台直流电机，本文在 OEAL 合成 PMSM 上保持归一化机械时间常数。不能把这些波形与参数、时钟或输入不同的作者图表直接比对。原始论文资料和另行保留的连续、脉冲与数字对照见各自说明和独立复核包。

## 复算

历史证据基准为 `1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f`。可在该提交或已审查的 `a452ca6c10ff8b83d24365778fbc82b0a61644bc` 及其后代上运行。需要能追溯到历史基准的完整 Git 历史。运行 `python benchmarks/track_e/swarm/study.py preflight` 可检查实际 SHA、最近受审祖先及依赖摘要。守卫核对 OEAL 源码、原 E 组、转录与测试、FOC 和关节夹具的 Git 条目和实际字节。仅接受已审查的 38 文件工作台及校验器，合入前使用未暂存的完整补丁。受保护范围的提交变更需要重新审查。

新生成目录的 `checkout.json` 保存实际生产提交、历史基准和结果索引摘要。核验只读，分别打印当前检出和生产记录。旧交付无此回执时仅接受固定的完整或单篇索引摘要。该记录说明可兼容的检出，不能证明生产者身份。历史报告、账本及 `main` 字段仍按原版本解释。

基础 CI 只需项目原有依赖。无 SciPy 时 `study.py test` 明示跳过 Wang 专项。涉及 Wang 的 `generate` 或 `verify` 必须安装 SciPy 以计算独立矩阵指数，缺少时提前报错。记录环境为 CPython 3.12.14、NumPy 2.2.6、SciPy 1.15.3 和 jsonschema 4.26.0。HTML 回归另用 Playwright 1.62.0 与本机 Chromium。Kahsay 的附加形式核查使用 Lean 4.29.0 Std。基础模型不需要浏览器或 Lean。浮点和压缩结果的逐字节复算依赖相同的依赖及平台。

```sh
export PYTHONPATH=src:.:tests OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
export PYTHONDONTWRITEBYTECODE=1
S=benchmarks/track_e/swarm
W=$(mktemp -d)
python "$S/study.py" test
python "$S/study.py" generate --root "$W/replay" --lean --ui
python "$S/study.py" verify --root "$W/replay" --lean --ui
```

去掉 `--lean` 可跳过 Kahsay 的额外 PI / Lean 见证，去掉 `--ui` 可跳过浏览器检查。两个选项都不影响四项主模型。使用 `--paper zhang`、`--paper liu`、`--paper wang` 或 `--paper kahsay` 可单独运行。生成要求新目录，核查只读。若已有完整交付包，将 `--root` 指向解压后的根目录即可运行 `verify`。独立的原始波形重算比对可用

```sh
for name in zhang liu wang kahsay
do
  python "$S/compare_raw.py" --paper "$name" "$B/evidence/$name" "$W/replay/evidence/$name"
done
```

这里 `B` 为完整交付包的绝对根目录。生成会实际求解全部所选工况。Wang 的 `--verify` 会再次积分全部轨迹。另三项对留存的原始状态、控制律、数值恒等式与账本重算，完整重积分请用新的 `generate` 目录。执行时间取决于硬件。每个 `closed/run.py` 也可独立运行，参数、原始数组及补充检查见论文目录下的说明。所有图表和界面均为离线回放，展示代码不调用仿真求解。

## 证据布局

* `evidence/` 包含逐篇的原生运行、账本和 CSV。Zhang 的 12 组拆为 `normal` 与 `stress` 两个原生对象，合并视图保留所有 41 列和 144,012 行。Liu 的 63,000 行不含另记终态。Wang 的 18 个流共 51,327 行，内环 50 µs 和外环 1 ms 分开。保护案例只保留 45 行外环和 882 行内环。Kahsay 的 90,015 行外环 CSV 和 900,015 行内环 NPZ 有重合时刻。每个外环采样点的前 21 列与内环每第十行逐值一致。NPZ 用 `np.load(path, allow_pickle=False)["samples"]` 读取。
* `checks/` 包含 Zhang 的 2.5 µs 步长复核及功平衡、Wang 的功平衡、Kahsay 的全窗口 5 µs 复核。`--lean` 另检查 Kahsay 90 万次电流更新与三个代数命题。各步长敏感性保持控制周期、负载和触发时间一致。时间步比较是数值检查。形式检查不覆盖模拟器和论文物理假设。
* `reports/index.html` 是离线入口。四个独立 HTML 文件包含完整 CSV、原始结果 JSON、静态源码摘录、按运行选择的端口、公式和波形。图中所有采样点按同一原始时钟连接。使用支持 `DecompressionStream("gzip")` 的浏览器。更换工况会同时更换参数、端口及记录。读取时钟与指令生效时刻在每个信号旁说明。仅首选信号有快捷按钮，所有已记录的 CSV 字段均可用下拉框访问。旁路观测器的零占位不绘图。输入快照、账本和完整 NPZ 链接需要保留解压目录。
* `reports/results.json` 以 DOI 映射工况、来源、运行时钟、限定性、状态、摘要、输入文件、原始记录、账本与比较。`reports/*-inputs.json` 是可读的冻结条件记录。参数由各研究入口定义，修改输入会产生新的实验。`common_inputs_sha256` 使用原生规范序列化，排除所选控制律和它的分支参数，保留其余配置。配对还逐点检查了时刻、参考与载荷。同一对照在提前停止时只计算共同前缀。Wang 的原账本还保留原始 PI 对照，界面和汇总按实际选择重新计算。
* 账本名称为原生规范 JSON 对象的 SHA-256。磁盘文件末尾额外带换行，整文件摘要见包内 `SHA256SUMS`。两种摘要针对不同字节序列。

## 范围与测试

本目录使用实验性只读投影，未改变既有正式注册器或回放契约。实现复用了 OEAL 的原生图节点、记录流和仅依赖已观测端口的边。导航组为界面分类。未记录的内部计算只展示源码和表达式。未开展接入实机、六轴机器人验证、优化历史重跑或其他后端的等价性验证。

```sh
python -m unittest discover -s tests -p 'test_track_e_*.py' -v
python -m unittest -v test_current_control test_foc test_foc_actuation_delay test_model_view test_multiphysics test_pmsm test_studies
ruff check --no-cache "$S"
```

视图负例包括重复 ID、父级环、悬空或错单位的边、错误时钟、混入非同条件对照、无效旁路、对照自比较、提前停止却引用长窗口指标、篡改 CSV 和账本。原生负例还包括负载符号、量化方向、延迟、饱和门槛及错误接线。
