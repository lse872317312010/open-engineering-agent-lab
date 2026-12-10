# T0 首轮架构审计与复用决策（2026-12-10）

基线：[main 08dec4f](https://github.com/lse872317312010/open-engineering-agent-lab/tree/08dec4fe1dd74295f82664c7bf85a5e58154a8a3)。战略依据：[宪法 v1.1 / T0–T6，PR #105](https://github.com/lse872317312010/open-engineering-agent-lab/pull/105)（审计时尚未合并）。本文是首轮源码与上游文档审计，不宣称 T0 全部完成。未重新执行全部测试、未审核所有历史文件或下载证据包。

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

## T0.2 在途 PR 初筛

下表基于各 PR head 元数据、变更文件清单、返回的 Actions 状态及部分关键源码差异。不是完整逐文件 review。

| PR / head | 已核查事实 | 决策 |
|---|---|---|
| #74 / 46d58b1 | draft；15文件；14项返回 CI 成功、P7专项失败（43739635186）；reference_validity.py 为明确的采样窗守卫 | 保留负例：5.21736% 超过5%暂态预算，不能合并为已验收；T3 后续新契约和独立留出。 |
| #100 / 96192e2 | draft；101文件；本次返回30个 CI run 均成功；assemble-evidence.yml 含跨 run 来源校验、attest/release 权限 | T4 候选；拆开 manifest、workflow pin、FEMM、发布链等审查，不能将 producer 成功当 hosted 组装/签名/发布通过；先审权限和分支保护、release 审批。 |
| #101 / 38bc11e | draft；7文件；14项返回CI成功；metrics.py 改为非零目标、绝对值误差带和有向超调；foc.py 将保持电压按生效点分段积分 | 优先 T3 review。需复核新旧轨迹列语义、实际积分预算计数和公开 CLI/IR 兼容性；局部研究参数不等于已接入 IR。 |
| #102 / efdba38 | draft；3文件；14项返回CI成功；仅研究脚本/测试/文档，不改主执行路径 | 保留 1-DOF FSCD 实验，检查原论文、参数与独立参考，区分饱和/噪声/稳定性缺口。 |
| #103 / 3983d39 | draft；12文件；15项返回CI成功；base=alice/reproduce-hu-fscd-1dof（#102）；专项 48454483854 确有 Lake build、公理审计和 Python 回归 | 优先审 #102 再 #103；不要把代数正确性当稳定性。独立数学库迁移须单独版本化验证；不要直接按 #103 合并 main。 |
| #104 / da44323 | draft；4文件；11项返回CI成功；专项 48461012080：FMPy 0.3.26 与 MATLAB R2026a Update 5/Simulink 同 FMU、原始时钟对照；5e-16 A q轴最大差（PR证据记录）；workflow 限公开仓库、固定 action SHA、只读权限 | T1 优先 review。证据保留7天，优先留存可复现出处；仅同一 FMU 跨主机验证，不代表独立模型或任意后端等价，不宣称 MATLAB 适配已完成。 |

本轮不合并或关闭研究 PR。#105 在本次审计时 9/10 返回 CI 完成成功，Unified studies and control design 尚运行；遵守正常合并门槛。

## T0.3 外部能力候选（文档核验，不等于部署验收）

| 外部项目 / 来源 | 可直接复用 | 版本/许可边界 | 决策 |
|---|---|---|---|
| [MATLAB Agentic Toolkit](https://github.com/matlab/matlab-agentic-toolkit)、[MATLAB MCP Server](https://github.com/matlab/matlab-mcp-server) | MATLAB Skills、代码执行/分析、宿主配置 | [官方版本页](https://www.mathworks.com/products/agentic-ai.html) 的可见快照列 MATK-2026.09.a / MCP v0.13.0，不能据此声称最新；实际 release pin、组件许可待核查 | 复用候选；不复制通用 MATLAB Skill 或 MCP，不绕过授权。 |
| [Simulink Agentic Toolkit](https://github.com/matlab/simulink-agentic-toolkit) | 模型读写、测试、诊断、MBD Skills，基于 MATLAB MCP | 官方可见快照 SATK-2026.09.c；文档要求 MATLAB R2023a+ 及 Simulink，部分功能需额外产品；MCP 使用遵循 MathWorks 授权，不共享多用户服务；具体 release 与许可待核查 | 复用候选；OEAL 仅提供电机任务、固定验收与结果适配。 |
| [lean-lsp-mcp](https://github.com/oOo0oOo/lean-lsp-mcp) | 诊断、目标、定理检索与 LSP 工具 | MIT；[发布页](https://github.com/oOo0oOo/lean-lsp-mcp/releases) 可见 v0.33.0；与 #103 固定 Lean/Mathlib 工具链实际兼容性尚未实跑 | 复用候选；Lake/内核与独立公理审计保持最终验证权。 |
| [Agent Skills](https://agentskills.io/specification) | 标准 SKILL.md、渐进披露、参考校验器 | name/description、目录同名；宿主版本仍须检测 | 共享 Skill 源，不复制业务逻辑。 |
| [OpenAI Plugin 包装](https://developers.openai.com/plugins/build/plugins)、[Claude Code manifest](https://code.claude.com/docs/en/plugins/manifest-reference) | 插件打包及宿主校验 | OpenAI portable root plugin.json 或 Codex 兼容布局；Claude Code .claude-plugin/plugin.json，claude plugin validate；实际宿主版本/加载未测 | 共享 skills/ 与薄平台 manifest；不假设 manifest 通用，不预装未授权服务。 |

上述资料核验日期为 2026-12-10；文档展示的版本仅作为候选，不自动锁定。MathWorks 各仓库 LICENSE 页面本轮未能读取，不能声称已完成许可审查；在复制/分发第三方文件前必须核实，优先外部安装和链接。Lean 控制理论上游兼容性审查尚未完成。无新增依赖或安装行为。

## 决策记录（拟议 ADR）

1. 现有 CLI/API 是首选确定性入口，IR 不重建；缺口只在实际失败的能力契约上增量解决。
2. 外部官方 Skills/MCP 负责通用软件能力；OEAL Skill 负责具体电机科研意图、适用域、固定验收及证据。先封装一个现有可复现任务，再验证宿主安装与执行。
3. 先按真实模型能力检测并显式路由，不能仅凭安装软件名称回退；优先手动/显式 backend 配置，自动路由非必要则不建设。
4. 不新建通用 Harness、常驻调度服务或独立通用 MCP；重复固定任务先通过既有 CLI/CI 执行。
5. 保护现有失败证据、指标和基线；评审 #101–#104 的实际 diff 后再单独决定合并。

## 下一批任务与未关闭 Gate

- T0.1：完成主要执行/验证入口首轮核查；仍需扫描全部后端、测试、依赖锁、历史实验与 CI，不作退役决定。
- T0.2：完成在途 PR 初筛与重点 diff 抽查；待逐文件 review 和当前 main 合并后回归。
- T0.3：完成主要上游候选文档核查；待版本、许可证、宿主能力及 Lean 依赖的实际兼容性验证。
- 先完成 #101 与 #104 狭窄研究 PR 的评审；#102 → #103 串行审查；#100 保持独立；#74 维持失败状态。
- 首个 Skill 选 current-loop-design / paper-reproduction 的最小任务，基于固定 CLI/benchmark，不创建新工具。后续扩展 backend-selection 与 formal-verification。

T0 Gate 仍开放：本次只交付首轮审计和收敛建议，未新增功能、未重跑本地测试、未自动合并 PR、未删除任何资产。
