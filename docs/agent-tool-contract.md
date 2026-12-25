# P3 受限研发闭环契约

受保护目标是 examples/ir/foc-experiment.json 的全部模型、时钟、参考与预算；
唯一可提议字段为 bandwidth_per_s 和 tracking_rate_per_s，范围 (0,5000]。
验收器只读取原始 samples 重算指标，忽略可伪造的 result.metrics。
固定阈值仍为 P1 在实验前声明的 b1_passes，不允许工具调用设置阈值或电流目标。

IR 0.1 与 IR 0.2 会话在提案、执行和验收时都检查各自允许的增益范围。
直接提交候选或修改已返回的候选也受此约束。成功写入实验和原始结果后，
本次会话才允许验收。IR 0.1 的 result_sha256 始终指向账本中原始 result
的规范散列。调用方修改报告指标不会改变该散列或验收结论。
来源提交、采样语义等其他字段必须与会话中的原始记录一致。
该绑定检查只证明会话内的一致性，不验证外部提交的真实性。

工具：inspect_model、propose_change、run_experiment、compare_results、
verify_change、record_evidence。只接受 JSON/标量，不接受路径、代码、动态导入、
shell、编译器参数或目标设备。对 native FOC 接口提供固定功能，不开放任意 Python。
这些是应用权限边界，不是能隔离恶意本地 Python 进程的 OS 沙箱。

每个输入/结果/验收/trace 都规范序列化并按 SHA-256 存为账本文件；
写入使用排他创建，不覆盖已有对象。记录 proposal → run → independent verification →
failure diagnosis → repair → verification。当前证据等级只能生成 model_simulated。

首个用例由本次实施助手提出：先试 50/s（预期调节过慢），若固定目标失败，
根据 2%调节时间约 ln(50)/bandwidth 估计选 2000/s，再独立验收。
该离线策略是可复现的工具协议/Agent trace 回归，不宣称测试过某家在线 LLM 或
任意自然语言自主规划。LLM 可替换，通过同一白名单 API 提议变更。
连续两次运行必须得到相同 proposal、raw sample 与验证结果散列。

## Codex 固定任务的独立复算

不同执行不能共用一份通过报告。调用方先分配新的 32 位小写十六进制编号，
在同一干净 Git 检出、同一 Python 环境中依次执行以下命令。

```sh
run_id=$(python -c 'import uuid; print(uuid.uuid4().hex)')
python benchmarks/validate_p3.py --run-id "$run_id" &&
python benchmarks/validate_p3.py --verify-run "$run_id"
```

- 首条命令排他创建 `outputs/p3/runs/<run_id>/`，两次运行的散列相同且先失败后通过，
  才发布完整 `report.json`。已有编号即失败。中途失败的账本保留供诊断。
- 第二个进程从冻结输入重新仿真。沿用原受保护会话和 B1 原始数据验收器，
  只读比对两个候选的原始波形记录、两个重算结果、迭代对象和报告。无法补写缺失对象。
  这能检验执行与证据的一致性，无法独立证明物理模型或仿真器本身正确。
- 必须同时核对本次两个进程的退出码为零，`p3.json` 和 `p3.verified`
  中的编号、提交、重复 SHA-256 一致且符合调用方预期。失败、超时、缺失回执、
  目录只读均保留错误并停止。不得把旧文件、一次 CLI 退出 0 或相同散列当作本次通过。
- 编号不参与可重复的迭代散列。命名执行以本次 Git HEAD 标记记录，另记工作树改动和
  依赖版本。逐值复算需同环境。受信任调用方负责控制编号、源码及权限，散列不证明来源。
- 无参数命令保留原 `outputs/p3/report.json` 和 `ledger/`，现有调用方仍可使用。
  该旧路径不作为任何命名执行的凭据。
