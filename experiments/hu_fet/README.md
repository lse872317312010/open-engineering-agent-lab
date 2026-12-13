# T3 · 单管开关与引脚测量

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-device-anchors) · [结壳温升](../hu_junction/README.md) · [工具和权利说明](../../research/reviews/device-anchors.md) · [试验协议](contract.json) · [成对波形格式](pair.json)

**能把公开器件模型的开关能量代入电机闭环吗？** 当前不能。上一阶段的整桥能量几乎全由未校准的开关项决定。本页检查 TI CSD17313Q2 在独立电阻负载下的外部引脚响应。五个静态读数、三种电容和两种电荷与典型值的偏差在预设范围内。四个开关时间中三个超差，阈值的直接复核和原始时间窗口也未通过。缺少与工作区相符的独立亚安培换流证据。

本研究的证据类型是 `model_simulated`。保留 P6 的电压、PWM、控制、机械、热反馈和损耗假设。不会把整周期功、扣去基线的差额、制造商开关时间或脉冲温升直接当成桥中单次换流损耗。控制环不依赖网页、LLM 或这个器件程序。

## 五分钟复查一对波形

使用 Python 3.12。以下均在仓库或便携包的 `experiments/hu_fet` 下执行。记录 50 mA、15 V、10 Ω、5 ns 在短窗口的缺失交点。完整仓库已含原始数组，可省略 `--fetch`。轻量包按固定提交从 GitHub 获取两份 NPZ，只解析已校验的数据，不含任何厂商模型。所有输出须选用新文件名或新目录。

~~~sh
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python pair.py export --key m0050_v150_r10_t5 --half 100 --out short --fetch
python pair.py read --key m0050_v150_r10_t5 --half 100 --coarse short/coarse.csv --fine short/fine.csv --report short.json
python pair.py verify --key m0050_v150_r10_t5 --half 100 --coarse short/coarse.csv --fine short/fine.csv --report short.json
~~~

用 `--half 800` 和新的输出名可查看延长后的同一负载。将生成的 JSON 拖入网页“本地实验”或选择文件。读入的外部文件需配合相同命令的 verify，在本地对原始 CSV 从头复核。网页做结构和算术检查，无法仅靠一份 JSON 证明采样出处。完整 CSV 本身无需上传。便携包还提供 `starter.sh` 和一组离线样例，详见根目录 START.md。

**自己的两份 CSV 怎么写？** UTF-8，十进制小数，首行为以下六列。50 ps 文件作为 coarse，12.5 ps 文件作为 fine。时间严格递增，自 0 到 4H，覆盖两个完整周期。每个文件最多 64 MiB，禁止缺列、空行、重复时间、无穷值和端点外推。

~~~csv
time_ns,drain_v,gate_v,command_v,drain_a,gate_a
~~~

电压以源极为参考，依次为 VDS、外部 VGS 和串联电阻前的驱动源。两路电流以**流入器件**为正，与 ngspice 电压源支路读数反号。只接受[登记的电阻负载](fixture.py)，每个时刻检验 ID = (VDD − VDS) / Rload 和 IG = (Vcmd − VGS) / RG，最大差 1 µA。源脉冲容差 1 µV。电机相电流、恒流换流测试及任意采集记录均不可套用。

## 从输入到判定

|步骤|调用|约定|
|---|---|---|
|固定后端|[acquisition.py](acquisition.py) → 上游 [backend.py](../hu_junction/backend.py)|ngspice 41，25 °C，库及程序 SHA-256 固定。引脚 D、G、S。未改任何厂商系数。|
|基础量|[fixture.py](fixture.py) → [solve.py](solve.py) → [characteristics.py](characteristics.py)|静态电流扫描、1 MHz 双端口、漏极 0 至 13.5 V 斜坡、1 mA 栅极充电。输出保留电流方向。|
|开关|[measure.py](measure.py) → [fet_study.py](fet_study.py)|电流目标 0.05、0.1、0.2、0.4、0.7、4 A，母线 10.8 或 15 V，外加栅阻 2 或 10 Ω，源边沿 1 或 5 ns。Rload = VDD / 目标电流，实际导通电流另记。|
|阈值诊断|[partition.py](partition.py) → [sweep.py](sweep.py) → [bias.py](bias.py)|分别检查电流分配、增降压方向、扫描增量、独立工作点。|
|停留时间|[dwell.py](dwell.py) → [dwell_review.py](dwell_review.py)|只改半周期 H，保留两档步长和全部失败项。|
|本机复核|[pair.py](pair.py)|导出、读入、逐点验证。曲线为原始时间点选样，读数来自完整数组。|

每周期为 2H。第 25 ns 开始升至 4.5 V，第 H + 25 ns 开始下降。初始半周期 100 ns。按时间加权计算 5–20 ns、H+5 至 H+20 ns 和最后 15 ns 的均值，另存峰峰值。以第一段和导通段的均值定义 10% 与 90%，两侧均使用同一电压跨度。逐边沿按方向记录所有交点，仅首个参与时间计算。缺失用 null，负值和再穿越均保留。单独报告指令源参考。第二周期用于判定，第一周期用于检查启动。

引脚瞬时功率为 VDS × ID + VGS × IG。对采样功率按线性插值裁切区间，在 ns 上积分 W 得到 nJ。每个边沿从指令变化开始取 60 ns，另算整周期。差额为整周期净吸收减去 H × (关断窗口平均功率 + 导通窗口平均功率)。端口功已经包含栅极，不再加一次驱动功。源功减去两电阻耗能与器件净吸收形成平衡残差。使用 SciPy 梯形面积和分段线性样条积分交叉检查。P6 的 20 µJ/A 乘目标电流只用于数量级参照，两种事件数、载流和电路条件不同。

## 读数与否决依据

|SLPS260E §5.1，25 °C|典型值|计算值，细档|判断|
|---|---:|---:|---|
|3 / 4.5 / 8 V，4 A，RDS(on) / mΩ|31 / 26 / 24|31.6744 / 25.8239 / 23.4715|符合本研究的 15% 典型偏差和表中上限|
|反向压降 / V，阈值 / V|0.85 / 1.3|0.84310 / 1.25131|符合静态范围，阈值另有直接复核失败|
|Ciss / Coss / Crss，pF|260 / 140 / 13|262.906 / 140.909 / 13.341|符合 25% 及表中上限|
|Qg / Qoss，nC|2.1 / 3.8|2.27060 / 3.21309|符合 25%，Qoss 没有给定最大值|
|开通延迟 / ns|2.8|1.06262|−62.05%，超出 30%|
|上升时间，VDS 下降 / ns|3.9|0.65363|−83.24%，超出 30%|
|关断延迟 / ns|4.2|1.73015|−58.81%，超出 30%|
|下降时间，VDS 上升 / ns|1.3|1.36488|+4.99%，符合 30%|

4 A 电阻负载对照的实际电流约 3.973 A。栅极电荷用限流电源近似，注入前 VGS 约 14.92 mV，VDS 约 15 V，到 VGS = 4.5 V 时负载 4 A。端口电容按 Im(Y)/ω 与非对角反号读取。两个互易方向的差约为 9.05 × 10⁻¹¹ pF。这些是单管模型的数值行为。典型值与最大、最小值分别比较，研究设定的百分比不代表厂商保证。

- **初始化。** [原始五次拒收](evidence/rejected.json)中，原库缺少赋值符，手动改级别又触发了二次转换。保留[完整探针顺序](evidence/probes.json)和[预检](evidence/preflight.json)。在 ps 模式只补四处等号，读取实例模型版本。直流探针提供两个 Newton 初始猜测并关闭源步进回退，未在工作点钳位内部电压。带告警的历史结果不参与数值结论。
- **阈值。** 受控电压扫描与直接注入相差 0.550440 mV，超过 0.5 mV。栅极分流解释不足 5 nV。细扫描第一次少一个 2 V 端点被[拒收](evidence/partition-refused.json)，终止条件增加 10 nV 循环余量后重取，未补点。补充双向局部扫描中，增量每缩十倍，偏差约缩十倍。0.5 µV 步长时正反向偏差分别为 −0.869 和 +0.795 µV。三个独立工作点给出 1.25186041246 V。该现象说明数值方向敏感性，不能仅凭现象认定内部成因。
- **初始窗口。** 48 组全部完成两档求解。43 组通过数值门槛，5 组在 50 mA 缺少关断末交点。可比时刻最大差 0.001475 ns，差额最大差 0.025142 nJ。36 组至少一档窗口内波动超过 1 mV。周期首尾差小仍可能存在未恢复的电压。
- **延长窗口。** 全部八个 50 mA 和两个 4 A 对照，在 H = 100 / 400 / 800 ns 时，分别有 1 / 6 / 10 组满足附加恢复条件。长窗口间的十组时间和差额比较均通过。15 V、50 mA、10 Ω、5 ns 例中，H = 100 ns 时净吸收 15.551 nJ，扣除 16.564 nJ 基线后差额 −1.013 nJ。800 ns 时差额 22.578 nJ，关断过程可完整测量。该差额只适用于当前单管电阻试验。

## 完整复算与防篡改

在含完整 evidence 的检出目录先做离线复核。主报告固定为 48 工况，附加报告独立保留 20 个工况。总计 162 份数值文件、7,311,055 行。程序核对文件、矩阵、端口、单位、版本、脚本与数值，再比较完整 JSON。通过表示已准确复核结果，包括失败项。加 `--require-applicable` 时，本数据必须以状态 2 拒绝转用。

~~~sh
python -m unittest discover -v
python fet_study.py --expect evidence/review.json --csv check.csv
python dwell_review.py --expect evidence/hold.json --csv-prefix check-
~~~

如需重新运行厂商模型，请先确认 TI 使用条款。所需环境为 Linux x86-64、Python 3.12、zstd。脚本通过 HTTPS 获取指定 conda 包和 TI 压缩包并严格验散列。也可以在 backend 命令指定 `--package 本地.conda`，在四个电路入口分别指定同一个 `--model 原始SLLM105B.zip`。不同 CPU、系统数学库或压缩库可能导致严格散列拒收，原始新输出保留供核实。复算时不提交厂商文件。

~~~sh
python ../hu_junction/backend.py --out engine
python solve.py --out fresh/native --ngspice engine/bin/ngspice --jobs 3
python partition.py --out fresh/partition --direct fresh/native/anchors/threshold_check.npz --ngspice engine/bin/ngspice
python sweep.py --out fresh/sweep --direct fresh/native/anchors/threshold_check.npz --ngspice engine/bin/ngspice
python dwell.py --out fresh/dwell --ngspice engine/bin/ngspice --jobs 3
python fet_study.py --base fresh --expect evidence/review.json
python dwell_review.py --raw fresh/dwell --expect evidence/hold.json
~~~

原始试验提交依次为 `6ec42f9` 协议、`bea7991` 解析和反例、`76b3df3` 两档求解、`46ea03e` 分流复核、`28a4f80` 端点恢复、`483dc8f` 双向扫描、`f8fa6c9` 首次完整判定、`03b5001` 延时协议、`7cb5a17` 延时求解。后续增加零点、输入类型和本地复核，已逐字节比较三份 CSV。最终分支的 Git 记录和报告内的 SHA-256 为实际复现入口。
