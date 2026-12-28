# Paper reproduction queue — 2026-12-28, round 2

Fixed batch: 24 distinct DOIs, six groups of four. The queue records a scoped independent
experiment or review, not scientific admission. Source access, numerical reproduction,
native-plant validation, matching author-reported metrics and hardware acceptance are separate.
No paper here has full scientific acceptance. A partial source-restricted paper stays blocked.
All figures, data, weights and source originals are intentionally absent from this repository.

Base main: `bd554fcd6d5cea324d048e458bf9aafad048d069`.
The previous CI succeeded; new candidate CI remains separate. All model alternatives are
experimental — neither the author implementation nor a confirmed erratum. Preserve negatives.

## Queue (track in a round-robin; no silent removal)

### Group A

- [10.3390/en17112649](https://doi.org/10.3390/en17112649) — 无模型电流控制（MFCC / H∞）
  - 新增限定证据：独立复算16组：12×300拍，4个电压平衡阻塞；确认原文两拍响应，2A/48V四种角度/限幅反馈组合终端误差跨度微安到10mA，作者实现未确认。
  - 下一门槛：核对 PWM 角度/延时与电压限幅；用相同实际带宽、同母线/电机验证闭环 MFCC vs PI，再对原图。
  - Scientific acceptance: `not_evaluated`.
- [10.1109/TIE.2025.3567673](https://doi.org/10.1109/TIE.2025.3567673) — 基于有源电阻的高阻尼数字电流控制
  - 新增限定证据：独立复算20个坐标组：若反算残差要回到PIN内部帧，反旋转后误差2.85e−14V，未反旋转最大10.733V。作者具体端口仍待确认。
  - 下一门槛：核对旋转端口和 PIN 限幅状态；非零转速、无饱和及触发饱和的 OEAL 原生闭环分别比较。
  - Scientific acceptance: `not_evaluated`.
- [10.1109/TTE.2025.3619989](https://doi.org/10.1109/TTE.2025.3619989) — PMSM 分数步计算延迟控制
  - 新增限定证据：独立复算4×160拍：旧 m=n 候选除零，新的有限端点分支实际响应延迟两拍；原生解析差≤8.32e−12A。作者图含AR，不是完整原实验。
  - 下一门槛：补正式源绑定确认 profile，核对两电压指令与实际载波、转速/电压极限；再对原图或作者原始数据。
  - Scientific acceptance: `not_evaluated`.
- [10.1631/FITEE.1601390](https://doi.org/10.1631/FITEE.1601390) — 复矢量离散二自由度电流控制
  - 新增限定证据：独立复算8×160拍扰动端口：有理递推与原生差≤3.04e−11A；错误不配对约分差0.0166–0.0282A，真实母线和限压仍待。
  - 下一门槛：固定源公式和两自由度参数，沿母线约束/扰动/调制限幅建立原生闭环；对真实参数与图。
  - Scientific acceptance: `not_evaluated`.

### Group B

- [10.3390/en18164306](https://doi.org/10.3390/en18164306) — 多频扫频整定电流控制器
  - 新增限定证据：独立复算：18组扫频相位提取，真值100µs时短/长频带最大偏差1.36/0.472µs；Eq11 HTML疑似排版，不代表作者实际方案。
  - 下一门槛：核真实脉冲、ADC、滤波与峰峰定义，扫频辨识误差与整定闭环；缺作者参数不虚构。
  - Scientific acceptance: `not_evaluated`.
- [10.15938/j.emc.2024.09.014](https://doi.org/10.15938/j.emc.2024.09.014) — 单采样双更新控制
  - 新增限定证据：独立复算：假定无量纲 z,g，6域×10001点检验，必要充分 g≤2E/tan(E)，1%超界失败；不是作者归一化。
  - 下一门槛：核增量公式上下界与采样装载；候选闭环必须有电机 R/L/磁链/PI/增量参数，否则仅条件验证。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/machines13110995](https://doi.org/10.3390/machines13110995) — 低采样比高精度无差拍预测控制
  - 新增限定证据：独立复算：18组精确定子保持逆解（16组400V合成可行），最大目标差4.65e−10A，Euler修正0.542A，参数失配0.346A。非作者原算法。
  - 下一门槛：核 q 电阻项、坐标系与时刻，比较精确转动 dq 离散和 Euler；再做物理母线限制闭环。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/en17010147](https://doi.org/10.3390/en17010147) — 低复杂度双矢量 MPC
  - 新增限定证据：独立复算：2×300拍原生分段保持，3.03 vs 6候选，同样1.3324A RMS；350个负驻留明确需要下限处理。非论文闭环。
  - 下一门槛：核公式速率/增量单位，独立双矢量驻留/候选选择原生转矩电流仿真；不补造论文参数。
  - Scientific acceptance: `not_evaluated`.

### Group C

- [10.3390/wevj14030064](https://doi.org/10.3390/wevj14030064) — 变开关频率无差拍电流控制
  - 新增限定证据：独立复跑432个载波案例：原文特定字面门控平均电压偏差最高180V；独立保均值候选误差1.18e−13V；拓扑变化会多开关边沿，72固定排序速度案例42项纹波指标更差。
  - 下一门槛：核 Fig7 与 Eq22/23 开关策略、平均电压及真实开关边沿，分别保留原文/修正候选；原生植物。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/s26031072](https://doi.org/10.3390/s26031072) — ZOH 双采样 PMSM 在线多参数辨识
  - 门槛复核：已独立复核公开数据可得性和下一验收门槛；作者原始数据需申请，未新增完整复现。附加 Codex FFRLS 仍执行。
  - 下一门槛：Compare normalized singular spectra and minimum eigenvalues of regression information matrix over inject/no-inject, single/dual/frozen/stale-sample negatives; corrected physical prediction + measured applied voltages; reject convergence when rank deficient. Verify forward/reverse speed gate, FFRLS covariance and delay error separately.
  - Scientific acceptance: `not_evaluated`.
- [10.3390/en17236096](https://doi.org/10.3390/en17236096) — 高饱和 PMSM 参数准确性辨识
  - 新增限定证据：独立复算新来源FEM S5：6张57×57网格、2084个实测点、无外推；磁链d/q最大误差约24.06/22.75mWb，FEM转矩恒等式误差1.37e−12Nm；合成动态由独立参考验证，原动态仍未验收。
  - 下一门槛：保留四象限静态实测及独立保留集；补作者动态/FEM/拟合方法或有明确适用域的闭环。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/electronics15122722](https://doi.org/10.3390/electronics15122722) — 无感 PMSM 逆变器非线性补偿辨识
  - 门槛复核：已独立复核公开数据可得性和下一验收门槛；作者原始数据需申请，未新增完整复现。DFT/FFNN完整权重与训练波形仍缺。
  - 下一门槛：Preserve negative/positive transform convention and atan2/complex ratio, actual 20k integer-cycle test with noncoherent/noisy/transient negative; source FFT index/time alignment. Need 20 training and distinct held-out points or actual weights for compensation; independently compare sensorless observer closed-loop, no synthetic weights labeled original.
  - Scientific acceptance: `not_evaluated`.

### Group D

- [10.1016/j.isatra.2024.12.037](https://doi.org/10.1016/j.isatra.2024.12.037) — 多项式 EKF 自适应转矩控制
  - 新增限定证据：独立复算：锁转子零电流斜率，1000拍；正文式保留5mH，Listing字面分支漂移11.415µH，即使电流估计近乎相同。非作者实际代码。
  - 下一门槛：核正文与附录电感多项式、EKF 状态/雅可比/量测，独立递推和失配闭环；原 HIL 仍需。
  - Scientific acceptance: `not_evaluated`.
- [10.1038/s41598-024-77701-2](https://doi.org/10.1038/s41598-024-77701-2) — 变带宽鲁棒电流控制
  - 新增限定证据：独立复算：三个速度、两符号分支；候选证明一致符号完成1200拍，q稳态 RMS<2.1µA，字面负号触发30A停止。其他已知差异保留。
  - 下一门槛：核 q 变量及公式负号，加实物约束与变带宽时序，分原文和修正分支；对原图。
  - Scientific acceptance: `not_evaluated`.
- [10.1109/TIE.2025.3552258](https://doi.org/10.1109/TIE.2025.3552258) — 抑制逆变器非线性的无模型预测控制
  - 资料阻塞：第三轮来源搜索仍无合法全文；相关综述的独立基线不能替代原论文。
  - 下一门槛：寻找合法全文或作者接受稿/附录/勘误，完整算法未获取不猜；独立基线不算成功。
  - Scientific acceptance: `not_evaluated`.
- [10.1109/ACCESS.2021.3072959](https://doi.org/10.1109/ACCESS.2021.3072959) — PMSM 在线参数估计综述
  - 门槛复核：独立复算：21个知识节点、36条源绑定边；无噪声示例重复点秩2、变化工况秩4；综述不计为控制器复现。
  - 下一门槛：综述按辨识变量、激励、可观测性、验证条件和方法链接进知识图谱；没有全文算法复现指标。
  - Scientific acceptance: `not_evaluated`.

### Group E

- [10.3390/machines13070573](https://doi.org/10.3390/machines13070573) — 带惯性环节的双惯量速度控制（IPF）
  - 新增限定证据：独立复算：8次原生闭环, 候选0.15归一化负载在与原拟合不重叠的图10/11窗口中100%标记点距曲线≤3px；原作者负载参数仍未知。
  - 下一门槛：核已发布勘误、图6分支、阻尼扰动及增益边界；换真实/合成标签的原生闭环对照。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/en17122974](https://doi.org/10.3390/en17122974) — 连续扭转算法滑模位置控制
  - 新增限定证据：独立复跑约束Lyapunov推导与22组局部原生斜率：条件 |ρ̇|≤280 可证 V̇<0，但真实局部探针达1.14–1.43e5 rad/s³。不能从条件定理证明原实验。
  - 下一门槛：核增益充分条件与原公式、可控窗口独立重跑与长程原始数据；不把短窗当完整长程。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/app15105476](https://doi.org/10.3390/app15105476) — 改进 ADRC 机器人关节振动抑制
  - 新增限定证据：独立复算4组0.3s原生关节闭环；同步加速度隐式方程正/负反馈分母1±μ；μ=1字面奇异。条件候选有时更差，不能证明作者性能。
  - 下一门槛：核力到角加速度、ADRC 增益及双编码器同步，原生双惯量闭环和独立载荷观测再对原图。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/en18081914](https://doi.org/10.3390/en18081914) — 两惯量 DOB 速度控制与寻优
  - 新增限定证据：独立复算：24次0–3s原生闭环，条件τ=.203s对未参与扭矩拟合的Fig9启动速度点支持99.17–100%（≤3px），原作者命令整形未知。
  - 下一门槛：核 Fig4/式1 接线及实际命令整形、优化参数；同轴扭矩、惯量失配与闭环指标对照。
  - Scientific acceptance: `not_evaluated`.

### Group F

- [10.1016/j.engappai.2022.105537](https://doi.org/10.1016/j.engappai.2022.105537) — 热神经网络（TNN）
  - 新增限定证据：纯合成300拍热算子原生复算，误差7.11e−14°C；原训练权重未公开、无作者数据转发，不能验收原始训练。
  - 下一门槛：取得权重及完整训练/数据授权才对论文原始训练；纯合成热递推和原生端口可单独工程验收。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/en18236113](https://doi.org/10.3390/en18236113) — 双层观测器的两惯量预测控制
  - 新增限定证据：合成有限候选MPC N=250，原生轴扭矩最大0.5543 p.u.；同步/滞后估计MAE 0.02455/0.04133 p.u.；真实权重与控制参数未披露。
  - 下一门槛：核预测离散、MPC 权重/域与双层观测器非负权重，独立原生闭环、噪声和参数失配。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/electronics13040699](https://doi.org/10.3390/electronics13040699) — 磁饱和条件下的 MTPA 参数辨识
  - 新增限定证据：合成60工况，40满足静态MTPA但超过电压圈；原生静态磁链工况复算，不能把静态电感冒作动态。
  - 下一门槛：核共同电流/磁链/转矩支持域，保持超域拒绝；取得原始 RLS 训练或独立拟合+验证保留集。
  - Scientific acceptance: `not_evaluated`.
- [10.3390/ai6080173](https://doi.org/10.3390/ai6080173) — OLTEM PMSM 温度模型
  - 新增限定证据：纯合成热模型原生复算；Euler和精确ZOH差1.513K，缺原输入映射、训练权重。
  - 下一门槛：核10/13输入与112/128层、数据清单、权重及训练条件；只用权利清楚的材料做纯合成算子候选。
  - Scientific acceptance: `not_evaluated`.

## Entry points and focused tests

- A: `benchmarks/fang_timing_limits.py`, `hu_full_delay.py`,
  `wang_disturbance_probe.py`, `yuan_rotation_residual.py`; `test_round2_a.py`.
- B: `benchmarks/round2_b.py`; `test_round2_b.py`.
- C: `benchmarks/wang_pwm_split.py`, `gier_fem_reference.py`; source notes in
  `examples/paper/`, two optional publisher supplements provided by the operator.
- D: `benchmarks/choi_sign_witness.py`, `zwerger_stationary_witness.py`;
  `test_paper_formula_conflicts.py`. The review graph is separately preserved as evidence.
- E: `benchmarks/track_e/round2_diagnostics.py`; `test_track_e_round2_diagnostics.py`.
  Zhang and Kahsay holdout comparisons are separate local research evidence.
- F: `benchmarks/track_f_synthetic.py`; `test_track_f_synthetic.py`.

Use existing native OEAL under `PYTHONPATH=src:.`. Scientific gate and original evidence
remain unchanged. SciPy and SymPy are optional where used; no new Actions workflow.

### Supplemental focused replay (He / Yuan / Lan)

This is an additional independent tranche within the same 24-paper queue, not a replacement.
See [paper-he-yuan-lan.md](paper-he-yuan-lan.md) for the source-bound, non-admitting entry
points and experiment gates. Independent current-main replays matched all numerical core
artifacts; ledger IDs differ only due to Python patch-version metadata. Six attempts to
overwrite evidence or inherit another paper's admission were rejected. No hardware claims.

- He: scalar FFRLS row update and independent information/SVD reference; forward-spin
  negative-magnetic-flux literal branch preserved. Source gate and covariance timing remain.
- Yuan: non-saturating rotating reference with Eq. 16 PIN residues and Eq. 19 total rotation;
  storage branches differ under limiting. Exact author anti-windup remains blocked.
- Lan: conditional three-pair pulse sampling, chirp and native PI comparisons; fixed-model
  Eq. 21 cannot explain all Table 5 cutoff frequencies under the examined definition.
  Actual ADC, filter and sweep-processing evidence still needed.

The other 21 DOIs retain their existing gates; scientific acceptance stays `not_evaluated`
for every row.

### Supplement R2 — bounded dynamic Delta, PIN state and ADC diagnostics

Independent additive replay: [paper-delta-pin-adc.md](paper-delta-pin-adc.md).
No replacement of the all-24 queue, previous evidence, or scientific gates.

- He: the related public patent CN120377745A identifies a recursive Delta refresh,
  but six cache interpretations and four forgetting schedules in the declared
  synthetic fixture do not resolve the literal negative-flux counterexample.
  Gate-passing rank deficiency, high-precision continuation and physical alternative
  are kept separate.
- Yuan: two candidate state realizations have nearly indistinguishable external
  current during 8192 limited ticks but very different internal integral registers.
  The author PIN state/epoch/frame remains unknown; this is not proof of author windup.
- Lan: 36 conditional shunt/quantization/weighted-peak cases exclude a common match
  within the tested low-side window. Two inverse fitted signed filters are not author
  filters. Of 80 sweep variants, 24 conditionally run closed-loop, 56 retain failures.

The numeric tests are synthetic and not a hardware test setting or a full-paper
acceptance. The other 21 papers remain on their existing next gates.
