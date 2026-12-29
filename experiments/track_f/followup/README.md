# Track F 原生仿真实验与逐篇复算

入口是 `replay/index.html`，四个论文目录可独立阅读和导出原生 CSV。
在指定提交 [1bf3f1e](https://github.com/lse872317312010/open-engineering-agent-lab/commit/1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f)
上，另有 `replay/existing/index.html` 展示原有合成基准的独立复算。
`replay/baseline/index.html` 保留[第一组组件实验](../README.md)。
本目录不改动原生求解器、控制器、注册表、原有基准与 CI。

## 本地重跑

使用一份干净的、分离 HEAD 的 OEAL 检出。以下命令从仓库根目录运行。
补丁是累计的全部新增文件，请勿叠加在旧版 Track F 补丁上。
也可使用 [2afcdca](https://github.com/lse872317312010/open-engineering-agent-lab/commit/2afcdca77f75e93babd9d613a26ef5111f49a2e3)，
其原始树中没有 `benchmarks/track_f_synthetic.py`，因此该版本跳过 `existing`，
不将另一个提交的文件移植过去。两版均运行四篇组件和四篇原生实验。

```sh
git rev-parse HEAD
git apply --check ../OEAL-Track-F-Native-1bf3f1e.patch.txt
git apply ../OEAL-Track-F-Native-1bf3f1e.patch.txt
python -m pip install -e '.[dev]' numpy==2.3.5 scipy==1.17.0 jsonschema==4.26.0 pytest==8.4.2 ruff==0.17.8
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONHASHSEED=0
ruff check .
python -m pytest -q tests experiments/track_f
python -m experiments.track_f.followup.replay ../fresh --require-lean
python -m experiments.track_f.followup.replay ../fresh --verify --require-lean
python -m experiments.track_f.followup.replay ../fresh --reproduce --require-lean
python -m experiments.track_f.wrobel.check_cli ../fresh/baseline
```

实际记录环境为 Linux x86-64、CPython 3.12.14 和
[Lean 4.29.0](https://github.com/leanprover/lean4/releases/tag/v4.29.0)。
Lean 仅依赖 Std。缺少 Lean 时，去掉 `--require-lean` 可生成明确标注 `not_run`
的新记录。已有记录的 `--verify` 可在没有 Lean 可执行文件的情况下核对证明名、日志、源码哈希和公理，
添加 `--require-lean` 会重新执行。第一次运行需要一个不存在的目录。
输出请放在源码目录以外。`--verify` 复核文件清单、代码、原生字段、独立计算、图表和账本。
`--reproduce` 另建临时目录，从头执行并逐字节比对所有输出，依赖数值库、平台和 Lean 版本。
在相同环境中可将 `../fresh` 替换为交付的 `replay`，使用其对应的 1bf3f1e 检出验证。

## 各篇证据边界

| 论文与推导 | 原生输入和时间语义 | 对照、结论及缺口 |
|---|---|---|
| [Wróbel 等](https://www.mdpi.com/1996-1073/18/23/6113) · [推导](wrobel/source.md) | 3 × 2,000 行，500 µs。图 4 理想驱动转矩的像素中点按测试限幅。`joint_rhs` 与 `rk4` 更新柔性轴，三路 OEAL 生成观测器和一路旧指令对照，先记录旧态再更新。 | 11,988 个预测窗口分别检查含与不含终态。重建的旧态轴扭矩越界 0、53、192 拍。图读误差与条件性台架常数使其不能判定原实验越界。未取得显式 MPC 区域、代价矩阵、式 (20) 权重和原指令。 |
| [Yan 等](https://www.mdpi.com/2079-9292/13/4/699) · [推导](yan/source.md) | 静态电流圆与动态仿真分开。18 组原生 `simulate_foc`，每组 200 个 100 µs 周期，另存末行。按目标点冻结局部磁参数，高惯量合成夹具沿用 OEAL 原控制器。 | 文件接口复算 47,034 个原生字段。1 号机 800 rpm 方案 3 的辨识与标称电感工况分别限压 190 和 0 拍。两者各用自己的参考电流。没有磁链雅可比、样机动态标定和实测闭环记录。 |
| [Kirchgässner 等](https://arxiv.org/html/2103.16323v2) · [推导](thermal/source.md) | 原生六节点网络生成 201 个时点。四个受热节点、两个边界，200 个 0.5 s 窗口。`epochs.csv` 保留 801 对原始行号。 | 对齐后的 PyTorch 下一次预更新读出和严格模式更新后读出相等。移位初值和盲启动的最大影响为 7.225 和 64.861 K。它们只是初值敏感性。没有数据集全量采样、训练模型或预测精度结论。 |
| [Sheng 等](https://www.mdpi.com/2673-2688/6/8/173) · [推导](sheng/source.md) | `native_joint_v1` 的 401 行控制流共 400 个 50 µs 区间。`ThermalWindowClock` 将梯形积分损耗送到 `ThermalNetwork`，形成 8 个 2.5 ms 窗口，式 (4) 与 SC-SE 描述量读取前态。 | 6,416 个控制字段复核一致。切断双向结板导热后，结温升高、板温降低。仅验证单向耦合和组件。10 与 13 个输入、112 与 128 的宽度、切分、训练权重和图表指标冲突仍待澄清。 |

### TNN 的四种行号规则

[作者代码 531f2275](https://github.com/wkirgsn/thermal-nn/tree/531f2275adcbb9ad562dd59cb1c8043630ae0e11)
的两个演示按各自时序适配。每个 profile 都从第 1 行重新编号。温度缩放为 200 °C，
演示对非温度分量按全组绝对最大值缩放，再计算归一化后的 dq 范数。
严格模式只在训练 profile 上拟合，并复用到留出组。

| `epochs.csv` 模式 | 初始目标温度 | 第 k 行输入对应的输出 |
|---|---|---|
| 0，PyTorch 演示 | 原始第 1 行 | 先输出第 k 行状态，再更新 |
| 1，MATLAB 演示 | 已移位目标的首项，即原始第 2 行 | 先更新，再与原始第 k+1 行比较 |
| 2，严格测温初始化 | 原始第 1 行 | 更新后与原始第 k+1 行比较 |
| 3，严格盲启动 | 只用环境温度 | 更新后与原始第 k+1 行比较 |

盲启动保留与其他模式相同的两个外部边界。`scalers.csv` 使用原生环境散热功率的两个诊断通道演示切分影响，
全组与训练组最大值比为 6.155 和 3.746。它们没有被当成原论文电流和电压。
原生热实验使用已知常数，不把缩放试验解释为训练收益。论文、作者演示与现有合成基准的模型宽度和归一化应分别核对。
未启动 MATLAB、Simulink、训练或任何外部服务。

## 1bf3f1e 现有基准的独立复算

`existing/reference` 保存未经改写的 `benchmarks/track_f_synthetic.py` 输出。
哈希锁定原基准、测试和说明。`existing/ledger` 单独保存三组原始数值对象。
同一热网络夹具关联两个 DOI，在汇总时只应计算一次。

- `mpc/closed_loop.csv` 的 250 行来自每拍 5 ms 的原有合成闭环，使用该基准的有限指令集和自定代价。
  先用旧权重和旧观测状态决策，对第 1 至 3 步检查预测约束，执行首个指令，在下拍决策前更新融合。
  `mpc/candidates.csv` 保留所有 6,250 对候选的解析预测、余量和选中标志。
  有 6,233 对可行，另一个不可行初态触发拒绝。最小预测和实际到达余量分别为 0.006505 和 0.045726 p.u.。
  当前与迟一拍指令下经典观测器的更新后负载 MAE 分别为 0.024545 和 0.041332 p.u.。
  最后一次实际更新到 1.250 s，最终预测到 1.260 s。与图读输入回放分开解释。
- `magnetic/map.csv` 仅为稳态。对合成磁图进行半角有理区间复核、电压约束和功率平衡检查。
  20 个半径乘三种机械角速度，48 V 母线下 40 点不可行。
- `heat/heat.csv` 保留 300 个 0.5 s 窗口。TNN 归一化基准为 100 °C，OLTEM 用 SI 热量。
  对照独立带符号热流、模态保持解、扰动传播和错误边界。Euler 与原生零阶保持最大相差 1.5134 K。

## 来源、证明和再分发

- `index.json` 按 DOI 给出结果、原生 CSV、页面和账本路径。`existing_synthetic` 中的路径相对
  `existing/`。`manifest.json` 按文件实际字节做 SHA-256。账本对象 ID 使用 OEAL 的规范 JSON，
  因此与含缩进及结尾换行的文件 SHA-256 不同。`source.json` 的锚点指向本地摘录和推导。
  所有源材料的 URL、定位、参数、单位与判定前提在各自 `source.md` 和 `input.json` 中。
- 复用 `oeal.studies.stream`、`record_ledger_object` 和模型视图节点，并从仓库 P6 模板取图表逻辑。
  此扩展使用独立实验 schema。原生流保留全部字段，`native_si` 只投影原生词典支持的信号。
  每篇的 `trace.csv` 是附加实验，原生轨迹以 `native_trace` 字段为准。
- 基础组件有 14 个不同 Lean 命题，扩展按篇另有 6、5、5、3 个。
  Lean 日志记录依赖。图像读数、观测器假定、浮点计算、模型选择和验收均不由这些命题证明。
  `scientific_acceptance = not_evaluated`，`closed_loop_admission = blocked`。
- `python -m experiments.track_f.followup.dataset` 输出数据版本、二手哈希和授权状态。
  可选传入合法持有的本地 `measures_v2.csv`，只读取字节做校验，绝不解析或上传观测值。
  [Git LFS 指针](https://github.com/anqiubc/Electric-Motor-Temperature-Prediction/blob/9851d4b604dad981118b993e45e217c4543665b7/measures_v2.csv)
  与[另一份校验脚本](https://github.com/pavanyadava007/motor-temp-edge/blob/8f57a3197515ece6c2d0ad93d3a6b64efabedf3c/scripts/fetch_data.sh)
  的 CSV 哈希一致。两者都无法单独验证 [DSV 2161054](https://www.kaggle.com/dsv/2161054)
  的原版字节及当时授权。当前保留该版本核验缺口。
  仅使用公开图形的派生坐标、作者公开摘要和可选的本地聚合检查，未捆绑原数据、原图、笔记本或训练权重。
- 遵循[仓库许可](../../../LICENSE)、[作者 MIT 通知](../thermal/AUTHOR-LICENSE.txt)和
  [MATLAB 代码通知](thermal/MATLAB-LICENSE.txt)。各来源的署名与授权条款参见逐篇笔记。
  原作者演示和图形的可选本地复查需要对应来源文件，图像复查另用 Pillow 13.0.0。
