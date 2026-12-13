# 电流环与采样年龄复算包

解压后保留原目录结构。若随包带有 `index.html`，可用近期版本的 Chrome、Firefox 或 Safari 离线打开。项目入口在 `experiments/hu_poles`，每条命令均在该目录执行。Python 采用 3.12，首次安装依赖需要网络或已准备好的 wheel 文件。仿真期间不下载模型，不需要大模型密钥。数字样本源自 48 V 合成 SPMSM。

```bash
cd experiments/hu_poles
python -m pip install -r requirements.txt
python -m unittest discover -v
python proof.py
python audit.py evidence --members members
python audit_aperture.py evidence/aperture
```

用自己的采样时刻运行，结果 JSON 可拖入工作台的「本地复算」。输出路径必须是新文件。

```bash
python query.py --hz -710 --scale 0.52 --gain 0.53 --age-ns 16555 --output my-case.json
python query.py --check my-case.json
```

每个新文件都带 SHA-256 摘要，用于检查意外改动，不认证来源。旧版文件可用 `python query.py --check old.json --output checked.json` 完整复算后重新导出。Python 会对照新计算的区间逐项比对，即使改动者自行更新了摘要也会检查。

全量重跑并比较原始矩阵、时序、根区间与判定。两个输出目录必须是新目录。

```bash
python study.py --members members --output repeat
python audit.py repeat --members members
python aperture.py --members members --output repeat-age
python audit_aperture.py repeat-age
python compare.py repeat repeat-age
```

`python proof.py` 只检查已保存的证明和公理报告。已安装 elan 的环境另执行 `python proof.py --fresh` 验证 Lean 4.29.0。首次构建还需获取已锁定的 Mathlib 及其依赖，详见实验 README。

源码仓库提供原版归档。此包只提供 SHA-256 绑定的 11 个必需成员，包含上游 Hu 源码、原矩阵、7 份 OEAL 代码及两条时钟记录。包内的 `SHA256SUMS` 供解压后一致性检查使用。全部输入范围、假设、失败与复现命令见 `experiments/hu_poles/README.md`。
