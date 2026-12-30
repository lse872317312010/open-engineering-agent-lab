# 2026-12-30 前沿论文输入与限定验证

本批来源条目见 `examples/paper/frontier-dec30-discovery.json`：9 个新发现、
3 个先前候选，合计 12 个 DOI。与此前固定 24 篇和 36 篇经典论文工作台独立统计，
不把发现数当作完成复现数。使用现有发现入口，不新增抓取器或仿真器：

```sh
PYTHONPATH=src:. python -m oeal paper-discover --offline \
  examples/paper/hu-discovery.json examples/paper/motor-control-discovery.json \
  examples/paper/drive-control-discovery.json examples/paper/drive-observers-discovery.json \
  examples/paper/frontier-dec30-discovery.json --output /existing/parent/frontier-queue.json
```

在 0d39f657a69a3bf1e8d756443e76484cdebed855 的发现入口实测得到 55 个
去重后的元数据候选、0 个拒绝、失败和跳过；再次运行逐字节一致。
这不提升来源或科学验收等级。

## 来源与证据边界

| DOI | 来源状态 | 限定验证与未决项 |
| --- | --- | --- |
| 10.3390/en19235925 | 官方全文在线 | Zhu 的六次谐波补偿：15 组固定速条件，9 完成/6 保护停止；低速对照出现变差。原作者实际 VSI、时序与波形待确认。 |
| 10.3390/electronics15245954 | 官方 PDF 在线，未取文件字节 | Wan 的过调制：480 对电压保持条件；极对数缺失、Eq18/20 记号条件待确认，拟合域外负占空比反例保留。 |
| 10.3390/en19235672 | 官方全文在线 | Li 的 FCS-MPCC：36 组短时固定速条件，8 个失配中 6 个相对基线变差；局部收缩证书成立不意味着跨切换的充分条件成立。原稿 1.2s 速度 PI 与负载试验未复现。 |
| 10.3390/en19215286 | 官方全文在线 | Frikha 的六相 dq 磁链表：保留字面舍入与独立互易投影的两个模型；坐标归一化和 xy 旋转符号待确认。无六相闭环或原作者实测轨迹验收。 |
| 10.3390/machines14091041 | 官方 PDF 在线，未取文件字节 | Zhao 的观测器侧电压补偿：平滑对照与理想不连续扰动具有不同结果。慢支路的点采样在特定转速/初始相位失去激励。无实际 ASMO/PLL、作者波形验收。 |
| 10.3390/en19163745 | 官方全文在线 | Wen 的 RLS：6 条固定速轨迹、54 个离线情形；零 d 轴秩亏，时序和电阻/磁链偏差限制辨识；R、母线及作者数据缺失。 |
| 10.1109/TIE.2026.3741226 | 正式摘要 | Wang：精确全文待获取，不用摘要替代公式。 |
| 10.1109/TTE.2026.3722504 | 正式元数据、作者接受稿入口 | Sun：机构稿本次未获得实际可验证字节，模型未确认。 |
| 10.5281/zenodo.22767461 | 预印本元数据、作者 v2.0 代码和处理后数据字节已核 | Tulupov：静态轴转矩模型，372 校准、425 留出。775 域内编译计算吻合，22 域外拒绝；没有反向 q 轴、连续速度/温度包络或独立硬件验收。 |
| 10.3390/en19245979 | 官方 PDF 在线，未取文件字节 | Sarigiannidis：72 个条件弱磁对照，电阻单位假设和电压不可行反例保留；非完整作者反馈控制。 |
| 10.1002/tee.70480 | 正式摘要 | Zhou：精确全文待获取。 |
| 10.1109/TTE.2026.3697259 | 机构记录和摘要 | Lyu：原文、RBF 和训练数据未获取。 |

表中各项原生条件实验、模型算术及独立参考已在基准 OEAL 源上执行；
对应实测条件不同于论文的完整实验时，不声明整篇复现或作者算法错误。本文不附
用户私人实验包、受限作者代码或论文 PDF。所有科学验收和独立硬件门槛仍未通过。

## 可复用数据模型

[Tulupov author-data benchmark](../benchmarks/tulupov_author_data.md)
使用操作者自行提供的确切 v2.0.0 本地文件，仅作源代码转录、独立拟合和静态编译，
不执行作者代码。静态模型不自动注册为闭环 PMSM。源文件身份及复现参数由 CLI
核对，输出由操作者保存。现有发现测试与可选确切数据测试使用同一 OEAL 源与
现有 NumPy 依赖。

[Frikha Table 10 静态 benchmark](../benchmarks/frontier_frikha_table10.py)
通过已有模型编译器生成字面舍入模型与单独命名的互易性系数投影候选。第二者不是
使用原始数据重新拟合。公开适配器仅允许 `id<=0`、`iq>=0`、电流模不超过
100 A、500 rpm、32.3 °C 参考电阻温度以及零电流导数；不连接三相或完整六相植物。
转矩只在与文献 Eq9 一致的坐标归一化假设下有意义，输出标记为条件转矩。

```sh
PYTHONPATH=src:. python -m benchmarks.frontier_frikha_table10 \
  --id-a=-60 --iq-a=80 --speed-rpm=500 --reference-temp-c=32.3 \
  --variant=reciprocal_candidate
PYTHONPATH=src:. python -m unittest discover -s tests -p test_frontier_frikha_table10.py -v
```

单点入口不执行完整网格。局部回归核对来源摘要、两个不同规格摘要、独立磁链/
雅可比/电压/转矩算术及显式越界拒绝；整网格结果已经在基准上独立复验，
但科学/整篇论文/硬件状态保持未验收。
