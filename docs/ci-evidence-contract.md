# CI 证据清单契约

每个接入流水线的 producer 在上传目录根部生成 UTF-8 的 `manifest.json`。仓库是公开的，所有 Actions artifact 和 Release 附件都视为公开资料。上传前只纳入可公开的输入、结果和日志，排除凭据、私有数据及其派生内容。

清单中的每个 JSON 对象都要求键名唯一。验收器先解码 Unicode 转义，
再检查同一层级有无重复键，即使两个值相同也拒绝。不同对象允许使用同名字段。
生成时可多次传入 `--upstream 名称=版本`，每个名称只能出现一次。
重复名称会在写入清单之前失败，调用方必须检查退出码。旧清单仍可保留供诊断。

| 字段 | 含义 |
| --- | --- |
| `schema` | 固定为 `oeal-evidence-v1` |
| `phase` | 小写、以连字符分隔的证据阶段名，如 `p8-external-fit` |
| `git_sha` | producer 执行的仓库提交，40 位小写十六进制 |
| `workflow_run` | 整数 `id` 和 `attempt`，对应 GitHub run ID 和 run attempt |
| `runner` | `os`、`arch`、`image`、`image_version`。镜像值取自 `ImageOS` 和 `ImageVersion`，不可用时为 `null` |
| `python` | 实际运行的 Python 版本 |
| `lockfile_sha256` | 随 artifact 提供的依赖锁文件的 SHA-256。无锁文件时为 `null` |
| `upstream` | 上游提交或发行版本，包含 `motulator`、`motulator_gradnet`、`menagerie`，可扩展。未参与或无法确认的项填 `null` |
| `seed` | 已知的随机种子整数，无随机性或种子未知时为 `null`。种子来源写入 producer 摘要 |
| `inputs` | 本 artifact 保留供校验的输入，每项为 `{path, sha256}` |
| `outputs` | artifact 内除根清单外的完整文件清单，每项为 `{path, sha256}`，包括随包留存的输入 |
| `evidence_tier` | 阶段声明的证据等级。P8 试点使用 `smoke` |
| `created_at_utc` | 生成时间，ISO 8601 UTC 并以 `Z` 结尾 |

路径相对于 artifact 根目录，统一使用 `/`。清单校验逐文件重算 64 位小写十六进制 SHA-256，并拒绝多余文件、缺失文件、重复路径和内容变更。扫描时会忽略文件名恰为 `.gitkeep` 的普通占位文件。上传 artifact 时应排除这些占位文件，其他隐藏路径和符号链接仍会被拒绝。

新生成器同时写入原有的 `source_commit` 和 `artifacts` 字段，分别对应 `git_sha` 和从路径映射到摘要的字典。已有 producer 可以继续使用 `benchmarks/evidence_manifest.py`，接入组装层时生成带 schema 的清单。

## 后续 P8 接入候选（尚未在当前主线实现）

以下是 #100 历史候选方案，不是本次独立清单工具验收状态。

P8 固定的 GradNet 提交在训练函数内部设定种子 42，摘要记录 `seed_source: "upstream_default"`、`upstream_seed: 42` 和提交 SHA。支持 `seed` 关键字的版本会收到显式的 42。无法确认上游提交及默认种子的本地安装会在摘要中保留空值。P8 的 `versions.txt` 记录安装结果，`lockfile_sha256` 为 `null`。

安装版本只采用 pip `direct_url.json` 中安装时记录的 Git `vcs_info.commit_id`。
普通 `file://` 目录安装没有该字段时，`upstream_commit` 保持 `null`；源 checkout 的当前
HEAD 可能已在安装后变化，不能冒充已安装包的版本。P8 producer 通过固定 Git 提交安装
GradNet，并继续与独立 checkout 的数据来源提交比较。此记录是安装来源，不代替安装后
文件完整性或可编辑安装工作树的独立校验。
