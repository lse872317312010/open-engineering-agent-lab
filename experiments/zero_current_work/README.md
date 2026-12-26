# SPMSM_001 的零电流周期功

**−3.136 mJ 在原始转矩表中已经存在。** 对 819 个工作点按电流和角度筛选，
91 个零电流点逐点重解后与原表完全一致。取整周期的等距梯形积分与周期三次样条
解析积分相差 2.6×10⁻¹⁸ J。把机械角步长从 1° 减到 0.5°，原生转子块积分的
偏置仅改变约 0.103%。同一个场解采用气隙取矩时，整周期净功则接近零。

本研究针对 [#144](https://github.com/lse872317312010/open-engineering-agent-lab/pull/144)
的已知例外，仅做模型仿真诊断。保留原转矩表、算法和验收限值。数据能区分处理方法对
读数的影响，尚无空间网格收敛、跨求解器或实物转矩证据。

## 同一批场解的对照

三相电流固定为零。以原始滑移带内圈角 22.5° 为起点，正向走过 90° 机械角。
每个角度独立求解，整数角点在两种步长中共用。表内都是有符号整周期功，单位 mJ，
按 0.05 m 叠长折算。详细数据见 [主报告](report.json) 与 [圆环报告](rings/report.json)。

| 取矩途径 | 1°，91 点 | 0.5°，181 点 |
|---|---:|---:|
| 原生转子加权应力张量，块积分 22 | −3.136069 | −3.132840 |
| 原生滑移气隙 `bc_ag2` | −0.003124 | +0.000268 |
| 两圈磁矢势独立复算，保留至 257 阶 | −0.002102 | +0.001225 |

- 按 [预设筛查](PROTOCOL.md)，块积分步长差与两种网格上的气隙净功都小于对应
  块积分绝对偏置的 10%。因此偏置对取矩方法敏感。1° 上原生块积分的平均转矩
  约 −1.9965 mN·m，瞬时峰值约 1.518 N·m，两个尺度相差很大。
- 原生气隙的 1 至 258 阶磁场系数重构转矩，与接口相差至多 2.89×10⁻¹⁵ N·m。
  在 4 个解的副本上把导出半径除以 100，相应场量按比例变化，转矩中的尺度抵消。
  这不证明原始场量的绝对单位正确。副本与原始扫描始终分开。
- [独立圆环计算](ANNULUS.md) 从半径 27.1833 和 27.5167 mm 的两圈各 516 个节点
  读取磁矢势。257 阶解析求和与重建后中点积分相差至多 6.99×10⁻¹⁴ N·m。
  但与原生气隙通道的瞬时转矩均方根差为 **0.01117 N·m**。净功同样小，
  仍不能把两条瞬时转矩互换。各阶截断结果及节点数据均保留在 [rings](rings)。
- [场能对照](FIELD.md) 按机械输出为正，比较从起点到每个角度的 $W+E(θ)-E(0)$。
  取全区域三角形能量加滑移带能量，0.5° 下块通道的残差均方根为 1.928 mJ、
  绝对峰值为 3.262 mJ，气隙通道分别为 0.199 和 0.386 mJ。
  两者共用场解。主报告同时保留了不含滑移带的结果，未用末点替代沿程检查。


## 固定场解，只改变权重如何影响转矩

[权重诊断](MASK.md)将每一组连续权重与逐节点按严格大于 0.5 取 1 的结果配对。
区域权重和均匀权重产生完全相同的二值节点，与原生块积分 22 一致。单元面积权重
有 238 个二值节点不同。表中的差为二值减连续，所有周期功均为 mJ。

| 权重方程 | 1° 连续 | 1° 二值 | 1° 差 | 0.5° 连续 | 0.5° 二值 | 0.5° 差 |
|---|---:|---:|---:|---:|---:|---:|
| 区域面积平方根 | −1.587237 | −3.136069 | −1.548832 | −1.583895 | −3.132840 | −1.548945 |
| 均匀 | −1.587237 | −3.136069 | −1.548832 | −1.583895 | −3.132840 | −1.548945 |
| 单元面积平方根 | −1.985637 | −1.860853 | +0.124783 | −1.982318 | −1.857256 | +0.125062 |

0.5° 下，区域权重二值化的配对差绝对值约为原生块积分绝对值的 **49.44%**。
连续解仍有 −1.584 mJ 的净功。改用单元面积权重时，二值化的作用方向也改变。
这里比较的是固定场解上的后处理选择，不能把该比例解释为真实误差的分解，或用作通用修正。
区域与均匀两路的连续解也只是在表中精度下相近，不能视为两个独立实验。

[权重记录](masks/records.npz)包含完整节点坐标、三角形索引、原生二值权重和三种
连续权重、各角度的原生读数及参与应力求和的节点磁矢势。37 930 个单元中 14 215 个
至少有一种权重不恒定，涉及 19 715 个节点中的 7 519 个。用这些节点重建线性形函数
梯度、磁通密度和麦克斯韦应力，在 181 个角度上分别与六种原生块积分比较。
最大绝对差 **3.78×10⁻¹⁴ N·m 以内**。原生默认值与先前 Lua 读数逐点相同。
详见[摘要](masks/report.json)和[逐角度比较](masks/trace.csv)。

独立求和仍使用原场解和原生连续节点权重。探针中读取连续区域权重使用的数值 5
依赖固定源码的分支行为。移植到其他版本前须复核。原生默认路径始终单独运行。
## 这一等距周期插值为何保留原表积分

原表共 819 个工作点。按电流和角度筛出 91 个零电流点，在机械角 0° 至 90°
上积分。设均匀步长为 $h$，单位为 rad，$T_i$ 为结点转矩，$m_i$ 为三次样条在该点的斜率。
对单段三次 Hermite 多项式逐项积分，

$$
\int_{\theta_i}^{\theta_{i+1}} T(\theta)\,d\theta
= \frac{h}{2}(T_i + T_{i+1})+\frac{h^2}{12}(m_i-m_{i+1}).
$$

周期样条满足 $m_0=m_{90}$，相邻斜率项抵消。首尾转矩同时换为两者均值，
保留了梯形积分中两个半权端点的和。因此，在**这组等距结点、整周期、周期边界**
下，样条与梯形法的积分应相等。这个结论不涵盖任意小区间、非等距采样或带载动态轨迹。

[PeriodicWork.lean](PeriodicWork.lean) 用 Lean 4.29.0 核验了分段求和、斜率消去和
端点平均等 5 项代数声明，仅用标准公理。它从给定的单段公式出发，不替代连续函数的
积分推导、浮点舍入分析或物理验证。可另运行 `python check_identity.py --lean /path/to/lean`。

## 离线验收

从本目录运行。记录环境为 CPython 3.12.14、NumPy 2.2.6、SciPy 1.15.3。
末条命令包含改写角度、电流、磁场读数、摘要和档案完整性的负例，具体断言见
[主试验](test_work.py)、[圆环](test_annulus.py) 和 [权重](test_masks.py) 测试。

```bash
python -B archive.py
python -B annulus.py
python -B masks.py
python -B -m unittest discover -v
```

[压缩记录](evidence.zip)包含原表零电流列、求解器原始读数、逐点散列、四组尺度对照、
磁场能量记录以及[摘要](report.json)。程序先核对归档字节，再对原始读数复算。
不需要安装 xFEMM。这里不会重解有限元方程。只读核验成功说明记录自洽，
各项物理结果由 `screens` 单独判读。归档不含求解器、原模型及完整场解。

## 从源输入求解

[方案](PROTOCOL.md)指定了原表、模型和求解器版本。
[补充方案](FIELD.md)另行指定了磁场能量的范围。两种取矩共用每个角度的同一个解。
角度步长变化不涉及空间网格加密。运行目录必须是新目录。
从本目录执行，`FEMMCLI` 指向编译所得可执行文件。

```bash
set -eu
root=$(git rev-parse --show-toplevel)
dest=$(mktemp -d)
source_commit=bb1c74c922552124d116068a50013cc9a0defc7c
git -C "$root" fetch origin "$source_commit"
git -C "$root" show "$source_commit:experiments/hu_wrap_work/hu-wrap-work.zip" > "$dest/kit.zip"
python native.py "$dest/kit.zip" "$FEMMCLI" "$dest/sweep" --jobs 2 --solutions "$dest/solutions"
python scale.py "$dest/sweep" "$dest/solutions" "$FEMMCLI"
python energy.py "$dest/sweep" "$dest/solutions" "$FEMMCLI"
python verify.py "$dest/sweep" --publish
python verify.py "$dest/sweep"
python extract_rings.py "$dest/sweep" "$dest/solutions" "$dest/rings"
python annulus.py --local "$dest/sweep" "$dest/rings" --solutions "$dest/solutions"
```

两次 `verify.py` 分别独占写入和只读复算同一摘要。在独立构建中，应核对
`matches_reference_binary` 和逐点差异。编译器、库和平台都可能影响位级复现。
严禁以尺度扰动产生的副本替换原始场解。

## 从原始场解检查权重

拿到原始扫描的 181 对 `.ans`、`.fem` 后，把 `SOLUTIONS` 指向解目录。
这两条命令将节点投影与原始场解逐点对照，不需要编译外部程序。

```bash
python -B annulus.py --solutions "$SOLUTIONS"
python -B masks.py --solutions "$SOLUTIONS"
```

若要重新采集六种权重的原始读数，另将 `XFEMM` 指向已按下文构建的固定版本源码，
在本地用 g++ 和 Bash 执行下列命令。此补充对照按散列绑定原始解。独立构建得出的
其他解若与原始字节不同，会停止本项对照，不能替代其输入。

```bash
dest=$(mktemp -d)
bash build_mask.sh "$XFEMM" "$dest/observer"
python -B measure_masks.py "$dest/observer" "$SOLUTIONS" "$dest/frames"
python -B masks.py --pack "$dest/frames" "$dest/compact" --solutions "$SOLUTIONS"
python -B masks.py --local "$dest/compact" --solutions "$SOLUTIONS"
```

## 版本和许可

- 本实验原始提交 [4bbd898 的 MIT 许可](https://github.com/lse872317312010/open-engineering-agent-lab/blob/4bbd8982537a3ff7a1f6c93240561bf1a7869971/LICENSE)
  适用于当时发布的工程代码。当前版本的授权范围和例外见[仓库许可](../../LICENSE)，
  既有授权不受影响。第三方材料保留各自的许可。
- 参考电机来自
  [Pyleecan](https://github.com/Eomys/pyleecan) 的 SPMSM_001，按 Apache-2.0 处理。
  源提交 `8654bd49fc005fdb19a38b1e39cd5d06198cdac1`。沿用 OEAL 的 grid0-open
  派生模型和二维材料约定。原始 Lmag 为 0.95 m，铁芯长度为 0.05 m，
  不据此解释磁体质量、端部或磁体损耗。
- [xFEMM](https://github.com/crobarcro/xfemm/tree/1dba5a3133ad1619d6c767edd7f6aa52a6d7a085)
  为外部求解器，适用 GPL-3.0 或更高版本。构建含 Triangle 与 Lua，须分别核对上游许可。
  主实验以独立进程调用 `femmcli`。权重探针在本地链接固定版本的静态库，
  重新分发链接产物时须单独审查所有适用许可。此处只提供自编探针源码与计算记录，
  不分发求解器、网格程序或探针二进制。NumPy 和 SciPy 采用 BSD-3-Clause。
- 本次在 Linux 上用 CMake、Ninja 构建 Release，子模块 tangle 固定
  `b5d51ad8639526a83576b42aee5ce1ef82d96e9b`。在相应 xFEMM 仓库根目录运行
  `cmake -S cfemm -B build -G Ninja -DCMAKE_BUILD_TYPE=Release`，再运行
  `cmake --build build --target femmcli-bin --parallel 2`。
