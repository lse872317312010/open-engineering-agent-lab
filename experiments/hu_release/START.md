# 解压后运行

需要 Python 3.12。首装依赖需要网络或本地 wheel。保留目录结构，使用尚不存在的输出目录。控制器和仿真无需联网或 LLM 密钥。

```sh
sha256sum -c SHA256SUMS
cd experiments/hu_release
python -m pip install -r requirements.txt
python -m unittest discover -v
python certify.py
python run_release.py --output repeat
python evidence.py repeat --save
python compare_release.py repeat
```

复算生成约 69 MiB 的 244 份 NPZ，以及索引与核查报告。每个 NPZ 都含同条件下四份完整的 41 列波形。压缩库差异可能影响字节散列。核验以独立残差、固定指标与对照结果为准。原始文件见 [登记证据](https://github.com/lse872317312010/open-engineering-agent-lab/tree/a6a4677e7e0c6a4d4fa0f50808c2744462066d38/experiments/hu_release/evidence)。包内有登记索引与全部审查结果，波形通过上方命令重建。

本地单点比较。生成 `case` 目录及 `case.json`，把 JSON 放入网页的「自选实验」。

```sh
python trial.py run --hz -710 --scale 0.72 --target-a 5 --age-ns 16555 --pulse-ticks 42 --profile predicted --output case
python trial.py check case
```

已有 #138 三轨迹实验目录和同名 JSON 时，可用 `python trial.py from-finite ../hu_finite/my-run --profile predicted --output transferred`。脚本首先核对上一次原始记录和摘要。可选 `now`（当拍）、`raw`（旧样本）或 `predicted`（标称预测）。

`certify.py` 检查留存的 Lean 公理记录并用 192 位 Arb 重算系数。要重新编译定理，安装 elan，准备固定的 Lean 与 Mathlib 后运行 `python certify.py --fresh`。首次获取依赖需要网络。详见 [README](experiments/hu_release/README.md)。
