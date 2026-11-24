# SPMSM_001 反向转矩查表控制

0.22° 与 0.28° 工况在原 −0.60 A 指令下均通过电流验收，窗末总转矩和加载后降速未达门槛。
本次检查按转子角度更新 q 轴指令后，是否能在同一电流限幅内恢复带载反向。
原对照见 [有槽电机反向转矩边界](p7-slotted-torque-boundary.md)。

## 查表与验收约定

- 使用上一轮 0°–1°、`id = 0` 的双网格静态场解。每个角度和电流节点取两网格较大的总转矩。
  先沿相对机械角线性插值，再由该角度下单调的 q 轴转矩切片反求电流。电角仍为
  `φₑ = φ₀ + 4θₘ`，磁链零位、材料和网格沿用原试验。
- 反向阶段在每拍开始使用该时刻的转角。两个起始角共用 **−0.12 N·m** 查表目标，为
  −40 mN·m 验收线预留 80 mN·m 的设计余量。指令范围为 −1.00 到 0 A。
  目标超出该角度的转矩切片时，输出相应电流边界并记录限幅。角度超出原表时沿用当拍预设电流，
  记录角度越界。正向阶段继续使用 +0.60 A 预设电流。
- 查表只更新电流指令。沿用同一 C PI 二进制和增益、20 kHz PWM、一拍门极延迟、
  12 V 母线、0.35 ms 的 50 mN·m 阻力矩阶跃以及 0.80 ms 观察窗。
  转矩达标仍要求正向峰值高于 +40 mN·m 且窗末低于 −40 mN·m。
  电流尾段仍要求连续至少两拍处于各自拍的目标 ±0.12 A，三相实际峰值上限仍为 1.00 A。
- 0.22° 和 0.28° 各作固定指令与查表指令的同角对照。用相同的 0.28° 查表输入把
  每个门极驻留段的场步一分为二，再核对 30 mA 的采样电流差门槛和 1 mN·m 的窗末转矩差门槛。
  0.19° 用原指令补算，用于缩小原带载验收的角度分界。

0.27°、−0.76 A 和 0.37°、−0.92 A 是测量表节点之外的双网格验证点，运行前冻结。相对当点
两网格较大的总转矩，查表偏差分别为 −0.032 和 −0.062 mN·m。这两个局部测点记录了插值误差。
按表内数据，达到 −0.12 N·m 所需的 q 指令约在 0.414° 触及 −1.00 A 限幅。
另在 −1.00 A 实算了两个限幅邻点。0.41° 的工作与复核网格为 −125.367 和 −122.471 mN·m。
0.42° 分别为 −118.789 和 −115.867 mN·m。两网格都在这两个角度之间跨过 −120 mN·m。

## 同角闭环实算

两组固定和查表轨迹在新占空比生效前完全一致，每个起始角各核对 5 个控制拍、42 个驻留段和
3 个热窗。反向指令于 0.25 ms 发出，查表首拍的 q 指令分别为 −0.72461 A 和 −0.82527 A。
两组都在 0.40 ms 采到负 q，较同角固定指令早一拍。

| 起始角与指令 | q 轴指令 / 采样末值 | 窗末总转矩 工作 / 复核 | 加载后转速变化 | 三相峰值 | 铜耗 |
|:---|---:|---:|---:|---:|---:|
| 0.22° 固定 | −0.6000 / −0.5527 A | −11.329 / −8.260 mN·m | +4.018 mrad/s | 0.4850 A | 49.83 µJ |
| 0.22° 查表 | −0.8229 / −0.7325 A | −82.957 / −80.052 mN·m | −6.329 mrad/s | 0.6428 A | 74.50 µJ |
| 0.28° 固定 | −0.6000 / −0.5528 A | +28.678 / +31.888 mN·m | +13.023 mrad/s | 0.4863 A | 49.83 µJ |
| 0.28° 查表 | −0.9234 / −0.8285 A | −81.175 / −78.217 mN·m | −3.900 mrad/s | 0.7288 A | 93.00 µJ |

两组查表均通过电流、总转矩反向、加载后降速和末态双网格验收。每组查表 11 拍均在量测表内，
负向电流指令和电压均无削顶，末段各有连续两拍进入 ±0.12 A 跟踪带。0.22° 和 0.28° 的铜耗
比各自固定指令高 49.5% 和 86.6%。窗末实际总转矩和查表目标之间仍有约 37–39 mN·m 差，
与短窗内电流跟踪误差同向。

0.19° 固定指令补算的末态总转矩是 −31.366 mN·m，加载后降速 0.484 mrad/s。其转矩验收
未达门槛，0.16° 和 0.19° 是目前固定指令通过与未通过的相邻实算起始角。

## 半驻留步复核

0.28° 的同输入复算保持 16 个控制拍、112 个门极驻留段和 8 个热窗，将驻留内场步从 112
增加至 224。工作网格调用次数由 447 增至 869，主机用时约 24.5 和 46.4 分钟。
独立验收的最大采样电流差为 0.220 µA，窗末电磁转矩差为 0.122 µN·m，
加载后速度变化差为 0.238 µrad/s。两次均通过电流、转矩、降速和末态双网格验收。

本结论覆盖公开二维场模型、理想开关、两个起始角和该短时窗口。查表逻辑运行在 Python
软件在环编排层，内环使用原 C PI。后续可在 0.28° 一侧对角度偏差与阻力矩变化补做离线复验，
以核对当前最小的带载降速余量。

## 复现

模型和环境依赖沿用 [带载反向](p7-slotted-reversal.md#本地复现)。解压复现包，并把
`source.zip` 解到 `model/` 和 `evidence/` 所在目录。已存的原生记录可直接独立回算。

```bash
set -e
export OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD/src"
mkdir -p outputs
python benchmarks/p7_slotted_torque_control_report.py evaluate \
  --static-scan evidence/static-scan.json --calibration evidence/calibration \
  --fixed evidence/fixed --runs evidence/runs --bundle model --point evidence/point \
  --holdouts evidence/holdout --limit-edge evidence/limit-edge \
  --web-output outputs/replay.js > outputs/report.json
```

从相同的静态扫点重新冻结 0.28° 查表输入，然后分别跑整驻留与半驻留场步。

```bash
solver="$(realpath ../xfemm-p7/cfemm/bin/femmcli)"
python benchmarks/p7_slotted_torque_control_report.py prepare \
  --static-scan evidence/static-scan.json --angle-cdeg 28 --output outputs/map-28.json
for steps in 1 2; do
  result="outputs/map-28-steps-$steps"
  if ! python benchmarks/p7_live_field_loop.py --xfemm "$solver" --slotted-bundle model \
    --protocol outputs/map-28.json --output "$result" --controller c-f32 \
    --startup back-emf --field-substeps "$steps"; then
    test -s "$result/summary.json" && test ! -e "$result/failure.json" || exit 1
  fi
done
```

复现 0.22° 用 `--angle-cdeg 22` 和 `--field-substeps 1`。0.19° 固定指令的输入有独立归档，
将 `--protocol` 指向 `evidence/runs/baseline-19/input.json`。独立验收用场步日志重建每拍起点，
再以 SciPy 的双线性插值加分段求逆回算查表指令。门极、电磁场、机械平衡和热反馈使用原有验收脚本。
