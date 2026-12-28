# 论文输入与控制算法模型生成 / Paper-to-algorithm model

**范围：首个可执行切片，非任意论文自动理解或科学验收。** 复用现有 OEAL CLI、
原生 Python 运行时、数学参考与独立实验。PDF 提取与公式语义理解分开：
系统自动提取页文本和证据锚点，Agent 根据论文作显式结构化转录，确定性编译器
生成离散控制器模型。任何缺失、歧义、单位冲突及未支持的运算均停止而非猜测。
原生 Simulink 结构适配暂缓；既有 MATLAB/FMI 资产和后端选择契约保留。

## 1. 数据链

- **来源** `oeal.paper-source/1`：用户授权的本地 UTF-8 文本/Markdown，或通过
  已安装 Poppler `pdftotext` 提取具有文本层的 PDF。包含源文件 SHA-256、
  引用、来源类型、提取器、逐页文本与哈希。无 OCR/全文检索/网络下载。
  `paper` 指原文，`transcription` 指转录/推导；调用方声明，不验证作者身份。
- **提议** `oeal.algorithm-spec/1`：固定时钟、假设、命名输入、参数、状态、
  方程、输出、同步状态更新。方程绑定来源页、Unicode 字符起止偏移（0 起、
  左闭右开）及该文本的 UTF-8 SHA-256。原件在生成和运行时都重新核对。
- **生成** `oeal.generated-algorithm/1`：编译明确方程、按依赖关系排序并核对
  单位，输出源/模型绑定和结构描述。只接受受限标量实数算术，无任意代码
  执行、自动导入、隐式微分求解器或硬件操作。复杂 dq 运算可显式展开为实数。
  方程依赖及状态角色是后续三层视图的输入，不意味着原生图形渲染已交付。
- **执行** `oeal.algorithm-run/1`：给定输入序列，每行是一次控制器离散更新。
  所有右侧状态引用均为该拍的旧状态，更新同时提交；输出、方程和前后状态
  可从原始 CSV 追溯。没有物理被控对象、PWM 施加时刻或额外终点事件。
  不变的编译模型和输入在运行前重新验证；成果目录排他创建，不覆盖原件。
- **科学验收** 独立参考、同输入/同采样、失败案例及固定阈值单独保存。
  CLI 生成或退出 0 仅表示编译/执行成功，回执明确 `not_evaluated`。

哈希证明本次读取/生成/执行之间的内容绑定，不证明来源版权、作者身份、
公式转录忠实性、模型稳定性或实机性能。私有原件、提取全文、实验输出默认
留在调用者指定的本地目录，不提交仓库。

## 2. 最小操作

在 checkout 根目录使用已有 Python 环境，或安装 `python -m pip install -e .`。
以下样例是根据公开公式及仓内冻结复现编写的**转录**，不是原 PDF。
工作目录只生成新的本地文件；重跑需使用新输出路径。

```bash
oeal paper-ingest examples/paper/hu_dual.md --source-kind transcription \
  --citation 'Hu et al., DOI 10.1109/TTE.2025.3619989; OEAL transcription' \
  --output outputs/paper/hu-source.json
oeal generate-algorithm examples/paper/hu_dual.json \
  --source outputs/paper/hu-source.json --paper examples/paper/hu_dual.md \
  --output outputs/paper/hu-model.json
oeal run-algorithm outputs/paper/hu-model.json \
  --source outputs/paper/hu-source.json --paper examples/paper/hu_dual.md \
  --sequence examples/paper/hu_dual-inputs.json --output outputs/paper/hu-run
```

对其他论文，先由 Agent/研究者填写结构化方程；不可将 PDF 字符串直接执行。
参照 `examples/paper/` 中的声明、方程及证据锚点。现阶段只有受支持的离散
标量方程模型能够生成。下一阶段才完善论文图表/OCR 辅助、频域/连续模型、
更广泛的多速率/限幅状态、现有 FOC 植物联合仿真和三层可视化。
