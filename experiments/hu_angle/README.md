# T3 · 机械初角、导通压降与论文算法对照

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-rotor-angle) · [输入契约](contract.json) · [验收记录](evidence/review.json) · [合成时钟反例](external.json) · model_simulated

## 为什么做这组实验

以前的 A/B 工况同时变化了机械初角和转子分段间距，难以单独归因。v78 的电热闭环只用 C 组 142.15°。这次保持 C 组 1.015 间距系数、惯量 0.002 kg·m²、方向归一化 ±9 至 ±10 rad/s、三段转子、三次相同负载序列、噪声种子 40423 不变。仅在角度试验改变初始机械位置，器件试验只在 142.15° 改变导通支路。每项都配对正反转、两种内环和两档积分次数。没有再调参。

- 先在 bf0fa65 固定问题、参数、试验范围和判据，eafe9f4 登记极限与负例，8b96534 接入闭环，098be5e 增加独立复核。以 #128 的 5b1f5eb 为基线。未发现可用 MATLAB。本实验按[项目宪法](../../CONSTITUTION.md)复用[已验证的 v78 模型和许可证](../hu_device/README.md)、[任务调度工具](../hu_schedule/README.md)及其确定性开源工具链。
- [Hu 等的论文](https://doi.org/10.1109/TTE.2025.3619989)对应已有的一自由度 FSCD 实现，K = 0.4。比较 OEAL 解耦 PI 与双指令电流环，两者首个额定 q 轴 −3 dB 交点误差须在 0.1% 内。共享 motulator 速度 PI、载波、锁存、死区、场表和热状态方程。电流、开关字、速度、热量随各控制器输出重新计算。此处做算法迁移试验，未复现实物平台。
- 第一步由人或研究 Agent 将论文与实现对应并建立契约。随后 Python 按契约展开同输入对照、调用原闭环、独立评分、保留失败工况。正常运行和 CI 都不依赖在线 LLM。当前只支持已审查的这对控制器，不支持直接输入任意 PDF 生成新的控制律。
- 4.5 V 典型曲线用于 0°、3.75°、7.5°、59.5°、142.15°、359.25° 共 48 条。另以 P6、8 V 典型和 4.5 V 最大初值分别在 142.15° 跑 8 条。采用 v78 提前启动调度，50 µs 一拍，共 40,860 拍。主试验一共 72 条，组成 18 个算法对照、20 个角度对照、12 个导通支路对照。角度未穷举。默认只对表内姿态和工况给出结论。

## 参数从哪里来

[Texas Instruments CSD17313Q2，SLPS260E](https://www.ti.com/lit/ds/symlink/csd17313q2.pdf) 第 3 页 5.1 表给出环境 25 °C、漏极 4 A 下的导通电阻。VGS 为 3、4.5、8 V 时，典型值分别为 31、26、24 mΩ，最大值为 42、32、30 mΩ。PDF 的 SHA-256 已记录在契约。第 6 页图 8 只读取黑色 4.5 V 与红色 8 V 倍率曲线。以 25 °C 为 1，在 −25…150 °C 按 25 °C 读点，取约两位小数。拒绝外推和使用没有温度曲线的 3 V 档。

将表值当作 R25。每拍用上拍末结温查表，首拍 25 °C。R[k] = 0.001 × R25(mΩ) × 线性插值倍率。每个驻留段只沿原串联压降路径扣除一次导通能量。保留 P6 每拍 6 个等效开关事件、20 µJ/A 的系数和三节点热网络。P6 对照保持 20 mΩ 和 0.004/K。max45 将 25 °C 最大值与典型温度倍率组合，仅作敏感性探针。

表格测试电流与本实验低于 0.95 A 的工作区不同。栅压只切换导通参数，不改变栅极波形。三相等效电阻的模型未辨识二极管独立损耗、开断能量、寄生参数或板级热阻。磁场沿用 SPMSM_001 的分段二维查表。不能把结果用作器件选型、实物效率或额定温升结论。

## 一键展开实验

Linux、Python 3.12、g++。在仓库根目录执行以下命令。只下载文件时将 [angle-study.zip](angle-study.zip)、[replay.zip](../hu_device/evidence/replay.zip) 放在同一目录，省略参数 --kit 及其路径。外部时钟另外需要 GNU patch 和 [controller-clock.zip](../hu_schedule/controller-clock.zip)。安装依赖后可离线计算。每次使用全新输出目录。

```sh
python -m pip install -r benchmarks/hu_recovery/requirements.txt
cd experiments/hu_angle
kit=../hu_device/evidence/replay.zip
python test_angle.py
python release.py
python angle-study.zip --kit "$kit" --angle 3.75 --direction -1 --model typ45 --jobs 2 --out local
python angle-study.zip --kit "$kit" --angle 3.75 --direction -1 --model typ45 --out local --verify
python angle-study.zip --kit "$kit" --sweep --jobs 3 --out fresh --expect evidence/review.json
```

- 自选机械角限 0 至 359.999°，至多三位小数。方向 1 为正转，−1 为反转。电阻档位为 p6、typ45、typ80、max45。一次命令固定角度、方向和器件，自动比较两个内环，分别积分一、两次。--sweep 始终使用预登记条件。--full 另存每个子步的 93 通道文件，体积较大。
- 输出 report.json、逐拍 NPZ 和独立读回的 review.json。将 review.json 和四份逐拍 NPZ 同时导入网页的“自动复算”。外部时钟另选该目录的 clock.csv。网页负责检查文件关联和可从逐拍记录复核的指标，完整场路和子步验收在 Python 运行时完成。源日志真实性不做认证。
- 在受控同机复算时，--expect 要求完整一致。跨机可附加 --portable，保留父实验容差，必须保持每条物理、时序和全部时钟判据。所有不相等的原始通道摘要和结论方向变化都要列出。该容差不涵盖新器件参数的物理不确定性。
- [发布索引](evidence/index.json)指向 64 份新 NPZ，另 8 份完全一致的 P6 对照复用 v78 的 feedback/replay.zip 字节区间。release.py 逐个验证文件、模型和可执行包，重建完整清单并重新评分。仅制作新版本时运行 python release.py --package 与 python release.py --build fresh，不覆盖旧证据。

### 外部时钟的时序反例

```sh
clock=../hu_schedule/controller-clock.zip
python "$clock" --example clock.csv
python angle-study.zip --kit "$kit" --angle 17.625 --direction 1 --model typ80 \
  --clock-tool "$clock" --clock clock.csv --out external-run --jobs 2 --expect external.json
```

合成输入在锁存截止前 1 ns、恰好截止、晚 1 ns 提交。四条记录各漏更 82 次，其中 41 次压线，均物理通过、时序失败。压线继续使用上一拍 U2，若首拍漏更则保持初始化比较值。该负例独立于主扫描。替换为自己的四列日志时去掉 --expect external.json，遵守[时钟契约](../hu_schedule/README.md)。

## 如何判定

从零基第 620 拍起，40,041 个连续 200 点窗口全部 RMS ≤ 0.12 rad/s、速度误差绝对峰值 ≤ 0.20 rad/s、行程 ≥ 1080°。全程方向正确、每相峰值 < 0.95 A、锁存零漏更。分别核对每档。差值定义为候选减基准。粗细差值严格同号且两者绝对值均超过两方案各自步长差的绝对值之和加 10⁻¹⁰（SI 数值）才判升降。未分辨不等于相同。

独立检查按已有网格与载波重建场、转矩、传感器、功率、热平衡及施加字。电阻使用与运行时分开的插值实现复核，检查了 701 个温度点。错误角度、冻结电阻、错移一拍、串用波形、时序判定反转、遗漏一档都会导致检查失败。跨平台回归保留各自的数值与指纹。

## 观测与后续

主扫描 72 条均通过物理及时序判据。8 条 P6 对照的 93 个原始通道摘要与逐拍波形文件精确复现。全组母线取能减去电机输入和桥损的累计差最大 1.56 × 10⁻¹² J 以内，说明离散端口记账一致。4.5 V 典型组中最差的速度窗口在 3.75° 反转、Hu、细步长，起始拍 34507，RMS 为 0.115193 rad/s，距限值约 0.004807 rad/s。

18 组相同工况的算法对照里，速度 RMS 只有 3.75° 正转、4.5 V 典型这一组能分辨出 Hu 较低。另 17 组未分辨。相电流绝对峰值在 12 组变高、6 组变低。不能据此给出单一优胜算法。

20 组只改初角的比较中，速度 RMS 降低 13 组、升高 5 组、未分辨 2 组。12 组仅改导通支路的比较中，导通热量方向全部可分辨，速度 RMS 方向均未分辨。两组预期的导通变化与结果一致。优先在 3.75° 附近增加独立角度与测量噪声种子，分离角度与量化响应，另需低电流开断特性支撑开关耗能。
