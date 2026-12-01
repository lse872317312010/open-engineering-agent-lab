# Fig. 13 参考曲线的读取与精度

Tiitinen 等人的 IEMDC 2023 论文 Fig. 13 给出 2.2 kW 感应电机无速度传感器矢量控制的仿真曲线。参考输入为 Aalto 公开版本 PDF 第 8 页左栏，核验器先校验该版源文件的 SHA-256，再读取图中的矢量线。图中没有台架传感器的原始采样值或测量不确定度。[作者公开全文](https://research.aalto.fi/files/120767052/IEMDC_motulator_fullpaper_final.pdf) · [DOI](https://doi.org/10.1109/IEMDC55163.2023.10238938)

时间标定使用横轴 0 和 1.4 s 两条带刻度网格线，另验 0.2 s 间隔的八条竖线。各面板分别标定纵轴并复核中间刻度。坐标保留至绘图框边缘 1.499750 s，竖直跃变保留同一时间的两个纵坐标。所有通道均为标幺值。

| 通道 | 图例线 | 读取量 | 可见顶点数 | 纵向半线宽 / pu |
|---|---|---|---:|---:|
| 速度 | 红色实线 | 电机模型的实际转速 | 57 | 0.002689 |
| 转矩 | 红色实线 | 电磁转矩 | 85 | 0.004732 |
| d 轴电流 | 蓝色实线 | 控制器坐标系电流实部 | 68 | 0.006413 |
| q 轴电流 | 红色实线 | 控制器坐标系电流虚部 | 817 | 0.006413 |
| 电压 | 蓝色实线 | 控制器记录的已实现定子电压幅值 | 564 | 0.004443 |
| 磁链 | 蓝色实线 | 电机模型定子磁链幅值 | 59 | 0.004440 |

在各纵轴上把原图笔画宽度的一半换算为上表标幺值，横轴上对应约 1.45 ms。这些量刻画公开图的显示尺度。论文绘图过程简化了折线，快速跳变旁的点值误差还取决于时间位置。比较短于该横向尺度的事件时，应查看原始求解采样。

使用 Python 与 PyMuPDF 1.26.6 可从固定源文件重新提取数据。

```bash
python benchmarks/p9_figure13_reference.py paper.pdf --output reference.json
```

## 独立复核原始绘图函数

使用复算包的 motulator v0.1.4 源码目录和已生成的结果目录。验证器检查源码与参考曲线的哈希，执行作者的示例及绘图函数，将样例的电机实例改为论文算法 3 的 Γ 模型，保持作者示例的其他设置。它独立读取六条 Matplotlib 曲线在 0 至 1.499 s、1 ms 网格上的值，逐点核对结果文件中的仿真值、文献值、RMSE 和最大绝对误差。电流与电压在控制器采样时刻读取更新后的值，再保持至下一采样时刻。

```bash
python benchmarks/p9_verify_figure13.py --upstream PATH_TO_MOTULATOR --results PATH_TO_PILOT_JSON --output independent-check.json
```

默认参考位于 `benchmarks/assets/p9-fig13-reference.json`。指定 `--reference PATH_TO_REFERENCE_JSON` 可改用其副本；指定 `--paper paper.pdf` 则当场从固定版本全文重提曲线。
