# 四档积分下的带载反馈

[交互工作台](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-loaded-steps) · [离线计算](START.md) · [预登记](PROTOCOL.md) · [复用与许可](../../research/reviews/hu-loaded-steps.md) · [逐项报告](evidence/report.json)

## 如何调用

1. plan.py 校验 [#142](../hu_load_prediction/README.md) 与 #134 依赖，按物理初值、目标、采样方式、细分数生成试验。冻结提交 [519bca1](https://github.com/lse872317312010/open-engineering-agent-lab/commit/519bca1bfd5b7b1ba341aa342751617323341aa4)。输入哈希见 contract.json。
2. refine_drive.py 使用原有电流控制、PWM、运动场表和热模型。自然路径用原生成器。诊断路径从给定供体采样，重新量化、估速、计算双字和锁存。只有 R 可在消隐位上重复供体电平。生成提交 [d67bdc6](https://github.com/lse872317312010/open-engineering-agent-lab/commit/d67bdc6dae1deab0e64fb728ffe3eed26a56a147)。
3. independent.py 重新构造采样、驱动和场量。contrasts.py 按同一物理时刻和两种顺序分解。step_review.py 在独立进程中复算，verify_steps.py 对照归档。export_steps.py 向网页提供 286 个电流点和 285 个事件标记，显示量四舍五入到 1 µA。门槛始终用原始双精度数。
4. [manifest.json](evidence/manifest.json) 的 origin 为 #142 时，读取同一仓库 hu_load_prediction/evidence/raw 目录下的对应文件并核对摘要。本目录归档另 114 条。仓库复验与精简包的冷启动均覆盖全部 174 条。

```bash
# 在仓库根目录，使用已安装 requirements.txt 的 Python 3.12
export PYTHONPATH="$PWD/src" OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
cd experiments/hu_loaded_steps
python -m unittest discover -v
python verify_steps.py --jobs 4
python refine_drive.py replay --inherit --jobs 4
python step_review.py replay --jobs 4
python verify_steps.py --replay replay --jobs 4
```

## 观察与限制

本次为已知输入的再检验。120 条自然轨迹和 54 条干预均完成，共 2,630,408 个积分端点。90 对相邻档的六项判定均未改变。预测在三个历史输入和十二个原留出输入上四档均送达并回带，满足开关端点和相电流检查。原留出 48 对的相电流峰值、铜耗均未增加。直接使用旧采样时，15 组送达，均未达到四档全部回带。两者均关闭投影回算。

| 相邻积分次数 | 旧采样最大差 | 预测最大差 | 预测差 ≤ 5 mA 且判定相同 |
|---|---:|---:|---:|
| 1 → 2 | 288.223 mA | 8.283 mA | 6 / 15 |
| 2 → 4 | 294.091 mA | 6.223 mA | 11 / 15 |
| 4 → 8 | 339.441 mA | 5.483 mA | 14 / 15 |

**两种配置均未通过全体 5 mA 筛查。** 旧采样 8 组、预测 4 组存在相邻档最大差上升。预测对原留出 12 组的 4→8 差均小于旧采样。历史 wrap-m0800 的预测差仍达 5.483247 mA，在 8.95 ms 取峰。两档编码器读数全程相同。首次电平差在约 0.688 ms，A 相在 0.875 ms 采样时跨越 −10.5 码，0.925 ms 起比较值不同。该输入不属于预选干预，不能用这一时间顺序断言主因。

预指定的 18 对干预在各自自然峰差处都满足双序历史主导规则，包括假设指定的三组旧采样 1→2。以 dusk-p0800 旧采样 1→2 为例，13.8 ms 的 288.223 mA 投影由固定电平细分 −0.022 mA、恢复本机续流 +2.485 mA、再换历史 +285.761 mA 组成。先换历史为 +289.067 mA，再细分为 −0.844 mA。单独跑固定 A 历史时全程最大差 4.857 mA，固定 D 历史为 4.702 mA。首次分叉、峰差来源和全程最大值分别登记。

证据等级为 model_simulated。既未证明渐近收敛，也没有评价速度外环、长时间热平衡、器件额定值或实物精度。下一步在独立登记下追查跨零输入并重检更细积分。原始失败保留。
