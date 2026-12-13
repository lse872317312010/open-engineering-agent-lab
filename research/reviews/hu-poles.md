# T3 采样电流环 · 工具选型与复用

产品问题是判断 Hu 双指令的增益和电流采样约定在什么条件下能支持内部稳定性声明。范围是合成 SPMSM 零电流附近的离线模型。新代码仅做代数适配、调用旧保持段、根集合与单位约束、实验编排、证据和展示。未新增电机、逆变器、求解器、调参器或控制器。该环境没有 MATLAB 可执行文件。

| 依赖与许可 | 复用接口 | 能提供的证据与限制 |
|---|---|---|
| [论文接受稿](https://ira.lib.polyu.edu.hk/handle/10397/116302) · [DOI](https://doi.org/10.1109/TTE.2025.3619989) | 式 5、7、8、11、16，仓内一自由度实现 | 保留 #103 对迹与首个延迟的解释。复算代码来自仓内，不分发论文，未运行作者台架 |
| [#103 版本](https://github.com/lse872317312010/open-engineering-agent-lab/tree/3983d39bfdd1a55cc12dc948160798e97aacfc8e) 与 #117 恢复实验 · MIT | 原 `HuFSCD/Numerator.lean`、`Case.substep`、`paper_parts`、`Loop.command/hold/jacobian`、`Reference`、`plant` | 原分子和工具链文件逐字复用。校验来源后加载指定源码。频响约分无法覆盖全部内部模式 |
| [Lean 4.29.0](https://github.com/leanprover/lean4/releases/tag/v4.29.0) 和 [Mathlib](https://github.com/leanprover-community/mathlib4/tree/8a178386ffc0f5fef0b77738bb5449d50efeea95) · Apache 2.0 | `Matrix.det_succ_row`、`Complex.normSq`、`ring`、`linarith`、`#print axioms` | 复用仓内固定清单。仅证明给定状态方程的条件结论。没有建立新仓库或声称完成通用控制理论库迁移 |
| NumPy 2.2.6 与 [SciPy 1.15.3](../licenses/SciPy-1.15.3.txt) · BSD 3-Clause | `expm`、`eigvals`、`linear_sum_assignment`、`brentq`、SVD | 同步参考、有限差分、根配对和候选交点。普通浮点值不能证明严格边界 |
| [python-flint 0.9.0](https://github.com/flintlib/python-flint) · [绑定许可](../licenses/Python-Flint-0.9.0.txt) · wheel 标注 MIT AND LGPL-3.0-or-later | FLINT 3.6.0 的 [Acb 多项式根隔离](https://flintlib.org/doc/acb_poly.html) 与 Arb 实区间 | 已检查本地 wheel 的元数据与随附 FLINT、GMP、MPFR 许可。只提供包名和版本。用户环境安装官方二进制，复算包不携带这些库 |
| [带载时钟实验](https://github.com/lse872317312010/open-engineering-agent-lab/tree/d46499eba7079dfb62464d08929246819af7e8cb/experiments/hu_timing) · MIT | `clock_check.schedule` 与两份已存 NPZ | 审计每次已存后半拍所有者、比较字、ADC 和截止时刻。原始归档只存后半拍锁存，前半拍按 U₂[k−1] 的契约还原。不引入实测时钟声明 |

## 可复核性

- 本地工具链由 Lean 官方 Linux 压缩包校验，SHA-256 为 `089f7e513ed3e9436d191f4986330c0b53809c86b5997f5eb7f25550c374fa48`。Mathlib 缓存服务在本环境不可用，按锁定提交从源码构建所需模块。构建后运行 30 条定理的传递公理检查。
- 先前接受稿的分子核验、完整四状态和固定采样年龄的五状态证明分开标注。故障注入覆盖缺报告、附加公理、符号、重根、采样偏移、丢失比较字、错误归一化和伪造边界。
- `acb_poly` 对象相等性无法代表系数相等。最初的单元测试观察到两个相同多项式对象不相等，残差多项式次数为 −1。已改为精确逐系数比较，原手算常数不变。重复根的独立负例继续要求失败。
- 只在原始四阶多项式外保留一个结构零点。实轴模相同的非实根各自记录，额外的实系统共轭半谱由模型的实块结构决定。无法分离时必须报错，禁止给出单侧置信标签。
