# P8 Baldor 厂家计算工况与磁图包络

ABB Baldor 性能表 36WGA0021-B001 第 1 页给出同型号 ECS101M0H7EF4 的三个额定负载工况，并标明数据为厂家计算值。协议固定原 PDF 的 SHA-256、页码、原始单位及三个转速与转矩值。该对照保留厂家计算参考和拟合磁图样本各自的证据来源。独立实测转矩验收待取得匹配的试验记录。[厂家性能表](https://www.baldor.com/~/media/files/ec%20titanium%20performance%20data/ecs101m0h7ef4.ashx) · [复跑协议](../benchmarks/p8-baldor-vendor-envelope.json)

载入通过[实测留出](p8-baldor-measured-holdout.md)的磁图。搜索限于正向训练凸包、声明的电流范围和 12.4451 A 峰值额定圆，预测磁链也须落入逆图覆盖域。先用 0.5、0.25、0.125 A 网格采样，再加密至 0.0625、0.03125 A。厂家 460 V 线间 RMS 对应 375.59 V 相电压峰值。在本模型的理想线性调制下，对应 650.54 V 直流母线。另复用原驱动实验的 540 V 直流母线，明确给出两种供电约束。

| 转速（rpm） | 厂家参考（Nm） | 等效 650.54 V 母线最大样本（Nm） | 540 V 母线最大样本（Nm） |
| ---: | ---: | ---: | ---: |
| 180 | 29.69 | 32.03 | 32.03 |
| 1,800 | 29.69 | 32.03 | 29.29 |
| 4,000 | 13.29 | 15.65 | 12.31 |

最细网格的 498,261 个电流点均有逆图磁链覆盖。厂家电压约束下，三个工况都采到了达到参考转矩的点。540 V 下后两个工况的采样最大值低于参考。4,000 rpm、540 V 的最大样本随网格加密由 9.95 Nm 升至 11.24、11.95、12.31 Nm，最细两档采到了同一个最大值。表格记录离散样本和稳态电压模型的结果。

## 独立参考的已知范围

- Baldor 定速试验说明及 motulator 的 `baldor_400rpm_map.npz` 提供试验方法和转速线索。该文件 SHA-256 与 GradNet 的 `baldor_meas.npz` 相同，仅含电流和磁链数组。公开文件缺少逐点端电压、绕组温度和转矩采集记录。[上游定速磁图示例](https://aalto-electric-drives.github.io/motulator/drive_examples/flux_vector/plot_6kw_pmsyrm_sat_fvc.html) · [论文试验说明](https://arxiv.org/html/2602.14947v4#S4.SS1)
- Brusa 公共磁图附有 `tau` 数组。上游公开说明确认磁链来自实测，转矩列的定义、单位和采集链尚待确认，独立转矩验收继续待定。[上游数据说明](https://aalto-electric-drives.github.io/motulator-gradnet/examples/index.html) · [论文机型说明](https://arxiv.org/html/2602.14947v4#S4)

## 复现

下载上面链接的 PDF，在仓库根目录运行。JSON 保留两种电压条件、各格点的样本计数和最大值位置，NPZ 保留可独立复核的逐点数据。

五档网格复跑的 JSON 与 NPZ 均逐字节一致。使用保存的逐点数据独立复核了训练凸包、额定电流半径、转矩公式及两种电压约束下的全部采样最大值。

```sh
python benchmarks/p8_baldor_vendor_envelope.py \
  --measured-run outputs/p8-baldor-measured-holdout \
  --guarded-protocol benchmarks/p8-baldor-guarded-study.json \
  --protocol benchmarks/p8-baldor-vendor-envelope.json \
  --reference-pdf /path/to/ecs101m0h7ef4.pdf \
  --output outputs/p8-baldor-vendor-envelope
```
