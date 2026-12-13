# 复算带载轴功和采样干预

解压 hu-wrap-work.zip，在 SHA256SUMS 所在目录开始。使用 Python 3.12，建议 Linux 或 WSL2。依赖可在联网时安装或使用本地 wheel 仓库。常规运行只读本机文件，无需板卡、在线模型或原生有限元程序。

```bash
sha256sum -c SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r benchmarks/hu_recovery/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export PYTHONPATH="$PWD/src"
cd experiments/hu_wrap_work
cp ../hu_load_prediction/request.json request.json
python generate_shaft.py trial --jobs 4 --input request.json
python work_study.py trial --jobs 4 --input request.json
python export_shaft.py trial view.json --jobs 4 --input request.json
```

[自定义输入页](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-shaft-work#local)可以替换 request.json。若已有请求文件，跳过复制命令。页面导入 view.json 后可对照两种配置、4/8/16/32 次积分、六组双序干预和四个轴功时段。单次干预仅用于有指定分叉时刻的登记例外。浏览器只在本地读文件，摘要用于检错，不能证明来源。每次选择新的输出目录与导出文件名。首次核验写 trial/report.json，重复检查在 work_study.py 命令后加 `--check`。

| 键 | 单位与范围 | 进入的模块 |
|---|---|---|
| angle_deg | 0 ≤ θ < 360° 机械角 | 初始磁链、转矩和编码器 |
| initial_rad_s | −15 至 15 rad/s | 运动初值、估速窗口与电流环工作点 |
| load_nm | −0.05 至 0.05 N·m | 减去的常值负载转矩 |
| winding_c | 25 至 80 °C | 绕组温度与电阻 |
| deadtime_ns | 500 至 750 整数 ns | 半拍内的桥臂消隐时间 |
| target_a | 绝对值 0.1 至 0.88 A | 有符号 q 轴电流脉冲 |

保留 schema 值 oeal.hu.loaded-input.v1。超出场表的 d ±0.6 A 或 q ±1.5 A 时，按求解器停机记录处理。输入范围不代表额定值。计算文件包含 285 拍的控制列、570 半拍的锁存与实际电压，以及按真实积分端点展开的电磁、机械、直流和热量。时间单位为 s。所有列的键、类型与检查入口见 read_shaft.py、hu_loaded_steps/independent.py 和上层 hu_load_prediction/review.py。

## 从头再现登记样本

```bash
python -m unittest discover -v
python generate_shaft.py all-cold --jobs 4
python verify_shaft.py --replay all-cold --jobs 4
```

预留约 0.8 GB 临时空间。包内提供登记表、历史依赖、程序与两份基准索引，运行时重建 144 条轨迹。原始文件的变异测试需完整项目工作树，在精简包内会跳过。数值复核要求全部判定、轨迹身份、停机情况与登记结果一致。压缩字节的差异另行计数。仓库端直接执行 `python verify_shaft.py --jobs 4` 即可复核已归档记录。
