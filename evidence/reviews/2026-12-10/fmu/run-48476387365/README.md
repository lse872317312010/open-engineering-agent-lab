# #104 修复后 FMU 跨宿主证据

来源：[GitHub Actions run 48476387365](https://github.com/lse872317312010/open-engineering-agent-lab/actions/runs/48476387365)，
执行提交 `c34fda33ea7bb7e62d8b2784911f188dd5dc4f87`。

本目录保存 GitHub 返回的原始 ZIP，以及从中抽取的小 JSON。原始 CSV 和 FMU 字节保留在 ZIP 内，未重复展开入库。
下载后实际重算两个 ZIP 的 SHA-256，与 GitHub artifact metadata 一致；再临时解压并运行该提交的 `pulse.py compare`。
比较器 Git blob 为 `eea72f318bd41bd9b8c45c10823fdd2589329853`，本地文件与远端该提交的 blob 一致。

| 原始工件 | Artifact ID | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| fmpy-joint-pulse.zip | 16368855479 | 34802 | 4532df77110940a1e9b8a4a5f7aa41f865be6b137a956587e357505240344279 |
| simulink-joint-pulse.zip | 16369108023 | 17362 | 1a1b37b43de2182c77dcf9a0f472f7d9406d17bd3efdc1a9babe8fb058b40c57 |

## 验证结果

- 本地 compare 退出码 **0**；重新计算的完整报告与 hosted `parity.json` 逐字段相等。
- 两次 Simulink 仿真 `simulation_warning_counts` 均为 **0**；这是 `SimulationMetadata.ExecutionInfo.WarningDiagnostics` 的检查结果。
- 该结论**仅限两次脉冲仿真的诊断**，不表示 MATLAB 启动或 GitHub Actions 整段日志没有 warning；个人目录与 Node action 的 warning 不在这个检查范围。
- 同一 FMU 的正常/延迟两组均使用 301 个点、5 µs 通信步长，不做时间移位或插值。
- 两组最大绝对差相同：id `4.87890977618477e-19 A`，iq `4.996003610813204e-16 A`，轴转矩 `4.85722573273506e-17 N*m`。容差仍为 `1e-8`。
- 100 µs 的相位负例：正常 iq `0.0618750676163786 A`，输入故意延迟 50 µs 后 iq `0 A`。
- 此次 FMU SHA-256 为 `42c7a759635116f14a674f9cf1ca0d0a6c47d98a039c74283cfea977abd33622`。

`artifact-metadata.json` 保存 GitHub 工件来源、到期时间及预期散列；`verification.json` 保存本地复核信息。
`parity-hosted.json` 是原报告，`parity-recomputed.json` 是再次执行比较器产生的报告。
`simulink.json` 保存实际 MATLAB 版本和两次仿真告警数；其他 JSON 保存 FMU 构建来源与冻结试验规格。

复核时分别解压两个 ZIP，在上述提交使用：

```sh
python experiments/simulink-fmu/pulse.py compare \
  --bundle <fmpy-joint-pulse解压目录> --output <simulink-joint-pulse解压目录>
```

这份证据支持固定同二进制 FMU 的主机时钟和单位互操作；不等于独立电机方程验证、闭环控制或真实硬件验证，也不表示通用后端回退已经交付。
