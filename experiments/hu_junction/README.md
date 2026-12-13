# T3 · 从整桥功率到结壳温升

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-junction-response) · [上游固定 PWM 回放](../hu_replay/README.md) · [TI 产品页](https://www.ti.com/product/CSD17313Q2) · [SLPS260E](https://www.ti.com/lit/ds/symlink/csd17313q2.pdf)

**能从整桥总损耗唯一确定最热器件吗？** 在恒定共同壳温、六个相同且相互独立的器件、起始温升为零的假设下，已知总损耗可以给出最热器件在每拍末的上下界。若能提供逐管损耗，就可以跟踪每管的热历史。模型不涉及散热设计、安全额定或实机标定。

```text
TI 图 1 → 校验源文件与图像 → 单脉冲交替取点 → 非负 RC → 单脉冲留出与六条周期曲线
                                                ↓
上一轮 32 条自然闭环 → 解包逐拍功率与时钟 → SciPy 滤波与卷积 → 最热管的温升范围
                  ↘ 选 4 段原始功率及 1 W 阶跃 → ngspice 两档步长 ↗
用户 CSV → 功率合计、单位、拍序检查 → 同一组 RC → 可选六管分配与最热器件编号
```

本实验为离线旁路分析，证据等级 `model_simulated`。父实验包含 SPMSM_001 磁场表、PI 和论文 Hu 电流环、载波锁存、死区、母线、机械与绕组温度反馈。此处不改写其电阻或控制字。P6 的 `junction_c` 代表一整个桥的等效节点，不能与单管结壳温升相加。没有引入非线性逆变器模型。评审与运行不依赖 Agent。

## 复算自己的损耗

使用 Python 3.12，建议在新建的虚拟环境中运行。在仓库的 `experiments/hu_junction` 或便携包同名目录执行。先用小例子验证路径。不用下载电机波形、厂商手册或 ngspice 就能做这部分。

```sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python study.py pulse --us 50 --watts 1 --duty-pct 0
python local.py solve --csv examples/six.csv --report my.json
python local.py verify --csv examples/six.csv --report my.json
```

将 `my.json` 导入网页的“功率与温升”。CSV 文件留在本机。再次计算用新文件名。Python verify 在生成主机上从原始 CSV 重算全部列并严格比较。跨平台压缩库差异也可能影响逐字节检查。浏览器仅作辅助检查。

|字段|单位与约定|
|---|---|
|tick|从 0 开始的连续整数，最多 40,860 行|
|endpoint_s|本拍结束时刻，等于 (tick+1) × 0.00005 s，容差 10⁻¹² s|
|series_w、switch_w|整桥本拍平均导通、开关损耗，非负 W|
|device_1_w … device_6_w|可同时省略。若提供，逐行之和须等于前两列之和，容差 10⁻¹⁰ W|

照搬 `examples/bridge.csv` 或 `examples/six.csv` 的表头和次序，使用 UTF-8、英文逗号和 SI 单位。没有分管数据时不猜测最热器件。若给出六路，每路的功率分别滤波，再取各拍最大值。并列时选最小编号，峰值并列选首次。示例为 480 拍合成训练数据。0.8 W 持续 24 拍，空闲 16 拍，每 40 拍换一管。总损耗能量 11.52 mJ，均分下界 0.626553 K、集中上界 3.759321 K、轮流分配峰值 2.200314 K。两份模板都不属于登记的 32 条。

## 固定实验复核

Linux x86-64、Python 3.12、zstd 命令行。安装过上面版本后，完整检出仓库可以直接执行下列命令。复核已存档的原始 SPICE 输出时不启动新的电路进程。生成新实验会核验独立的 ngspice 可执行文件。每次运行均使用新目录。

```sh
python -m unittest -v test_heat test_audit test_local
python study.py verify --out evidence/registered
python backend.py --out engine
python study.py run --ngspice engine/bin/ngspice --out fresh
python study.py verify --out fresh --expect evidence/registered/review.json
python study.py csv --out fresh --key s40423-typ45-003750-f-hu_dual-8 --file trace.csv
```

轻量便携包只含固定参数、例子、源码、上游索引和评分，不带全量波形。按下列命令取回 32 份原始主波形，共 175,241,367 字节。重复 fetch 可以续传。已有公开归档时把对应 NPZ 放到同一层目录，文件名遵循上游 trace 字段。也可用 `python backend.py --package 本地归档.conda --out engine` 代替联网取工具。

```sh
python study.py fetch --out inputs --count
python study.py fetch --out inputs
python backend.py --out engine
python study.py run --ngspice engine/bin/ngspice --inputs inputs --out fresh
python study.py verify --inputs inputs --out fresh --expect evidence/registered/review.json
python study.py csv --inputs inputs --out fresh --key s40423-typ45-003750-f-hu_dual-8 --file trace.csv
python local.py export --inputs inputs --key s40423-typ45-003750-f-hu_dual-8 --csv power.csv
python local.py solve --csv power.csv --report replay.json
python local.py verify --csv power.csv --report replay.json
```

有 SLPS260E 原文件时执行 `python study.py read --pdf slps260e.pdf`。PDF 与解压后的 RGB 字节都须匹配，厂商网站升级后不接受替换版本。归档仅含稀疏数值记录，未打包原图、PDF、器件模型或第三方可执行文件。

## 来源与假设

1. [预登记](contract.json) 在提交 `f2f0768`，解析测试 `262c416`，源图取点 `d8fd0c3`，原始运行代码 `e128caf`，归档 `303c45d`。外部 CSV 的[契约](trace-contract.json) 与反例分别是 `53c350d` 和 `424f80d`。运行环境及文件指纹见 [review.json](evidence/registered/review.json)。
2. CSD17313Q2 的 SLPS260E 修订于 2015 年 9 月。第 3 页 §5.2 给出设计最大 RθJC 为 7.4 K/W，安装注释为 1 in²、2 oz Cu 焊盘和 1.5 × 1.5 × 0.06 in FR4。第 4 页图 1 是归一化结壳瞬态阻抗。这里使用其形状与最大热阻标尺，未使用板级 RθJA，也未将两者串联。
3. x、y 均为对数坐标。按预设颜色和 5 像素宽带读取中心，单脉冲序号从 0 起，偶数 26 点拟合，奇数 25 点留出。六条周期曲线共尝试 48 点，成功 34 点，重叠或带宽不合格的 14 点带原因保留。横纵各 ±2.5 像素对应约 ±1.7% 时间和 ±2.2% 纵值，不能当作统计置信度。
4. τ 取 10⁻⁶ 至 10⁻¹ s 的 16 个对数等距候选。SciPy NNLS 最小化归一化读值的相对残差，并给总权重为 1 的约束加权 1000。结果按总和归一化，保留 10 个正权重。Rᵢ = 7.4wᵢ，Cᵢ = τᵢ/Rᵢ。各并联 RC 段串接。系数只表示端口响应，不能将各段解释为芯片封装层。
5. 单脉冲 z = Σ wᵢ(1−exp(−t/τᵢ))。重复周期稳态的通电末值在求和前逐项除以 1−exp(−t/(dτᵢ))，d 为通电时间占周期的比例。0 表示孤立脉冲。ΔT = P × 7.4 × z。曲线查询限制在 10 µs 至 1 s。50 µs 平均功率无法分辨拍内的峰温。
6. 令 H 表示共同的正线性热响应。若 P = ΣPᵢ、各 Pᵢ ≥ 0，则 H(P)/6 ≤ max H(Pᵢ) ≤ H(P)。等分和固定集中到一管时分别取到两端。上界是给定模型内的极端分配，不能用作真实器件安全上限。不同壳温、热耦合、不等参数、初始余热都会改变结论。

## 留出与独立校验

|项目|验收门限|此次记录|
|---|---|---|
|单脉冲留出，最大相对偏差|≤ 8%|1.7300%，25 点|
|周期曲线留出，最大相对偏差|≤ 12%|3.8790%，34 点，30% 占空比约 200 µs|
|上游能量差|≤ 2×10⁻⁹ J|0 J|
|滤波与 1 s 后平台的 FFT 卷积|≤ 2×10⁻¹⁰ K|1.675×10⁻¹⁰ K|
|功率叠加与等分|≤ 2×10⁻¹⁰ K|7.994×10⁻¹⁵ K|
|ngspice 细档，最差端点差|≤ 0.002 K|1.445×10⁻⁶ K 以内|

保留滤波器与平台截断之间的偏差。另以未截断的 RC 尾项作解释性对照，差值约 1.07×10⁻¹⁴ K，不改变原判据。电路用 1 A 表示 1 W、1 V 表示 1 K，各支路起始电压为零。输入 1 W 阶跃 0.1 s，以及正转 40423、反转 67391 的 PI 和 Hu 各自 n=8 起始 1024 拍，拍间采用 1 ns 线性过渡。最大步长 2 µs 和 0.5 µs 产生 1,161,346 个原始点，共比较 12,192 个端点。四段电机输入在细档时偏差略大，不能据此声称单调收敛。粗细档均远小于判据。全量瞬态以 gzip 无损保存。首次工具试运行读到 conda 构建时的扩展库路径，检查器拒收该次日志。在只需内置 R、C、I 的独立目录指定 spinit 后重新求解全部项目。

32 条共 1,307,520 拍。最热管峰值温升的等分端为 0.852270 至 1.061389 K，集中端为 5.113620 至 6.368332 K。P6 等效开关项占整桥损耗能量的 99.7598% 至 99.7738%。电机和控制轨迹来自固定上游仿真，这个比例对假设高度敏感。下一项优先检查 0.7 A 以内的开关损耗依据、驱动条件与电流过零处理。读图吻合、热电路一致性与实物精度是三项不同证据。

## 工具边界

当前环境无可用 MATLAB。使用 NumPy 2.2.6、SciPy 1.15.3 的 nnls、lfilter 和 fftconvolve、pypdf 7.3.1 的 PDF 数据读取，以及 conda-forge ngspice 41 hb224a76_0 的批处理。依赖和授权核验见[工具评审](../../research/reviews/junction-thermal.md)。全部仿真命令独立于 LLM。运行失败可在输出中的 failure.json 查看具体阶段。审核命令遇到指纹、时钟、判据或输出不一致时返回非零。
