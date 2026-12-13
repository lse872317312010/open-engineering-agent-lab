# 复算说明

解压后保留目录层级。使用 Python 3.12。首次安装需要网络或已有的安装包。仿真和审查均可离线运行。输出目录必须是新路径。

```sh
sha256sum -c SHA256SUMS
cd experiments/hu_memory
python -m pip install -r requirements.txt
python -m unittest discover -v
python run_memory.py --output repeat
python review_memory.py repeat --save
python compare_memory.py repeat
```

重建约 23 MiB 的增量证据。前 244 项的基准轨迹在审查时用父调度器重建。核验成功表示重现了冻结的通过与失败，完整修复仍判失败。原始 [新增文件](https://github.com/lse872317312010/open-engineering-agent-lab/tree/5320ee86cca7b97b68f1f5059d2433610ee91f69/experiments/hu_memory/evidence) 和 [原有配对](https://github.com/lse872317312010/open-engineering-agent-lab/tree/7bf31cb568fb6d1b256c50331cd8820e0b30263c/experiments/hu_release/evidence) 均按提交和散列固定。

自选运行会生成 `case` 和 `case.json`，把 JSON 放入工作台的「自选实验」。

```sh
python question.py run --hz -640 --scale 1.15 --target-a -4.8 --pulse-ticks 51 --age-ns 14400 --profile raw --output case
python question.py check case
```

若已保存上轮自选实验的目录与同名 JSON，可执行 `python question.py from-release ../hu_release/my-run --output transferred`，或对更早的三反馈实验执行 `python question.py from-finite ../hu_finite/my-run --profile predicted --output reused`。脚本先复核旧文件再运行新实验。

详见 [实验记录](experiments/hu_memory/README.md)。
