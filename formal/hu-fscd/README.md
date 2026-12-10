# Hu 1-DOF FSCD: Lean/Python 对照

本实验只验证 [Hu 等的电流控制论文](https://ira.lib.polyu.edu.hk/handle/10397/116302)
关于互补零点分配（式 11、16）在仓内 SPMSM 实现中的一条代数契约。
数值复现见 [实验记录](../../docs/reproduce-hu-fscd.md)。不新建证明 Agent，也不改
主电机模型、控制器或部署路径。

## 契约

用二元组 `(a,b)` 表示实 dq 矩阵 `[[a,-b],[b,a]]`，共轭对应伴随矩阵。
令 A=Φ₁、B=Φ₂、`t=z⁻¹`。第一路 `U=x·Ā+t·((1−x)·Ā+B̄)`，
第二路 `V=Ā+y·B̄+t·(1−y)·B̄`。合成分子为 `N=A·U+t·B·V`。
Lean 证明每个系数都是标量矩阵，`N(1)=|A+B|² I`，以及 `y=1` 时
二次延迟项消失。“标量矩阵”不是说在复频率下响应的值是实数。

固定 `A=(2,3)`、`B=(−1,4)`，按 `t⁰,t¹,t²` 排列，单/双指令分别得
`[13,20,17]`、`[26,24,0]`，和均为 50。去掉第二路前导 `t` 仍通过
DC 检查，但双指令的常数项从 `(26,0)` 变成 `(53,11)`。这里 `t=0` 取
多项式常数项，并非调用 `paper_loop(z=0)`。`B=−A` 时分母为 0：代数
恒等式仍有效，但归一化无效，Python 的频域和时域入口都拒绝该输入。

**为什么从式 (8)、(11) 展开，而不直接抄迹公式？** 按通常的矩阵迹定义，
交叉项是 `tr(adj(A)·B) = 2 Re(Ā·B)`，并非作者接受稿式 (12b) 中
`2 tr(A·B)` 的字面读法。上述同一组数据的两种读法分别得到 20 和 −56；
后者还会让式 (14) 算出的归一化分母从 50 变成 −26。这个对照只针对接受稿
印刷公式的矩阵迹读法，不涉及作者实际代码或实验台架。

## 分开验收

- **代数：** Lean 检查通用恒等式和精确整数样本。独立审计命令只允许 Lean
  标准公理 `propext`、`Quot.sound`、`Classical.choice`，拒绝 `sorryAx`
  和自定义公理。
- **一致性：** Python 用固定系数作独立参考，调用实际 `paper_loop`，在四个
  非 DC 点检查两路的整个 2×2 频响矩阵；不从被测函数生成期望结果。
- **数值实验：** 原有实验分别检查带宽、串扰和独立积分。这个代数结论不证明
  电机模型正确、闭环稳定、浮点鲁棒、抗饱和、IPMSM 适用或真机时序。

该子包使用固定 Lean 和 Mathlib，不依赖 Docker 或 WSL。安装 elan 后，从仓库
根目录执行：

```bash
(cd formal/hu-fscd && lake exe cache get Mathlib.Tactic.Ring Mathlib.Tactic.NormNum && lake build)
python formal/hu-fscd/audit_axioms.py
python -m pip install -e '.[dev]'
python -m unittest discover -s tests -p 'test_hu_fscd*.py' -v
```
