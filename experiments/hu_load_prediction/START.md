# 从电流脉冲到指定时刻的磁场

使用 Linux 或 WSL2、Python 3.12。下载并解压 hu-load-prediction.zip，在含 SHA256SUMS 的根目录启动。可用现有环境，依赖是 NumPy 2.2.6、SciPy 1.15.3 和 jsonschema 4.26.0。初次安装依赖需要联网或本地 wheel 缓存。常规闭环与复核离线执行，无需模型服务、板卡或原生场求解器。

```bash
sha256sum -c SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r benchmarks/hu_recovery/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
cd experiments/hu_load_prediction
python generate.py trial --input request.json --jobs 4
python review.py trial --input request.json --jobs 4
python review.py trial --input request.json --check
```

替换 request.json 即可改变输入。生成器只在新目录输出，复核命令要求使用同一个输入。首次复核写入 trial/report.json，此后用 --check 重算。在[工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-loaded-prediction#local)可填写参数、下载请求、导入本地报告与对应 NPZ。文件只在浏览器内解析。手工编写时保持下表所列字段与 schema 值 oeal.hu.loaded-input.v1，禁止附加键。

| 输入 | 单位与本地实验窗口 | 进入的模块 |
|---|---|---|
| angle_deg | 机械角 0 ≤ θ < 360° | 运动场表与编码器 |
| initial_rad_s | −15 至 15 rad/s | 初速、初始估速、双字设计频率 |
| load_nm | −0.05 至 0.05 N·m | 常值轴负载，正值从电磁转矩中扣除 |
| winding_c | 25 至 80 °C | 两节点热模型初始绕组温度 |
| deadtime_ns | 500 至 750 整数 ns | 原 motulator 载波消隐 |
| target_a | 绝对值 0.1 至 0.88 A，有符号 | 电流脉冲，不走速度 PI |

这些是工具输入边界。场表仅覆盖 d 轴 ±0.6 A、q 轴 ±1.5 A，越域按停机处理。每组配置分别保留 n1、n2。两个数指每个开关驻留段内的积分次数。命令行输出的通过数按物理输入计。四个配置全跑，默认控制器不变。运行目录包含带散列的 manifest.json、逐条 NPZ 或域停机 JSON，以及复核生成的 report.json。

## 从任一集成端点生成磁场任务

以下操作假设上述示例已完成且在 experiments/hu_load_prediction 中。430 为从零开始的行号，不能当作整拍号。若所选配置停机，请查看停机详情。已有原生 femmcli 时，将命令中的绝对路径换成本机编译版本。也可用网页导出的同形 point.json。项目规定的参考版本见 research/reviews/hu-load-prediction.md。

```bash
python export_point.py trial local 430 point.json --arm pred_off --n 2 --input request.json
python generate.py field-kit --extract
python ../../benchmarks/hu_field/point.py point.json --kit field-kit --solver /absolute/path/to/femmcli --output field
python ../../benchmarks/hu_field/point.py point.json --kit field-kit --check --output field
```

field/ 下的 motor.fem 是模板，query.lua 是求解指令，trial.fem 和 trial.ans 为当前模型及解。field-point.json 对照场表与原生结果。求解使用静磁、二维平面和 50 mm 叠长。单点只用于局部检查，计算过程中每段电流都反馈到原有场表。修改几何或材料后应生成全新的场表和依据，旧表与基准不适用。

## 重放全部预先登记输入

```bash
python generate.py replay --jobs 4
python verify_loaded.py --replay replay --jobs 4
python review.py replay --jobs 4
python -m unittest discover -v
```

原始 120 条波形和 6 个原生解单列在源码仓库的 evidence。精简包只含冻结索引、完整指标与复算所需输入，省去原始波形和原生可执行文件。精简包跳过两个依赖历史 ANS 文件的测试。仓库还可执行以下命令。

```bash
python verify_loaded.py --jobs 4
python load_witness.py evidence/raw evidence/native --check --jobs 3
python load_witness.py evidence/raw regenerated --solver /absolute/path/to/frozen/femmcli --jobs 3
python kit_loaded.py packed.zip
```

独立审计拒绝时间倒流、替换输入、错误锁存或伪造停机。原始记录由散列绑定。重跑按既有数值容差和所有判定逐项比较，同时单列字节相同数。若复算失败，保留目录并核对版本、依赖、输入与首次报错字段。修复后在新目录中重试。不要覆盖原有记录或调宽门槛。
