# 发现候选论文并复放

同一篇论文可能出现在多个检索词、数据库或作者页面中。用 DOI 合并候选，保留每次不同的
观测及失败记录。候选始终为 `metadata_only`，复现前须另行确认授权、版本、公式与适用域。

### 离线入口

以下命令从检索记录生成队列，逐字节核对复放结果，再选择 Hu 论文。
在空的输出目录运行，之后接[论文模型契约第 2 节](paper-model-contract.md#2-最小操作)的 `generate-algorithm` 和 `run-algorithm`。
使用仓内的独立转录，原文与提取文本仍按[论文模型契约](paper-model-contract.md)处理。

```bash
oeal paper-discover --offline examples/paper/hu-discovery.json \
  examples/paper/motor-control-discovery.json --output outputs/paper/q.json
oeal paper-discover --offline outputs/paper/q.json --output outputs/paper/replay.json
cmp outputs/paper/q.json outputs/paper/replay.json
oeal paper-ingest examples/paper/hu_dual.md --source-kind transcription \
  --candidate outputs/paper/q.json 10.1109/TTE.2025.3619989 --output outputs/paper/hu-source.json
```

样例共 17 个 DOI，来源为 11 个直接查看的页面和 6 个检索索引条目。
[Hu 馆藏](https://ira.lib.polyu.edu.hk/handle/10397/116302)年份取期刊卷期。
[SimpleFOC](https://joss.theoj.org/papers/10.21105/joss.04232) 和
[gym-electric-motor](https://joss.theoj.org/papers/10.21105/joss.02498) 另有出版方列出的
软件存档 DOI。仅记录该关联，未核实存档内容、许可及版本等价性。样例不代表完整文献集。

### 检索来源与失败

[Crossref REST](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)
支持匿名检索。摘要可能受版权保护。仅查询 DOI、标题和年份，默认每个检索词取首页
20 条，上限 100 条。按[公共池限制](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/)
单进程串行请求，前一次结束后至少间隔一秒。每次最多输入 8 条检索式，相同字符串只请求一次。
首次失败即停止网络请求，保留成功结果，区分失败和未尝试。以下命令仅在需要公开检索时使用。

```bash
oeal paper-discover --crossref 'PMSM digital current control delay' \
  --crossref 'sensorless induction motor observer benchmark' --limit 10 --output outputs/paper/live.json
oeal paper-discover --offline outputs/paper/q.json outputs/paper/live.json --output outputs/paper/merged.json
```

[OpenAlex](https://openalex.org/) 元数据采用 CC0。其[接口说明](https://help.openalex.org/api/authentication/)
区分匿名查询和需要密钥的深分页，本工具仅离线导入其记录。各库元数据均不授予全文使用权。
未验证的在线来源不能以样例替代后标记为成功。没有自动下载、登录或 OCR。

### 批次与证据约定

- 离线输入为有序批次数组或已有的 `oeal.paper-queue/1`。每个批次包含 source
  （crossref、openalex、publisher 或 repository）、原始 query、公开 HTTPS url、
  status 和 records。可记录 observed_via（api、index、landing_page）及 observed_on
  （YYYY-MM-DD，在线请求使用 UTC）。离线来源和日期由调用者声明。只用公开检索词并移除敏感参数。
- ok 允许空集。error 和 skipped 的 records 必须为空，前者可附 error 原因。
  只要有失败或跳过，保存队列并返回 1，离线复放保持相同状态。无效输入中止。
  所有输出均排他创建，离线输入总计和单个输出各限 64 MiB。
- records 每项含 doi、title、year，可附独立的 software_doi。成功的 API 批次也可用
  response 代替 records，提供含 message.items 或 results 的原始 JSON 对象。
  队列只保存投影后的批次和规范 JSON 哈希。原始响应需按授权另存。观测按零基批次索引追溯。
  相同投影批次重复合并不会增加记录。查询、来源或日期不同的批次仍分别保留。
- 合并常见解析地址、doi 前缀和大小写变体。缺标题、超长引用或不支持的 DOI
  （如非 ASCII 标识符）计入 rejected_count。引用优先使用有年份的观测，同级按标题和年份升序。
  每个 DOI 在所有标题中按电机、控制、复现线索三类英文关键词各计至多一分，
  有软件 DOI 再加一分。按总分降序、DOI 升序供人工复核，分数不表示复现成功概率。
- 选择候选时根据批次重建队列并核对。引用写入 DOI 和规范 JSON 的 SHA-256
  （不含文件末尾换行）。哈希可核对内容，不能证明作者身份或本地文档与 DOI 对应。
  按[三层视图](model-view-contract.md)追溯时，从生成模型 description 查依赖结构，
  从 specification 和来源锚点查方程、参数与时钟，从同次运行的 CSV 和回执查实验。
  不为控制器回放补造植物或 PWM 时序。见 `tests/test_paper_discovery.py`
  的离线复放、错误分支及转录对照，独立复数递推对照见 `tests/test_algorithm_model.py`。

## 与固定 24 篇对账

以 [主线清单](paper-round2-20261228.md) 的 DOI 为键，分别连接两轮检索批次。
保留四个证据维度的原文、下一门槛和核查命令。以下在安装了本地项目的仓库根目录执行。

```sh
export PYTHONPATH=src:.
python -m oeal paper-discover --offline \
  examples/paper/hu-discovery.json examples/paper/motor-control-discovery.json \
  examples/paper/drive-control-discovery.json examples/paper/drive-observers-discovery.json \
  --output outputs/queue.json
python -m oeal paper-discover --offline outputs/queue.json --output outputs/replayed.json
cmp outputs/queue.json outputs/replayed.json
python -m benchmarks.paper_inventory --output outputs/catalog
python -m benchmarks.paper_inventory --doi 10.1109/TIA.2015.2495288
```

| 批次 | 去重 DOI | 与固定清单相同 | 独立新增 |
| --- | ---: | --- | ---: |
| 首批 | 17 | Hu，10.1109/TTE.2025.3619989 | 16 |
| 扩展 | 26 | Lan，10.3390/en18164306 和 He，10.3390/s26031072 | 24 |

两批间无重合。43 个检索 DOI 的 32 条记录来自落地页面，11 条来自检索索引。
扩展记录偏重 MDPI 期刊与芬兰高校。文献范围有选择偏差，不能外推覆盖率。
本轮用公开网页核对书目信息。Crossref 实时请求发生网络错误，后续检索跳过。
离线队列没有用网页记录填充 API 响应。OpenAlex 只按离线格式解析。

`inventory.csv` 有 64 行数据，`candidates.csv` 有 40 行固定清单之外的记录，
`summary.json` 保留文件与队列哈希。命令列是可执行入口，未执行也不会写入成功状态。
相同的组命令只运行一次。输出目录须为空或不存在，Wang PWM 的文件输出要求父目录存在。
没有仿真入口的条目只给查询命令。原文、训练数据、独立保留集、版本或权重未核实时，
应单独停在当前证据层。关于新增同步磁阻电机闭环和固定清单内的 Xiang 辨识部件，
见[仿真实验及独立核验](reproduce-hinkkanen.md)。实验结论不能从检索排序推断。

### 本地版本复核

`--candidate` 仅记录操作员为本地材料选择的书目信息，保留队列哈希。
确认原件、版本和使用权限仍需人工核对。未指定比对文件时，普通材料即使选错
DOI 也可能完成提取。已在两个固定验证配置中锁定字节的 Hinkkanen 和 Fang 转录，
若 DOI 冲突或被标作原文则拒绝。该检查不解析文件名、题名或参考文献来猜测身份。

若已有独立核对的标准 `oeal.paper-source/1`，可用 `--match-source` 锁定本地版本。
其 citation 应为裸 DOI（允许大小写变化）或同一队列产生的完整引用。前者允许
同一篇重新关联新检索批次，后者也锁定队列及其来源。以下复用上文的队列和已核对清单。

```sh
oeal paper-ingest examples/paper/hu_dual.md --source-kind transcription \
  --candidate outputs/paper/q.json 10.1109/TTE.2025.3619989 \
  --match-source outputs/paper/hu-source.json --output outputs/paper/hu-checked.json
cmp outputs/paper/hu-source.json outputs/paper/hu-checked.json
```

重读本地材料后比对来源类型、原始散列、提取器、逐页内容及散列。冲突时不写出新清单。
未审核的清单不能自证正确。该入口不访问外网、不授予全文使用权，也不确认模型或论文结果。

### Invalid PDF control-glyph extraction
An explicitly selected PDF that cannot pass strict `paper-ingest` due to
embedded invalid C0 glyphs can be inspected via the separate
[review-only PDF extraction audit](paper-pdf-audit.md). It never creates
an admissible source manifest or relaxes the existing confirmation gates.
