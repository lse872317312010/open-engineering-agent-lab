# 结壳响应的工具取舍

需求是从公开阻抗图约束端口，识别已有整桥总功率传递到单器件时的未知量。领域代码仅做稀疏读值、单位换算、既有接口适配、生成试验输入和独立验收。当前 Linux 环境没有 MATLAB 程序，未调用需授权的闭源后端。

|来源|采用范围|许可证与限制|
|---|---|---|
|[TI CSD17313Q2](https://www.ti.com/product/CSD17313Q2)，SLPS260E 第 3、4 页|取公开设计热阻与图 1 的稀疏坐标，对 RGB 与原 PDF 做 SHA-256 检查|TI 文档保留原权利，不再分发 PDF、图片或器件模型。归一化图与设计最大值不能代替实测板温、器差或开关能量|
|[pypdf 7.3.1](https://pypi.org/project/pypdf/7.3.1/)|PdfReader.get_object 和 get_data 读取无损 RGB。实际读取 1812 × 881 × 3 字节并复核散列，包内已有稀疏数据时无需 PDF|BSD-3-Clause，原发布包 licenses/LICENSE 的 SHA-256 为 a97ac230e5f33ef10a5367a850eb01f91f1a0b064e34742c7794d2294557f524|
|[NumPy 2.2.6](https://github.com/numpy/numpy/tree/v2.2.6)、[SciPy 1.15.3](https://github.com/scipy/scipy/tree/v1.15.3)|受约束线性拟合、离散零阶保持滤波、步响应差分卷积。按热网络解析极限和六通道叠加检查|BSD-3-Clause 及各分发包随附声明，见 [SciPy 许可证](../licenses/SciPy-1.15.3.txt)。没有另行实现优化器或数值积分器|
|[ngspice](https://ngspice.sourceforge.io/) 41，[conda-forge Linux x86-64](https://conda.anaconda.org/conda-forge/linux-64/ngspice-exe-41-hb224a76_0.conda)|-n -b 启动，仅用内置 R、C、I 和 PWL 产生热电类比。两档步长独立检查解析叠加和实轨迹。不会执行外部网表或用户初始化脚本|主体 Modified BSD，另有例外。解包同时保留上游 info/licenses/COPYING，SHA-256 为 df9e98a686fad462feeff23d780d733bce3d615e351938ac86ef8119d707da20。包和程序散列固定在契约。不再分发二进制文件|

电路试验只对同一组热参数做跨计算方法核验。第一次取用完整 conda 目录的 spinit 包含未重定位扩展路径，输出被拒绝。已对固定 SHA 的 CLI 单独提供最小初始化文件并比对原始瞬态。没有通过忽略警告、切换工具或修改厂商资料来补全结果。使用该 CLI 并不意味着它能加载任意 PSpice 器件库。

[实验目录](../../experiments/hu_junction/README.md)保存预先登记的 99 个目标、14 个读取例外、各档电路文件、原始输出、时序边界和来源记录。每项后续改变须另行登记与复核。
