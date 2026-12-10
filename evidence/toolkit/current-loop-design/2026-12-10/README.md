# Current-loop-design 使用证据（2026-12-10）

源码为 `6709e916ba91ad9fc2a3cecf027d9e4dd398584d`，执行前后工作树干净。Python 3.12.16、NumPy 2.3.5、jsonschema 4.26.0。独立代理按共享 Skill 执行原 native B1 回归；没有 MATLAB、设备或在线 LLM 优化参与确定性计算。

- `p3/report.json`：先失败、后修复、重复运行一致的原始报告。
- `p3/ledger/`：完整原始输入、13列样点、独立验收与重复记录，保留失败。
- `api-report.json`：另一个受保护会话的重放与比较。
- `runtime.json`、`commands.json`：实际环境、工作目录、源码版本及命令。
- `evidence-audit.json`：规范JSON散列、输入/输出绑定和CLI样点相等检查。
- `sha256.json`：本次留存文件的字节散列，不是签名。

原始记录中的执行主机绝对路径与 UTC 时间保持原样，用于来源记录；其中 `outputs/current-loop` 的重复原始流没有另存一份，其样点一致性由审计与P3完整账本记录。不要将主机路径当作另一个环境必须存在的路径。实际命令设置了 `PYTHONPATH=src` 和 `GITHUB_SHA=6709e916ba91ad9fc2a3cecf027d9e4dd398584d`，两个原始结果的 `source_commit` 均为该提交，与干净工作树记录一致。完整重复散列包含来源字段；未设置 `GITHUB_SHA` 的运行会记录 `unrecorded`，因此即使轨迹相同，其完整散列也会不同。

在该固定提交的干净checkout根目录复现完整记录（先用 `git rev-parse HEAD` 核对；不要在其他源码版本上伪填该值）：

```sh
python -m pip install -e .
GITHUB_SHA=6709e916ba91ad9fc2a3cecf027d9e4dd398584d python benchmarks/validate_p3.py
```

本目录不宣称 Codex/Claude 双宿主安装通过；该 Gate 仍开放。完整边界与指标见 [接入记录](../../../../docs/toolkit-distribution.md)。
