# 在本机重求 SPMSM_001 的开路磁场

解压 hu-period-work.zip 到新目录。以下命令从解压根目录执行。在工程仓库中也可从仓库根目录执行，输入文件改用 experiments/hu_period_work/request.json。

## 先看模型

直接打开 experiments/hu_period_work/workbench.html 即可离线看三套网格的结构、转矩、能量和磁场缩略图。推荐使用支持 DecompressionStream 的现代浏览器。复算需要 Python 3.12。以下按 Linux、Bash 和 Git 编写。

```sh
sha256sum -c SHA256SUMS
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r benchmarks/hu_recovery/requirements.txt
src=experiments/hu_period_work
python "$src/inventory_model.py" models
```

校验和是分发包原始文件的清单。请在改动 request.json 之前检查。models/grid0.fem、grid1.fem、grid2.fem 可用 FEMM 兼容工具打开。models/inputs.json 给出几何、节点、材料、绕组和网格。扫描器每次读取包内锁定的模板，修改导出的 FEM 不会改变求解输入。

## 准备 xFEMM 命令行

已有合适的 femmcli 可直接设置 `exe=/绝对路径/femmcli`。否则先安装 C 和 C++ 编译器、make 与 Git。下列命令明确联网获取两个固定版本，在新目录构建，不做全局安装。

```sh
python -m pip install cmake==3.31.6
python "$src/build_solver.py" native --download --jobs 2
exe="$PWD/native/xfemm/cfemm/bin/femmcli"
cat native/build.json
```

离线已有 Git 仓库时，用 `--sources /path/to/checkouts` 替换 `--download`，其中要有 xfemm 和 tangle 两个子目录及指定提交。登记版使用 GNU C++ 14.2 和 CMake 3.31.6。相同源码在不同平台上可能生成不同文件。检查 build.json 的 identical 和 solver_sha256。

## 跑第一段 31 个角度

保持上面设置的 src 和 exe。使用空闲目录名 trial。若二进制散列不同，普通命令会在计算前停止。核对来源后，可在命令末尾加 `--other-build`，日志和页面会保留实际构建的散列。

```sh
python "$src/run_case.py" trial --solver "$exe" --input request.json --jobs 2
(cd trial && sha256sum -c SHA256SUMS)
```

打开 trial/report.html 查看自己的曲线。选「磁场探针」看已保留的角度。也可在工作台「本机复算」载入 trial/period-view.json。仅在当前浏览器内解析。局部角段只报告区间功和沿途缺口，不给整周期通过结论。

| 文件 | 内容 |
|---|---|
| trial/request.json | 本次实际参数 |
| trial/raw/manifest.json | 角点顺序、输入与输出散列、求解器身份 |
| trial/raw/grid0.zip 等 | 每个角点的 FEM、Lua 及原生日志 |
| trial/raw/answers/*.ans.gz | 可重开的场解。默认仅留选区内实际求到的 0°、7.5°、90° |
| trial/raw/curves.csv | SI 量、机械角、积分功、虚功和缺口 |
| trial/raw/report.json | 程序复核的汇总与判定 |
| trial/SHA256SUMS | 本地六个主要交付文件的检错清单 |

要在任一角度探测磁场，首次运行加 `--keep-all-answers`。先检查磁盘空间。报告内嵌最多三份场解，优先放入上述锚点，其他解从 answers 选入。中断后用相同目录、输入、构建和保留选项加 `--resume`。已完成的点会重查散列。换参数请新建任务。失败日志如有保存在 trial/raw/failures。不要删改失败记录来绕过检查。

## 设计自己的角区间

在「本机复算」下载新的参数文件，例如保存为 sweep.json。三档模板分别为 grid 0、1、2。start_deg 与 end_deg 是相对机械角，在 0° 到 90° 内取 0.25° 的整数倍。step_deg 取 0.25、0.5 或 1，终点大于起点，区间包含整数个步长。附加字段或超范围输入将被拒绝。

```sh
python "$src/run_case.py" sweep --solver "$exe" --input sweep.json --jobs 2
```

「查看登记场点」只从内置的原始求解记录中选点。只有上述本机命令会调用 xFEMM。本实验固定 12 槽 8 极、50 mm 叠长、零相电流和永磁体。修改几何、材料、励磁或控制器应另行建模并验证。

## 比较原始解

复算自选角度无需下载登记批次。若需逐点核对历史证据，可在同一环境中运行以下命令。第一条只补齐分发包缺少的已登记文件，联网读取固定 Git 提交。已有完整 evidence 目录时，可改用 `--source /path/to/evidence`。

```sh
python "$src/restore_evidence.py" --download
python "$src/verify_period.py"
python "$src/offline_fields.py" complete.html
python "$src/compare_backend.py" trial/raw --input request.json --solver "$exe" --save comparison.json
```

生成的 complete.html 内嵌全部九份 ANS。即使断网，也可以切换三档网格与三个保留角度、探测单元、导出图表和保存原生解。

compare_backend 会重开 9 份历史场解，并对比 trial 的每个自选点，分别报告答案文件是否逐字节一致和 SI 差值。判断公差与适用边界见 experiments/hu_period_work/README.md。请保留未通过的项目。软件仅供离线仿真，不连接驱动器。
