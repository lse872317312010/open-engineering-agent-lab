# He、Yuan、Lan 论文模型的离线数值见证

对应 [论文准入约定](paper-model-contract.md) §3–5。所有新增内容位于样例、基准和测试。
不注册控制器或 verifier，不修改旧测量记录或生产路径。来源为手工核对的数学转录。
每个新目录排他创建。以下命令从 OEAL 根目录执行，复用 pyproject 声明的依赖。

```sh
export PYTHONPATH=src:.
export OPENBLAS_NUM_THREADS=1
python -m benchmarks.he_ffrls outputs/he-ffrls
python -m benchmarks.yuan_rotating outputs/yuan-rotating
python -m benchmarks.lan_sweep outputs/lan-sweep
python -m unittest discover -s tests -p 'test_he_ffrls.py'
python -m unittest discover -s tests -p 'test_yuan_rotating.py'
python -m unittest discover -s tests -p 'test_lan_sweep.py'
ruff check .
python -m pytest -q
```

三个基准调用现有 paper-ingest、generate-algorithm、run-algorithm 入口。
每个分支都有 source、spec、model、sequence 和 run 下的原始 CSV 与回执。
evidence.json 记录科学状态、逐支指标及散列，ledger 保存不可变对象。
view.json 用现有 model_view 的节点、配置和信号引用 streams 下的采样文件。
公开 CLI 可用任一分支目录重放，以下以 He 为例。

```sh
d=outputs/he-ffrls/rpm2000_printed
python -m oeal run-algorithm "$d/model.json" --paper examples/paper/he_ffrls.md \
  --source "$d/source.json" --sequence "$d/sequence.json" --output "$d/second-run"
```

## 证据边界与验算

- [He](https://www.mdpi.com/1424-8220/26/3/1072) 式 (9) 逐行执行，
  模型在同一个完整 PWM 时段的四个标量观测上顺序更新。来源、时基、符号和假设见
  [转录](../examples/paper/he_ffrls.md)。印刷式 (6)–(7) 的 Δ 由外部固定先验计算，
  与由式 (1)–(3) 推导的双样本消元并列。后者消去恒定反电势实部，
  independent 行序为实部差、首个虚部、零行、第二个虚部。
  anchored 实部以首次放行时刻作差，相关噪声未经建模。
  主试验每个放行周期首行遗忘一次，其余三行 λ=1。per_row 每个槽均遗忘，包括零行。
  门控跳过时四行全零，λ=1。独立信息矩阵与带先验的加权批量 SVD 复核后验，
  用三列特征尺度 [100,200,20]，满秩判断排除先验，阈值为最大奇异值的 1e−10。
  零速拒绝磁链可辨识性。负磁链保留并拒绝物理解读。
  固定转速电气漂移逐半拍对照闭式 ZOH，允许误差 2e−7 A，归一化后验误差 1e−6。
- [Yuan](https://ira.lib.polyu.edu.hk/handle/10397/118336?mode=full)
  接受稿式 (16) 独立部分分式展开，式 (19) 信号顺序见
  [转录](../examples/paper/yuan_rotating.md)。闭环对照运行独立复数二阶递推和精确 ZOH。
  ε 分别为 2e−7 A、2e−6 V，式 (5) 简化环与约分响应差小于 1e−11 A。
  null 零参考对照用于识别反电势启动暂态。逆 Park 在发令时，下一拍加载静止坐标电压。
  两种存储假设在未限幅时必须相同，压力工况保留分歧。反算恒等式只作诊断。
  论文中的后向计算反馈、A/B 符号和限幅几何仍需额外证据。
- [Lan](https://www.mdpi.com/1996-1073/18/16/4306) 图 3、6、11、19 及
  式 (3)、(9)–(20) 的范围见[转录](../examples/paper/lan_sweep.md)。
  原 lan_lq_pulse 估计器用于三对脉冲，合成门槛拒绝 ΔI 小于 0.01 A 的观测。
  以图 19 的 Chirp 为主，同频多正弦作独立对照。按式 (9) 取反馈比输入，
  图 11 的倒数方向作为反例。高频相位斜率估延迟后重扫，低频各点全部参与式 (19)。
  用 simulate_foc 的半拍装载和原生 PI 验算式 (20)，保留全部候选及带宽下降。
  独立计算离散 RL 频响及闭环阶跃差分 FFT。电流和电压容差 2e−7 SI，
  开环相对误差和闭环复频响绝对误差上限均为 2e−6。
  部分理想脉冲超出表 1 额定电流，仅用于比较观测方法。禁止据此实施硬件激励。

代码只作转录、时钟与端口适配、独立参考和证据导出。动力学、坐标变换、RK4、PI、
平均逆变器、CLI、SI 流、账本和视图使用本仓库既有实现，线性代数与 DFT 使用 NumPy。
各 benchmark 的零退出码只表示限定组件通过数值检查。正式准入保持 blocked，
scientific_acceptance 保持 not_evaluated。此处没有执行 Lean 或作者台架验证。
