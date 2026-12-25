# OEAL Skill 与 Plugin 首个可执行切片

2026-12-10。实现依据：[宪法](../CONSTITUTION.md)与[T0–T6 计划](toolkit-transition-plan.md)。
本切片提供 `current-loop-design`，复用现有 CLI、受保护 Python 会话与固定 B1/P3
验收。没有增加求解器、MCP server、Agent runtime、后台服务或另一套指标。

本文保留 2026-12-10 试验环境与原结论。共享内容及两个分发 manifest 均为 0.2.0；此次 Codex 入口及分次验收方法见[本轮说明](codex-current-loop.md)。

## 分发结构与依赖

共享领域内容只有一份：
`plugins/oeal/skills/current-loop-design/` 下的 `SKILL.md`、执行契约与 UI 元数据。
`plugins/oeal/plugin.json` 使用 portable Agent Plugins 格式；
`plugins/oeal/.claude-plugin/plugin.json` 是 Claude Code 的薄适配。
仓库的 `.agents/plugins/marketplace.json` 与 `.claude-plugin/marketplace.json`
都指向同一个 `plugins/oeal` 目录。两种 manifest 只含分发元数据，不复制业务逻辑。

插件不内嵌 OEAL Python 包。执行时需要用户工作区中的 OEAL checkout，以及该版本
`pyproject.toml` 声明的 Python 依赖；从 checkout 根目录执行，并检查 `oeal.__file__`。
本次基线为 `6709e916ba91ad9fc2a3cecf027d9e4dd398584d`。插件安装成功本身不会安装
MATLAB、FMPy、Lean 或任何商业许可证，也不证明相应能力可用。

## 使用与安装

先在工程 checkout 选择 Python 环境，例如：

```sh
python -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/oeal validate-spec examples/ir/foc-experiment.json
.venv/bin/python benchmarks/validate_p3.py
```

Windows 可使用对应 `.venv\Scripts\python.exe` 与 `oeal.exe`。这一固定路径不需要
LLM 凭据；输出包含失败候选、修复候选、原始账本与重复运行校验。`oeal run-experiment`
的退出码只表示执行状态，不能代替 `verify_change` 或固定 benchmark 的验收结果。

在具有可写插件缓存的 Codex 环境，可从仓库根目录执行：

```sh
codex plugin marketplace add .
codex plugin add oeal@oeal-lab
codex plugin list --marketplace oeal-lab --json
```

卸载试装插件和来源使用：

```sh
codex plugin remove oeal@oeal-lab
codex plugin marketplace remove oeal-lab
```

这些命令来自实际 `codex plugin --help` / 子命令帮助。当前评审环境缓存只读，
`marketplace add` 在创建安装目录前失败，因此本环境没有完成安装、发现、调用和卸载验收。
不要把下表中的静态检查当作安装成功，也不要改权限或关闭宿主限制来制造通过结果。

Claude Code 可先验证，再按其官方本地开发入口加载：

```sh
claude plugin validate ./plugins/oeal --strict
claude --plugin-dir ./plugins/oeal
```

在已加载的会话使用 `/oeal:current-loop-design`。此处验证命令已实跑，本地加载并执行
模型任务尚未实测。仓库 marketplace 为后续正常安装提供元数据；未发布到任何公共目录。

## 实际验收记录

| 检查 | 2026-12-10 实际结果 |
|---|---|
| SKILL 基础结构 | skill-creator 的 `quick_validate.py` 通过 |
| Claude Code 原生 validator | npm 官方包 `@anthropic-ai/claude-code@2.1.337` 实跑 `plugin validate --strict`；退出 0，列出 `oeal:current-loop-design`；另有不影响该结果的目录展示图标提示 |
| Codex CLI | `0.172.0-alpha.2`，帮助命令正常；实际安装因宿主插件缓存只读失败，未计通过 |
| 独立代理使用共享 Skill | 新上下文代理只接收 Skill、干净 checkout 与“无 MATLAB、复现 5 A 整定”任务；实际执行成功，无源码修改 |
| 无 LLM 确定性入口 | 现有 `validate_p3.py` 完整执行两轮，固定失败与修复均保留，重复 SHA 一致 |
| 同会话 API 与 CLI | 工厂 API 的提案/运行/独立验收/比较通过；CLI 样点与成功候选逐值相等；账本散列核验通过 |
| 两个宿主安装并执行同一任务 | **未完成**，不能将以上检查合计成两个宿主通过 |

固定工况为 48 V 合成 PMSM、20 kHz 电流环、5 A 阶跃。两候选均令
`bandwidth_per_s = tracking_rate_per_s`，单位为 s⁻¹。

| 指标 | 固定门槛 | 50 s⁻¹ | 2000 s⁻¹ |
|---|---|---:|---:|
| 尾段电流误差 | ≤ 0.05 A | 2.0277134745 A | 0.0001291159 A |
| 超调 | ≤ 0.5 A | 0 A | 0.0001451050 A |
| 调节时间 | 非空且 ≤ 5 ms | 未进入并保持误差带 | 1.90 ms |
| 电压越界次数 | 0 | 0 | 0 |
| 判定 | 四项同时成立 | 失败 | 通过 |

低带宽候选在规定观察窗内响应过慢。两候选都没有饱和，本次不证明抗饱和效果。
重复 SHA-256 为 `16c2a2ce6df64356872030007004990b7c35dee5d29b88f16d404bdce0949670`。
原始报告、两个候选的完整账本、API 重放与环境记录保存在
[本次证据目录](../evidence/toolkit/current-loop-design/2026-12-10/README.md)。
这是一项 Skill 使用试跑及确定性回归，不是跨 Harness 收益评测或自主优化实验。

## 尚未关闭的范围

T2 Gate 保持开放：还需两个可访问宿主的真实安装/发现/调用/卸载与错误路径验收；
`paper-reproduction`、`backend-selection`、`formal-verification` 尚未作为 Skill 交付。
MATLAB/FMI 能力检测与语义相容回退属于 T1；本包只提供已验证的 native B1 入口。

所有结果为 `model_simulated`。它们没有验证真实电机、硬实时、稳定性、饱和控制器或
MATLAB 等价性。原有研究 PR 的能力不会因为插件包装而自动成为 main 的能力。

## 规范来源

- [Agent Skills specification](https://agentskills.io/specification)
- [OpenAI plugin packaging](https://developers.openai.com/plugins/build/plugins)
- [Claude Code manifest reference](https://code.claude.com/docs/en/plugins/manifest-reference)

采用上游规定的 Skill 目录与插件格式；本地 CLI 的实际输出、精确版本及限制优先于
“某格式理论上兼容”的推断。未复制第三方 MATLAB/Lean Skill，也未改变它们的许可。
