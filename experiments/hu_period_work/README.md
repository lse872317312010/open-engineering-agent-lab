# SPMSM_001 的 90° 机械周期功核对

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-period-work#model) · [上手与本地复算](START.md) · [登记方案](PROTOCOL.md) · [固定输入和判据](contract.json) · [材料覆盖](MATERIAL.md) · [来源和许可](../../research/reviews/hu-period-work.md)

目标是追查 [#144](https://github.com/lse872317312010/open-engineering-agent-lab/pull/144) 中沿正机械角积分得到的 −3.136069 mJ 零电流功。控制器施加电流时，端口可以向轴提供能量。先保留永磁体并令三相电流均为零，才能用磁能变化直接核对机械功。这个试验只隔离静磁场通道，不更新带载驱动的默认表或通过线。

## 从模型到报告

```text
models.zip → inventory_model → FEM、材料、绕组、网格与命名电路
        ↘ period_scope → P7 查询 + P9 SlottedXFEMM → 原生 xFEMM
request.json → scan_period → 每角 FEM、Lua、日志、ANS 摘要与留存解
                         ↘ period_records → period_math → review_period → CSV、JSON
                                         ↘ material_coverage → 按区域统计场强与面积
                 run_case → export_period → 离线 report.html、period-view.json
```

* 设计为 3 档网格 × 361 个独立角点，共 1,083 次非线性静磁求解。每档从 0° 到 90°，包含两端。每 15° 一个齿槽周期。0.5° 和 1° 曲线只取同一批实算数据的子集。9 组曲线各自同时计算应力和气隙两种转矩，不能将这 18 个判定当作独立重复试验。
* 位置为相对机械角，滑带绝对角是 22.5° + θ。Pyleecan SPMSM_001 采用 12 槽 8 极、1 mm 机械气隙、50 mm 叠长以及永磁体原始磁化方向。三相电路在 FEM 中各自串联，电流设为 0 A。G0、G1、G2 分别是 19,715、42,371、74,093 节点。材料、几何和激励经模板逐项核对，三份未经修改的 FEM 可从工作台或本地导出。
* 转矩 Tₛ 来自转子组加权应力积分，Tɢ 来自滑带积分。U 为域能与滑带能之和。原生输出乘 0.05 m / 1 m 一次。用实际机械弧度做有符号梯形积分，W(θ) 从零开始，逐前缀核查 W(θ) + U(θ) − U(0)。以五点中心差分求 −dU/dθ，距离端点不足两步的地方无此读数。网页中的「最大偏差」可定位到原始角点。
* 仅完整 0° 到 90° 曲线验收闭合。|W|、|ΔU|、max |W+ΔU| 各不超过 0.7225 mJ，且相对能量导数的转矩均方根差不超过 0.05 N·m。前者来自指明的跨零工况初始动能的 1%。相邻网格及步长变化另列。部分区间的通过状态为 null。见 [登记提交 5c63a56](https://github.com/lse872317312010/open-engineering-agent-lab/commit/5c63a56a53a9a08fc6ff8d26a31acef1d94eb672)。
* 磁场来自保存的三角形节点矢势，每个单元内取 B = (∂Aᶻ/∂y, −∂Aᶻ/∂x)。浏览器与 Python 分开实现，交点落在两单元公共边时，浏览器取后一个单元。图像按像素中心采样，材料峰值与分位则读取所有归属该材料的原生单元。最大值受网格影响，外推区占比不能换算为转矩误差。该补充是在看到局部峰值后 [另行登记](https://github.com/lse872317312010/open-engineering-agent-lab/commit/0173060a48b526596a3307837a6e53489da00ef0) 的。

## 验证与重跑

工作目录为 experiments/hu_period_work。依赖与编译步骤见 [START](START.md)。工程仓库中可直接运行以下前三条命令。轻量包省去大体积的原生压缩文件，在完整验收前先显式运行 `python restore_evidence.py --download`，或指定本地 `--source`。

```sh
python -m unittest discover -v
python verify_period.py
python kit_period.py rebuilt.zip
python verify_period.py --solver "$exe"
```

verify_period 核对 [文件散列](fingerprints.json)、[逐角清单](evidence/manifest.json)、原生记录、9 份完整解、复读日志、[报告](evidence/report.json)、[曲线](evidence/curves.csv) 和 [材料面积](evidence/coverage.json)。指定登记版 exe 会调用 xFEMM 再次打开全部留存场解。技术核验成功只表示对应的数值和判定可复算。每组工程判定见 results.scans[].channels 中各自的 screen。

要从头求解整批，登记环境使用 Python 3.12 和 [生产脚本 b241d48](https://github.com/lse872317312010/open-engineering-agent-lab/commit/b241d485788c4b96a91214ce006bb29aa371e4ee)。本项目用 4 个并发进程，命令中的 exe 指向登记版 femmcli。

```sh
python scan_period.py fresh --solver "$exe" --jobs 4
python review_period.py fresh --solver "$exe" --save-post
python material_coverage.py fresh --solver "$exe"
python verify_period.py --replay fresh --solver "$exe"
```

完整冷跑比较逐点未压缩的输入、日志与解散列，压缩格式可不同。中断的求解阶段可给第一条命令加 `--resume`。已完成求解后用 `python review_period.py fresh --check` 或 `python material_coverage.py fresh --check` 只读复核。另一构建的局部试算需保留身份，使用 [独立构建检查](compare_backend.py)，比较转矩绝对差上限 2×10⁻⁹ N·m 和总场能差上限 10⁻⁹ J。它同时报告解文件是否逐字节相同。

## 证据边界

这组静磁场解共享几何与后端。满足周期功要求仍不能推出对样机的绝对误差，也不能把开路下的方法排序直接用于带载。研究未引入瞬态涡流、轴向漏磁、三维端部、逆变器非线性或硬件测试。带载模型与反馈路径见 [跨零轴功实验](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-shaft-work#model)。
