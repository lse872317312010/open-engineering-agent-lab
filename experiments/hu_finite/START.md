# 电流恢复实验复算包

从解压根目录进入实验。Python 3.12。首次安装依赖需要网络或预先准备好的 wheel。程序只做离线仿真，运行时无需密钥、联网或硬件。

```bash
sha256sum -c SHA256SUMS
cd experiments/hu_finite
python -m pip install -r requirements.txt
python -m unittest discover -v
python simulate.py --output repeat
python audit.py repeat --save
python compare.py repeat
```

包内包含固定输入和结果索引。以上命令重建全部 222 条原始轨迹（约 36 MiB），保留 160 条未通过联合标准的短记录。可把新目录中的 NPZ 拖到工作台对应记录处核对 SHA-256。若压缩库或平台导致字节不同，请在 Python 按物理残差、结论和复算报告核验。原始版本直接见 [登记证据](https://github.com/lse872317312010/open-engineering-agent-lab/tree/ad78c0f5e4f0f2ccc296ef7bfa55f5f8eb6db6b0/experiments/hu_finite/evidence)。

用自选工况看当拍、旧样本与标称预测。保留两个新输出名称 `my-run` 和 `my-run.json`，将 JSON 放入工作台「自选实验」即可逐拍对照。

```bash
python local.py run --hz -710 --scale 0.52 --target-a -0.7 --age-ns 16555 --pulse-ticks 42 --output my-run
python local.py check my-run
```

若系统没有 `sha256sum`，可使用支持 SHA-256 的文件校验工具。命令读取解压目录内的数据。输入输出、单位、证据等级和判据见 `experiments/hu_finite/README.md`。
