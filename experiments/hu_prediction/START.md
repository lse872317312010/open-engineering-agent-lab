# 旧样本与回算交叉实验

保留解压后的目录。Python 3.12 首次安装依赖需要网络或已有安装包。设置单线程 BLAS 便于复核。每次输出使用新目录。

```sh
sha256sum -c SHA256SUMS
cd experiments/hu_prediction
python -m pip install -r requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest discover -v
python spectral.py
python run_factorial.py --output repeat
python review_factorial.py repeat --save
python compare_prediction.py repeat
```

重建约 47 MiB 原始数据及报告。审查时自动从冻结代码重算上一轮 268 条记录的三种策略，检查原摘要后再合并为 160 个物理工况。运行成功表示复现了每项收益与失败。原始[新数据](https://github.com/lse872317312010/open-engineering-agent-lab/tree/6db32d4bddb07415b5ae6082bab263250c7b5748/experiments/hu_prediction/evidence)、[#140](https://github.com/lse872317312010/open-engineering-agent-lab/tree/185b7e5be5ba8ae0c5fc82d0f1600827f77c8f95/experiments/hu_memory/evidence) 和 [#139](https://github.com/lse872317312010/open-engineering-agent-lab/tree/7bf31cb568fb6d1b256c50331cd8820e0b30263c/experiments/hu_release/evidence) 按散列绑定。

## 自选实验

```sh
python experiment.py run --hz -1030 --scale 0.55 --target-a -4.25 --pulse-ticks 67 --age-ns 21750 --output case
python experiment.py check case
```

生成目录 `case` 和 `case.json`。后者可在网页本地导入。要沿用上轮选择，保存上次的目录和同名 JSON，再执行 `python experiment.py from-memory ../hu_memory/case --output transferred`。脚本先核查上一轮，沿用同一物理输入并比较四个配置。年龄为零时每种增益只保留一个波形。自选数据不并入冻结记录。

`spectral.py` 默认复核公理记录和 192 位区间，再计算各局部模型。若要重新运行 Lean 内核，先安装 elan 和固定工具链，在 `formal/hu-fscd` 下运行 `lake build HuFSCD.Schur`，回到实验目录执行 `python spectral.py --fresh`。首次安装需要联网。详见 [工程说明](experiments/hu_prediction/README.md)。
