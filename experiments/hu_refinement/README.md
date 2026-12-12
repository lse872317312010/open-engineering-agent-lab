# T3 · 四档积分下的 Hu 与 PI 复核

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-step-refinement) · [登记协议](contract.json) · [完整记录](evidence/review.json) · [波形索引](evidence/index.json) · model_simulated

## 为什么再算两档

[上轮](../hu_margin/README.md)在 3.75° 正转、噪声种子 40423 时，按两档步长判定 Hu 的最差 10 ms 速度误差 RMS 较低。保持控制器和采样不变，单独加密开关驻留段的积分，这个方向能否保持？反转只复核上轮速度 RMS 余量最小的工况。6c8a037 预先登记，8429522 固定边界测试，e25cbd6 实现。按[项目宪法](../../CONSTITUTION.md)保留 #131 的原模型和对照。当前环境未检测到 MATLAB。

- [Hu 等](https://doi.org/10.1109/TTE.2025.3619989)的一自由度 FSCD 用既有实现，K = 0.4。对照为首次额定 q 轴 −3 dB 带宽匹配的解耦 PI。外环共用 motulator 速度 PI，不重新整定。参见[电热模型与许可](../hu_device/README.md)和[初角与导通曲线](../hu_angle/contract.json)。
- 控制器每 50 µs 读取测量值，PWM 半载波 25 µs，死区 750 ns。三段转子间距系数 1.015，惯量 0.002 kg·m²，从 ±9 到 ±10 rad/s，负载重复三段。沿用 SPMSM_001 磁链与转矩查表、母线与结温反馈、TI CSD17313Q2 的 4.5 V 典型导通曲线、early 时序和同组共享的 PCG64 测量扰动。
- [入口](__main__.py)核验三个上游包并将原求解器和时序检查统一绑定到每半载波 819200 个整数单位。[执行器](refine_run.py)将每个开关状态驻留段等分成 n = 1、2、4、8 个积分子步。n 不改变控制频率或空间网格。[复核器](refine_review.py)按[时间和判据模块](refinement.py)从三相 PWM 字重建边沿，检查子步时刻、ADC 采样区间和锁存，同时复用原输入、能量与热反馈检查。
- 正转 40423、67391、91753 和反转 67391 各 8 条。16 条 n ≤ 2 的原始 93 路指纹和 NPZ 摘要与上轮同机一致，索引复用原文件。新增 16 份 n = 4、8 的 NPZ。每份保存逐拍和控制通道，原始子步在运行时审查。

## 复算

在 Linux、Python 3.12 和支持 C++17 的 g++ 环境执行。仿真可以脱离在线服务运行。每次求解使用新输出目录。

```sh
cd experiments/hu_refinement
python -m pip install -r ../../benchmarks/hu_recovery/requirements.txt
python test_refine.py
python release.py
python refinement.zip --sweep --jobs 2 --out fresh --expect evidence/review.json
python refinement.zip --sweep --out fresh --verify
python refinement.zip --angle 3.75 --seed 67391 --direction 1 --jobs 2 --out my-run
```

- 单组允许 [0,360)° 机械初角，精度 0.001°，uint32 种子和 ±1 转向。选入 my-run/review.json 和同目录 8 份 NPZ 可在工作台复核。自定义工况只用于探索。默认单进程，最多 2 个。--full 保留体积较大的边沿与子步数组。
- --block 0 至 3 对应上述四个登记工况，可单独与完整记录对照。--verify 重算保存文件的判据。--expect 默认要求同机完全一致。跨机加 --portable 沿用[既有容差](../hu_paired/replay-contract.json)，要求时钟、测量输入、联合门限及主判据一致，报告指纹差异。CI 分四组从程序包独立求解，不读取归档波形。
- 在源码目录执行 python release.py 核验程序包、索引及归档。重新发布时先执行 python release.py --package，再用 python release.py --build fresh 或 --blocks 后接顺序排列的四个输出目录。归档目标须为空。

## 如何判定

每条 40860 拍，从零起算第 620 拍开始，共 40041 个完整的 200 拍窗口。要求最差速度误差 RMS ≤ 0.12 rad/s、绝对峰值 ≤ 0.20 rad/s、绝对相电流峰值 < 0.95 A、方向归一化行程 ≥ 1080°、全边沿方向正确、无错过锁存。每组相邻档的四条轨迹全部通过后才判方向。

取各自最差窗口，Δₙ = Huₙ − PIₙ。相邻两档必须严格同号，且较小的 |Δ| 大于 |Hu₂ₙ − Huₙ| + |PI₂ₙ − PIₙ| + 10⁻¹⁰，才分辨方向。共列 11 项，主判据固定为速度 RMS。组内 8 条均达标，且 2→4 和 4→8 都分辨出相同方向才算细档保持。正转三组都保持降低才支持本设置下的重复降低。

|方向和种子|Δ₁|Δ₂|Δ₄|Δ₈|细档判断|
|---|---:|---:|---:|---:|---|
|正 40423|−0.409350|−0.235493|+0.269948|−0.513091|未分辨|
|正 67391|+0.540306|−0.841510|+0.115014|+0.033172|未分辨|
|正 91753|−0.114897|−0.706394|−0.043447|−0.206592|未分辨|
|反 67391|−0.629553|+0.304394|−0.292158|+0.582194|未分辨|

表中单位为 mrad/s。32 条均达标，核对 1281312 个窗口。最小 RMS 余量为 0.002257077 rad/s，出现在反转 Hu、n = 2。12 个相邻档比较中仅原 40423 正转的 1→2 可分辨降低。该组 4→8 首次出现 ADC 码及锁存字差异的拍号为 Hu 第 6 拍、PI 第 14 拍，最差窗口起点均未移动。最早差异只能用于定位。

保留 PI 对照和 Hu 候选。三个种子不提供总体统计保证，步长筛查不能证明渐近收敛。后续应在相同 PWM 序列下隔离积分影响，再与闭环比较。低电流开关能量、热网络仍需校准，查表场模型和此处的数值复核不足以预测实机表现。
