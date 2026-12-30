# 第三轮前沿来源：实验台、整机测量数据与辨识日志

三个来源的书目信息和官方入口记录于
[`research/paper-intake/frontier-dec30-wave3-discovery.json`](../research/paper-intake/frontier-dec30-wave3-discovery.json)。
在 6fa721e0b65d97e465d37c390f553f6ec1617ab6 及追加的纯元数据记录上，现有 `paper-discover --offline` 实际输出 67 条去重候选（此前64+3），零拒绝/失败/跳过；重复运行字节一致。
这些是来源登记，不是完整论文、商业数据许可、控制器准入或硬件验收。

- HardwareX，[10.1016/j.ohx.2026.e00799](https://doi.org/10.1016/j.ohx.2026.e00799)：公开BLDC ESC实验台，论文与硬件许可不可推定为独立实验数据的许可。作者档案/提交已核，实际表格在有权限的研究环境中作独立算术和条件性轴侧映射诊断；动态模型未达到作者实验，本项目不复制、分发其原始数据。
- COMPEL CREATOR，[10.1108/COMPEL-11-2024-0462](https://doi.org/10.1108/COMPEL-11-2024-0462)：作者原始 PMSM 文件及2024-11-04作者稿可从 [TU Graz DOI 10.3217/sns1d-77m43](https://doi.org/10.3217/sns1d-77m43) 获取。明确 CC BY-NC 4.0，非商业研究用途。仅做私有、来源限定的空载测量及原生坐标变换核验；发布的来源登记不包含原始材料或拟合参数，不授予商业使用权；FEA 电感不冒充测量磁链图。
- Data in Brief OpenMCT，[10.1016/j.dib.2026.113274](https://doi.org/10.1016/j.dib.2026.113274)：[Mendeley V2](https://doi.org/10.17632/5xvg43r9r8.2) CC BY4.0 文件列表、记录口和参数定义已定位。实际下载仍受阻，尚未获得可核验训练/留出源字节；不替换为合成日志。直流电机与PMSM分开建模。

Li LC-filter SPMSM 的新模型组件/原生时序实验见 [paper-li-lc](paper-li-lc.md)。附加旋转坐标独立矩阵检验覆盖正/负转速、45个非零角度和负载电流工况，明确区分 inverter current 与 motor/filter-output current，保持电压的坐标系及功率守恒。该模型是平均电压下、外部指定速度的限定原生植物，非完整实际逆变器/速度环/原作者硬件复现。

[CREATOR private research benchmark](../benchmarks/creator_pmsm_private.md) is an operator-local, explicitly noncommercial research-only aggregate diagnostic. It checks authoritative source file identity and rights metadata before parsing, never downloads or redistributes data, retains independent phase-order/holdout error and source provenance without exporting raw measurements or fitted tables. A successful run never grants commercial-use or full scientific/hardware acceptance.
