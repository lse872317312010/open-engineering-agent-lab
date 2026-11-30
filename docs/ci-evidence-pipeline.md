# 两层 CI 证据流水线

```mermaid
flowchart LR
    P[Producer] --> D[Actions artifact]
    D --> A[Assemble]
    A --> B[Bundle artifact and SHA-256]
    B --> T[Build provenance]
    T --> R[Release after approval]
```

第一层在原 workflow 上执行工程计算并上传证据。第二层从成功的 producer run 下载指定 artifact，按 [证据契约](ci-evidence-contract.md) 校验 run ID、attempt、提交和文件摘要，再打包成 `oeal-evidence.tar.gz` 和 `SHA256SUMS`。独立的 attest job 为包生成 GitHub build provenance，记录执行组装的工作流。producer 的身份和提交保留在包内清单中。

## P8 试点

在默认分支上手动运行 **P8 external magnetic fit smoke**。成功后会触发组装。也可以在默认分支手动运行 **Assemble evidence**，提供 producer 的 `run_id` 和逗号分隔的 `phases`。目前支持的列表只有 `p8-external-fit`。组装使用该 run 最新的成功 attempt 和当前保留的 artifact。重跑 producer 时，同名 artifact 会被替换。PR 和 fork 的结果留在各自的 producer run 中。

留空 `tag` 即可下载 bundle artifact。要发布，手动传入指向 producer 提交的已有 tag。首次发布前，维护者必须在仓库 **Settings → Environments** 创建 `release` 环境并配置 **Required reviewers**。缺少此配置时，GitHub 不会按预期暂停发布 job 等待人工审批。发布 job 还会检查当前组装 run 的审批记录，缺少 `release` 审批记录时会失败。已有同名 Release 时 `gh release create` 会失败，可由维护者检查现有资产。发布应使用稳定的 tag，审核期间移动 tag 会使提交校验失败。

## 接入 producer

1. 在成功运行后用 `python tools/evidence_manifest.py generate <artifact-root> --phase <phase> --tier <tier>` 生成清单。通过可重复的 `--input` 和 `--upstream name=revision` 记录留存输入和上游版本。有依赖锁文件时，随包上传并通过 `--lockfile` 记录其相对路径。
2. 上传整个证据目录并设置可识别的 artifact 名称。上传根部应包含 `manifest.json`，其余文件的路径应和清单一致。只纳入允许公开的文件。
3. 在组装工作流中登记阶段与 artifact 名、producer 文件和触发事件的对应关系。保留对来源仓库、分支、运行状态、提交和 run attempt 的校验。新增平台的 producer 可以沿用相同清单格式，组装端只读取文件数据。

## 校验与归档

下载 bundle artifact 或 Release 附件后，在文件所在目录执行以下命令。替换示例中的 run ID 和提交值。

```sh
sha256sum -c SHA256SUMS
gh attestation verify oeal-evidence.tar.gz \
  --repo lse872317312010/open-engineering-agent-lab \
  --signer-workflow lse872317312010/open-engineering-agent-lab/.github/workflows/assemble-evidence.yml
tar -xzf oeal-evidence.tar.gz
python tools/evidence_manifest.py verify p8-external-fit --phase p8-external-fit \
  --run-id 123456789 --git-sha <producer-commit>
```

Actions artifact 有保留期。长期归档可使用经批准的 Release，或在到期前将 bundle、`SHA256SUMS`、producer run 链接及 `gh attestation download` 得到的证明副本一起存入长期存储。保留包内清单和原始摘要，以便独立完成逐文件校验。

## 夜间复现

**Nightly canonical reproduction** 每天 UTC 03:23 调用已有 PMSM 锁转子算例，将仿真末端 q 轴电流和解析 RL 响应比较，沿用现有测试的绝对容差 `1e-5 A`。该工作流也支持手动运行。公开仓库连续 60 天无活动，GitHub 会自动停用定时工作流。恢复时可手动启用。 [GitHub 工作流启停说明](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/disable-and-enable-workflows)

## 后续工作

接入更多 producer 并验证 Windows 到 Linux 的 artifact 交接。在托管 Windows runner 上验证 `p7-femm-nonlinear-probe.yml` 的 FEMM 安装、注册和 provenance 文件后，再考虑迁移其他 Windows producer。三套 motulator pin 的统一由独立任务评估。
