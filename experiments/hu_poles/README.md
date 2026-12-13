# T3.2 · 双指令电流环的稳定性适用域

[工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-hu-poles) · [方程与预登记](PROTOCOL.md) · [复用清单](../../research/reviews/hu-poles.md) · [数学包](../../formal/hu-fscd) · [离线包指引](START.md)

**工程判断**　同一双指令控制器换了采样时刻，需要重新检查内部模式。合成 SPMSM 在电频率 3500/3 Hz、真实 L=0.32 mH、标称 L=0.8 mH、论文增益 G=0.4 时，整拍测量的谱半径约 0.9818835，输入前半拍测量后约 1.0205909。两个相邻整数纳秒采样年龄的区间判定相反。剩余电感、频率、增益和附加限制组合见原始数据。本例不提供硬件采样上限。

| 采样年龄 | 最大极点模下界 | 上界 | 固定线性模型 |
|---|---:|---:|---|
| 23,316 ns | 0.999997798985 | 0.999997798986 | 严格在内 |
| 23,317 ns | 1.000010041959 | 1.000010041960 | 有根在外 |

## 证据分层

1. **命题与条件**　沿用 [#103](https://github.com/lse872317312010/open-engineering-agent-lab/pull/103) 的分子代数。Lean 复核四状态 D 和五状态 Dτ 的矩阵、行列式及两个采样端点，保留队列零点与标称电气极点。整拍、匹配、参数常数且零电流邻域无饱和时，正的 Jury 裕量与 |P|<1 足以保证全部根在单位圆内。反向结论显式要求给出符合韦达关系的根对。条件中不包含场表、限幅、失配或超时。查看 [30 条依赖](evidence/axioms.txt) 和 [文件散列](proof.sha256)。
2. **实现对应**　[1,640 组完整矩阵](evidence/poles.json) 覆盖 5 个有符号电频率、13 个 L 比例、25 个增益及额外 15 个边界点。945 组在内、70 组边界、625 组在外。纸面增益的 65 组中有 5 组越界。8 个旧 Hu 差分矩阵全部复现。谱半径最大差 1.54×10⁻¹⁰。未沿用零极点抵消后的简化传函判定内部稳定性。
3. **时钟移植**　[400 组有限乘积](evidence/clocks.json) 只借用两条 40,860 拍时序。原后半拍共有 1,569 次保持旧字，含 507 次截止相等。每组均在 9 个指定时刻比较按拍实矩阵、按段复矩阵和批量复核。整拍取样时准时与迟到两组的末端最大奇异值大于 1 的工况数分别为 35/100 和 40/100，半拍旧测量时均为 67/100。对数是按 1 A、1 V 扰动归一化的线性敏感性。长时放大不能外推为安培数。
4. **追加试验**　由上述变化触发，独立冻结 [21 个采样位置](aperture.json)。[5,460 个常值工况](evidence/aperture/ages.json) 中 2,796 在内、2,664 在外。每个复状态系统保存 4 个 Acb 隔离根和 1 个结构零点，共 27,300 个区间记录。整数槽向外取整，单位 10⁻¹²，顺序为实部、虚部、模长的上下界。所有 [82 个相邻网格变号区间](evidence/aperture/changes.json) 已定位到相邻整数纳秒并分别验证，两端之外不宣称唯一性或单调性。与首轮重叠的 200 个时钟锚点逐项一致。
5. **适用域**　等级为 `model_simulated`。48 V 理想平均逆变、恒电频、无测量量化、固定 Rs 和等轴电感。独立研究 [饱和恢复](../../docs/t3-fscd-recovery.md)、[带载时钟](../hu_timing/README.md)、[固定 PWM](../hu_replay/README.md) 与 [器件热响应](../hu_junction/README.md)。本文不证明 P7 闭环稳定、温升精度、物理磁路正确性、固件运行时或器件安全。

## 仓库根目录复现

使用 Python 3.12。数值步骤只需要已提交输入与安装好的包。独立 CI 另做 Lean 编译。先核对存档，再选新目录跑生产器与独立判据。

```bash
cd experiments/hu_poles
python -m pip install -r requirements.txt
python -m unittest discover -v
python proof.py
python audit.py evidence
python audit_aperture.py evidence/aperture
python study.py --output repeat
python audit.py repeat
python aperture.py --output repeat-age
python audit_aperture.py repeat-age
python compare.py repeat repeat-age
python query.py --hz -710 --scale 0.52 --gain 0.53 --age-ns 16555 --output my-case.json
python query.py --check my-case.json
python package.py new-kit.zip
```

[自选参数](query.json) 单独记录，界面只导入本地 JSON。每个查询都会重新调用原保持段和独立指数模型，复核 Acb 根区间。命令行拒绝非法参数、已有输出、不能分离的根和漂移。浏览器检查度数、复频探点、数值一致性与 SHA-256 摘要，无法鉴定文件来源。旧版无摘要文件可用 `python query.py --check old.json --output checked.json` 重新导出。重算以 Python 为准。

使用已安装的 elan 在同一目录执行 `python proof.py --fresh`。可选地先在 `formal/hu-fscd` 运行 `lake exe cache get Mathlib.Tactic.Ring Mathlib.Tactic.NormNum Mathlib.Tactic.Linarith Mathlib.Data.Complex.Basic Mathlib.LinearAlgebra.Matrix.Determinant.Basic`。该命令只加快依赖获取，未获取缓存时仍能从源码编译。原输入的版本和散列见 [contract.json](contract.json) 与 [members.json](members.json)。首轮冻结 `915cd37`、生产器 `8116a3c`、原始输出 `73224d4`。追加试验冻结 `7f545b9`、生产器 `45caf29`、输出 `f11c93f`。两轮结果分别见 [首轮复核](evidence/review.json) 与 [追加复核](evidence/aperture/review.json)。
