# T0 架构审计与执行复核（2026-12-10）

初审源码基线为 [08dec4f](https://github.com/lse872317312010/open-engineering-agent-lab/tree/08dec4fe1dd74295f82664c7bf85a5e58154a8a3)。本轮执行基线为 [main 6709e91](https://github.com/lse872317312010/open-engineering-agent-lab/tree/6709e916ba91ad9fc2a3cecf027d9e4dd398584d)：#105 的10条工作流全部成功，宪法 v1.1 与 T0–T6 计划已正常合并。本文记录源码核对、全部在途 PR 审读、针对性实跑和真实缺陷修复；不宣称全仓所有工具或 T0/T1/T2 Gate 均已验收。

## T0.1 已有能力与处理决定

| 资产 | 已核实源码 | 决策及边界 |
|---|---|---|
| 安装、命令行 | pyproject.toml: project.scripts；src/oeal/cli.py:81–147 | 保留 oeal CLI；已有 list-models、validate-spec、run-experiment、simulate、simulate-foc、simulate-joint。Skill 直接调用，先不新增另一套执行入口。 |
| 工程语义 | src/oeal/ir.py:18–72；src/oeal/studies.py:42–75、130–243 | 保留版本化 IR 0.1/0.2、单位/时钟/预算校验；现有固定七配置，不等于动态插件发现或后端可用性检查。 |
| 后端调用 | src/oeal/experiments.py:12；src/oeal/studies.py:562–613 | 复用统一执行与 CSV/JSON 流；只按具体任务增加薄适配；不可自动以语义不同的 profile 代换。 |
| 领域约束 | src/oeal/agent_tools.py:15–137；src/oeal/study_tools.py:17–102 | 保留参数白名单、固定目标、可信会话输出绑定；这不是操作系统沙箱，也不是通用 Agent runtime。 |
| 确定性策略 | src/oeal/agent_tools.py:138–180 | 保留离线两步调参回归和 create_experiment_tools；无需在线 LLM，不重写为 Agent loop。 |
| 控制分析 | src/oeal/design_analysis.py:13–125 | 保留 python-control / SALib 降阶筛选，按已有误差和适用域使用。 |
| 独立验收 | src/oeal/metrics.py:8–51；src/oeal/studies.py:448–561；study_tools.verify_change | 保留独立重算；metrics 目前拒绝负 q 目标，#101 提供有针对性修复。 |
| 证据账本 | src/oeal/agent_tools.py:111–135；benchmarks/evidence_manifest.py | 保留内容寻址、证据分级与散列；会话可信集合是进程内，不能宣称跨进程恢复或不可篡改服务。#100 为升级候选。 |
| CI / SIL | .github/workflows/ci.yml；docs/acceptance-scope.md | 复用 Python 3.10–3.12、ruff、unittest 和现有仿真/处理器验证。保持真实证据等级；不要求实机。 |

依赖流：外部 Harness / Skill → oeal CLI 或现有 Python API → IR 校验 → 固定模型注册及执行 → 原始结果流 → 独立重算与内容寻址证据。外部 MATLAB/Lean 工具可独立调用，但必须通过任务契约与证据验收衔接。CLI 不需 LLM；若确需 Agent 介入，由上层宿主触发。

重复建设禁区：通用任务队列、Agent loop、求解器、已有 MATLAB/Simulink 或 Lean MCP、第二套 IR/指标系统。当前没有经充分回归证明可删除的模块；不执行无依据的代码删除。

## T0.2 在途 PR 的完整审查与处置

每条研究 PR 均已完成全 diff 审读。下表区分本地实跑、已观察的 hosted 证据和未验证范围；完整命令、误差与失败记录见对应审查文件。

| PR | 本轮实际发现与验证 | 处置 / 当前发布提交 |
|---|---|---|
| [#74](https://github.com/lse872317312010/open-engineering-agent-lab/pull/74) | 15文件全读；15个轻量测试通过、2个因Gmsh缺失跳过。原CI确认反向100°C两就绪窗最大5.217357687% > 固定5%；步长减半仍失败。16个未就绪窗最大79.7329%仍保留。 | 保持原 `46d58b1` 草稿及失败状态；仅两个文档合并冲突。保留稳态资产与反例，不放宽阈值。[详细审查](reviews/pr-74-2026-12-10.md) |
| [#100](https://github.com/lse872317312010/open-engineering-agent-lab/pull/100) | 93份workflow完整归一化比较：88份纯pin/runner变更、2份实质变更、3份新增；原90份保护字段不变。发现本地源HEAD被误报为安装版本，改用pip安装元数据。7个输入测试、3个manifest测试、93份policy、真实工件及11类负例/tar往返通过。 | 修复 `5ee6093`；对齐main并保留#99全部门槛/负例的合并提交 `573d86a`。仍为draft，最新CI待核对；assembly/attest/release和Windows COM未端到端验收。[详细审查](reviews/pr-100-2026-12-10.md) |
| [#101](https://github.com/lse872317312010/open-engineering-agent-lab/pull/101) | 7文件全读；确认分段ceil导致120万预算估计实际执行240万RK4步，已按真实子步提前拒绝。40个聚焦回归通过；16工况50产物修复前后逐字节相同，8历史场景逐元素相同，默认CLI逐字节相同。 | 修复发布为 `9d5c4e6`；新head常规CI已成功，其他研究工作流仍需按该head核对。保持草稿，不以旧green代替新检查。[详细审查](reviews/pr-101-2026-12-10.md) |
| [#102](https://github.com/lse872317312010/open-engineering-agent-lab/pull/102) / `efdba38` | 3文件全读及接受稿核对；12固定工况通过。与#103的15产物逐字节相同；RK4/闭式最大电流差7.2113e-9 A。 | 声明的无饱和SPMSM研究范围内无阻断问题；不当作通用后端或稳定性证明。[联合审查](reviews/pr-103-2026-12-10.md) |
| [#103](https://github.com/lse872317312010/open-engineering-agent-lab/pull/103) / `3983d39` | 全增量审读；5个聚焦测试通过，缺延迟/共轭/奇异拒绝三种变异检出。读取真实Lean CI：固定4.29.0/Mathlib，10定理只用propext/Quot.sound。本地未运行Lake。 | 保持#102堆叠关系；代数契约无阻断问题，稳定性/饱和/浮点误差未证明。未迁移独立库。 |
| [#104](https://github.com/lse872317312010/open-engineering-agent-lab/pull/104) | 全4文件及复用构建器审读；本地FMPy重跑与原hosted轨迹逐点差0；8项验收负例通过。原MATLAB日志发现V/N*m/W共用零源的单位告警，已用独立源/显式单位和诊断验收修复。 | 修复 `c34fda3` 的 [新run 48476387365](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48476387365) 两个job均成功；真实MATLAB/Simulink两次仿真诊断告警数 `[0,0]`，保持原时钟及1e-8门槛。[详细审查](reviews/pr-104-2026-12-10.md) |

#104 的“零告警”仅指 `SimulationMetadata.ExecutionInfo.WarningDiagnostics`；MATLAB启动的个人目录提示和GitHub action的Node弃用提示仍在原日志中。两个宿主使用同一FMU，其一致性不等于独立电机方程或物理模型验证。

审查与小型原始证据保存在 [evidence/reviews/2026-12-10](../evidence/reviews/2026-12-10/)。原始和修复后的FMU运行ZIP均保留，避免仅依赖7天Actions缓存；两次运行分目录记录，不覆盖原告警证据。#74的约733MB工件没有下载或重复纳入Git。

## T0.3 上游复用核查

已读取以下固定源码快照的 LICENSE 和能力清单。这里记录可复核的提交/许可边界，不把网页展示版本当作已安装或“最新兼容”版本。

| 上游 | 已核实的版本 / 许可 / 能力 | 复用边界 |
|---|---|---|
| [MATLAB Agentic Toolkit](https://github.com/matlab/matlab-agentic-toolkit/tree/f4ea3b4521cf9ff518468cdaa92fc80c6e47f4da) | `f4ea3b4`；[LICENSE](https://github.com/matlab/matlab-agentic-toolkit/blob/f4ea3b4521cf9ff518468cdaa92fc80c6e47f4da/LICENSE.md)允许按条件再分发，使用及衍生限与MathWorks产品/服务配合；manifest含控制系统、编程、测试等Skill groups及MATLAB MCP依赖。 | 外部安装/调用通用MATLAB能力；OEAL只定义电机目标、契约和验收；不把其内容改标MIT后用于通用替代软件。 |
| [MATLAB MCP Server](https://github.com/matlab/matlab-mcp-server/tree/b12134ef93240ac3fbfba1f46c74ac95d7015ff8) | `b12134e`；[LICENSE](https://github.com/matlab/matlab-mcp-server/blob/b12134ef93240ac3fbfba1f46c74ac95d7015ff8/LICENSE.md)同类MathWorks使用限制，另有第三方许可目录；manifest列多平台binary与mltbx。 | 复用官方执行接口；官方README限制多用户共享MCP，部署前按实际授权核查。未安装或改造成集中共享服务。 |
| [Simulink Agentic Toolkit](https://github.com/matlab/simulink-agentic-toolkit/tree/71210fdfc6887256f2715227ab914d52b4ba1925) | `71210fd`；[LICENSE](https://github.com/matlab/simulink-agentic-toolkit/blob/71210fdfc6887256f2715227ab914d52b4ba1925/LICENSE.md)同类限制；manifest明确各Skill group所需Simulink/Control Design/Simscape等产品。 | 软件存在不代表所需Toolbox或许可可用。#104导入试点不构成整个Toolkit验收。 |
| [lean-lsp-mcp](https://github.com/oOo0oOo/lean-lsp-mcp/tree/7932203d79db213852db215835bd79c943bb99b0) | `7932203`；pyproject声明0.33.0、Python>=3.10；[MIT LICENSE](https://github.com/oOo0oOo/lean-lsp-mcp/blob/7932203d79db213852db215835bd79c943bb99b0/LICENSE)。 | 复用LSP/MCP，最终判定仍由Lake/Lean内核及公理审计。与#103工具链的MCP实际兼容性尚未实跑。 |
| [Agent Skills](https://agentskills.io/specification) | 共享SKILL.md/渐进披露，基础validator实际通过首个Skill。 | 只有一份领域工作流；平台manifest不复制业务逻辑。 |
| [OpenAI plugin](https://developers.openai.com/plugins/build/plugins) / [Claude manifest](https://code.claude.com/docs/en/plugins/manifest-reference) | Codex CLI0.172.0-alpha.2实际安装因本环境缓存只读失败；Claude Code2.1.337原生validator退出0并列出共享Skill。 | [#107](https://github.com/lse872317312010/open-engineering-agent-lab/pull/107)提供首个Skill与薄适配；独立代理执行任务成功，但两个宿主安装执行Gate尚未完成。 |

MathWorks三个LICENSE的blob分别为 `7f17a1e...`、`045bcc2c...`、`01f4b13f...`，已用固定commit重读核对；Lean LICENSE blob为 `40b5e4b5...`。没有把第三方Skill代码复制到OEAL。发布二进制版本/散列、全部依赖锁及实际宿主兼容性仍需在具体接入时验证。

## 已采用的最小架构决策

见 [ADR 0001](adr/0001-toolkit-entry-and-distribution.md)：沿用既有CLI/API、IR与独立验收；共享Skill负责领域任务；Plugin仅分发；先用显式backend及契约验证组织能力；通用MATLAB/Lean工具外部复用；固定任务独立于LLM运行。

## Gate 与后续执行

- **T0.1**：主要入口/依赖关系审计完成，保留原能力；没有证明任何旧模块可安全删除。全部历史后端、依赖锁与运行环境的穷尽审计未做。
- **T0.2**：六条在途PR全diff审读与针对性验证完成，三个真实缺陷已发布修复；#100工作流冲突已收敛。新head的全部CI仍以各PR实时状态为准。没有自动合并研究PR。
- **T0.3**：固定上游源码/许可及首个分发格式已核查；MathWorks实际组件版本选择、Lean MCP兼容性和双宿主执行仍未关闭。
- **T1**：#104修复后同FMU跨宿主试点通过；通用能力/许可证检测和语义相容回退尚未交付。
- **T2**：#107交付current-loop-design及原始试跑证据；另外三个Skill、双宿主完整生命周期尚未交付。
- **T3/T4**：FSCD/代数证明与证据流水线的适用范围已审清；稳定性、饱和、独立库迁移、assembly/attest/release/Windows链路保持未验证。

下一批优先收敛现有三条修复PR的新head CI，再实现具体任务的后端能力探测与相容性负例；首个Skill在可访问宿主完成实际安装/调用后才关闭T2对应Gate。不扩大为通用路由器或后台平台。
