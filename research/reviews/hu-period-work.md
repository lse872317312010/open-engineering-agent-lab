# 开路周期功、气隙转矩与磁场读取的复用记录

[问题与登记方案](../../experiments/hu_period_work/PROTOCOL.md) · [材料覆盖的追加核查](../../experiments/hu_period_work/MATERIAL.md) · [上一轮带载检查](hu-wrap-work.md)

目标是判断零电流时的净轴功在哪个接口已经出现。保留原来的驱动模型、提取方法、正负号和全部误差。工具链中已有 P7 开路查询、P9 运动电机和同一原生求解器，足以直接对照。只加输入选择、可中断扫描、数据读取、积分复核和浏览器可视化。

| 来源、版本与许可 | 调用方式 | 证据或局限 |
|---|---|---|
| [Pyleecan 8654bd4](https://github.com/Eomys/pyleecan/tree/8654bd49fc005fdb19a38b1e39cd5d06198cdac1) 的 SPMSM_001，[Apache-2.0](../../benchmarks/hu_field/PYLEECAN-LICENSE) | 沿用已导出的 grid0-open、grid1-open、grid2-open 三份 FEM。保留几何、绕组、永磁体、滑带和材料点列 | [原始采用记录](pyleecan-slotted.md)。模板按登记的 SHA-256 绑定。材料表来自公开基准，未做样机标定 |
| OEAL 的 [P7 旧批次](../../experiments/hu_speed/angle_work/cogging-audit.tar.xz)、[P9 模型](../../experiments/hu_refinement/refinement.zip) 和 [#144](https://github.com/lse872317312010/open-engineering-agent-lab/pull/144)，MIT | 仅提取清单列出的 Python 文件与表。直接调用 p7_cogging_scan.solve，G0 指定 P9 的同一模板。G1、G2 复用既有分支。#144 提供初始动能和历史净功 | 每角保留原生输入与脚本。核对 P9 所有 91 个零电流角点和两档历史的 62 个角点。后处理方法有共同来源 |
| [xFEMM 1dba5a3](https://github.com/crobarcro/xfemm/tree/1dba5a3133ad1619d6c767edd7f6aa52a6d7a085) 仓库 GPLv3，[tangle b5d51ad](https://github.com/crobarcro/tangle/tree/b5d51ad8639526a83576b42aee5ce1ef82d96e9b) MIT | 独立调用 femmcli，Triangle 网格，mo_blockintegral(22、2、5)、mo_gapintegral(0、2) 与 mo_getprobleminfo。由上游源码构建，不分发程序 | 运行前后核对二进制。模板深度 1 m，只在读取时换算到 0.05 m，区域截面积无需乘叠长。其他构建保留独立身份。各第三方组件仍按各自许可使用 |
| Python 3.12、NumPy 2.2.6、[SciPy 1.15.3](../licenses/SciPy-1.15.3.txt)，[依赖清单](../../benchmarks/hu_recovery/requirements.txt) | 复用周期样条、原始梯形和与逐段 Simpson 对比，按每个三角形解线性方程组获得未平滑磁密 | 面积权重与 xFEMM 对照。节点位置相同不等于三角形内场值连续。材料超表占比与功的误差没有已证实的换算关系 |

## 复算和停止条件

1. 正常路径只需 Python 和现有磁场工具。使用本机自选区间无需联网取得新证据。代码不会自动下载或安装求解器。只有显式选择下载时才请求固定来源。获取 Git 版本或者构建失败可换成本地检出，不能自动换求解器。
2. 每个求解由原驱动限时，G0 为 30 s，G1 与 G2 为 180 s。已存解的转矩复读限时 90 s。求解异常记录在任务的 failures 目录。重启须显式选择相同任务。修改过的检查点、缺失的锚点或过期的摘要均不能通过核验。
3. 完整性检查读取 FEM、Lua、日志、ANS、面积与批次清单。每条工程假设独立报告，不因工程失败重试调参。未提供 MATLAB、三维有限元、温升、实测或控制性能的新增证据。后续须在同一带电流场解上评估更换转矩通道对机械角与采样反馈的影响。
