# T3 首条研究证据链：分数步延迟与 PMSM 电流环

这是一张最小痛点索引和一条可复现验证路径。使用已有草稿，不迁移仓库、不引入证据平台、不合并草稿。以下三类证据分别验收，不用其中一类代替另一类。

| 痛点 | 指标与适用条件 | 现有资产 | 当前边界 |
| --- | --- | --- | --- |
| 更新迟到导致电流环失去裕量 | 48 V 合成平均桥、20 kHz、固定 PI、±1 A，延迟 0/5/25/50 µs；沿目标方向的超调、2% 稳定时间、积分步长收敛 | [#101 固定 PI 延迟扫掠](https://github.com/lse872317312010/open-engineering-agent-lab/pull/101) | 扫掠不是目标机带宽实测，晚装载与物理传播不能合称一个硬件指标 |
| 高电频下的交叉耦合 | 48 V 合成 SPMSM、±30% 电感、两电频；名义 q 带宽匹配后看 d 峰值、q 误差积分 | [#102 论文复现](https://github.com/lse872317312010/open-engineering-agent-lab/pull/102)、[Hu et al.](https://doi.org/10.1109/TTE.2025.3619989) | 仅 1-DOF 线性未饱和区；稳定性、限幅恢复和实际噪声未验收 |
| 公式遗漏时延项、共轭或奇异条件 | 复核互补零点分子、前导时移、归一化域；用非 DC 负例避免 DC 通过掩盖错误 | [#103 精确 Lean/公理审计 CI](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48454483854) | 代数证明不能推出闭环稳定或实际时序 |
| 功率级/电机热限制 | 温升、持续转矩、热模型误差；按既有 P7 继续 | [P7 路线图](p7-open-fea-roadmap.md) | 独立工作流，不把热结论写进本证据链 |

## 固定来源和验收

1. 延迟生产者使用 #101 的修复后提交 `9d5c4e6e6255b0445e214102a52ba0f5f42af8e0`。
2. FSCD 数值及 Python 形式化合规测试使用 #103 的 `3983d39bfdd1a55cc12dc948160798e97aacfc8e`，该提交叠加在 #102 上。
   同 SHA 的 Lean 公理审计独立链接，验证十条定理；本工作流不另装 Lean，不把 Python 测试当作现场 Lean 验证。
3. 保持两个生产者已有门槛。独立审计器只读原始数组，复核完整 16/12 组、样本时标和参考、PI 有符号超调与 2% 进入时间、
   FSCD 的 d 峰值与 q 误差积分，以及延迟工况配置与原始波形哈希。FSCD 电压限幅和 RK4/精确解的对照仍由原生产者执行；
   CSV 中没有 FSCD 电压原始流，不能宣称独立重算了限幅。
4. 用独立 **10% 超调筛选示例** 固定一个负结果：0/5 µs 通过，25/50 µs 拒绝，每个方向和积分步长一致。这是
   验证“实验完整性通过”不等于“设计筛选通过”的合成例，不是产品指标，也不改 B1 阈值。
5. 独立审计失败须返回非零；包括 raw CSV 被改写、摘要谎报且 raw 不变、丢失工况。保留原始数据和交叉校验输出。
   新工作流只使用现有生产者和只读校验，无 LLM、MATLAB 许可、硬件、私有凭据或发布步骤。

## 怎么复跑

在 GitHub Actions 运行 **T3 current loop evidence replay**。本地也可在两个固定 SHA 的干净 checkout 上运行相同命令；
使用 Python 3.12 和工作流内固定依赖。以下假设审计仓库旁有 `../oeal-delay` 和 `../oeal-hu`：

```sh
PYTHONPATH=../oeal-delay/src python ../oeal-delay/benchmarks/foc_actuation_delay.py \
  --output outputs/t3/delay
PYTHONPATH=../oeal-hu/src python ../oeal-hu/benchmarks/reproduce_hu_fscd.py \
  --output outputs/t3/fscd
python benchmarks/audit_t3_current_loop.py \
  outputs/t3/delay outputs/t3/fscd --exercise-rejections > outputs/t3/audit.json
```

独立审计输出筛选决策及全部工况波形散列。受控篡改只作用于临时副本；
原始文件在 CI 工件保留 14 天。正式数学检查从 #103 的锁定 SHA 和 CI 查证，
通用后端选择、双宿主 Skill 以及独立抗饱和研究仍未完成。
