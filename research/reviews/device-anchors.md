# 单管测试的来源、版本与迁移边界

本项目的 SPMSM_001 闭环沿用既有的电压、控制和损耗假设。前一次[结壳热响应研究](../../experiments/hu_junction/README.md)发现 P6 估计的整桥损耗能量中超过 99.75% 由一个未校准开关系数决定。本次检查单管公开模型能否提供独立的数值约束。实际执行只需 Python 与指定的电路程序。在当前 Linux 环境未发现有许可可调用的 MATLAB、PSpice 或 Simulink。没有编写新的器件方程、求解器、控制器或逆变器非线性。

|来源|复用方法与限制|
|---|---|
|TI [CSD17313Q2](https://www.ti.com/product/CSD17313Q2) 的 [SLPS260E](https://www.ti.com/lit/ds/symlink/csd17313q2.pdf) 第 3 页与 [SLLM105B](https://www.ti.com/lit/zip/SLLM105)|取表 5.1 的条件与典型值，在本机临时目录评估 TI 的瞬态 PSpice 子电路，端序 D G S。原库标注 2010-12-08 v1.7.5，引用较早的 SLPS260B。旧版镜像只用于版本核对，其文本层把阈值的微安标签识别有误。最终数值均以 E 版为准。原厂保留权利，使用前核对 TI 条款。未分发库、系数表、PDF、截图、二进制、OLB、临时翻译或模型打印内容。|
|TI [SSZTCH1](https://www.ti.com/lit/pdf/ssztch1) 图 2|开关时间的 10% 和 90% 定义。板级寄生、电流路径和驱动强度会改变测试，手册没有披露足够细节以复原原台架。|
|[ngspice 41](https://ngspice.sourceforge.io/) [Linux x86-64 包](https://conda.anaconda.org/conda-forge/linux-64/ngspice-exe-41-hb224a76_0.conda)|沿用上一实验的 [backend.py](../../experiments/hu_junction/backend.py) 与 SHA-256 白名单。Modified BSD 为主，随包保留完整 info/licenses/COPYING，指纹 df9e98a686fad462feeff23d780d733bce3d615e351938ac86ef8119d707da20。只允许固定初始化和本实验生成的电路。临时翻译只补四个参数赋值符号。命令行 `-n -b`，以 `ngbehavior=ps` 读取 include，逐次核对 BSIM3v32 3.2、告警、完成标志、原始通道与步长。|
|[ngspice 手册](https://ngspice.sourceforge.io/docs/ngspice-manual.pdf) 的 MOSFET 和 PSpice compatibility 小节及 [SIMetrix 9.1 BSIM3 说明](https://help.simetrix.co.uk/9.1/simetrix/simulator_reference/topics/analogdevicereference_bsim3mosfets.htm)|对照 PSpice LEVEL 7 与 Berkeley LEVEL 8 的命名。实际求解器在 ps 模式下自行转换级别。不得再手工改编号。兼容性文件只说明语法，无法证明与厂商平台数值等价。|
|[NumPy 2.2.6](https://github.com/numpy/numpy/tree/v2.2.6) 与 [SciPy 1.15.3](https://github.com/scipy/scipy/tree/v1.15.3)|BSD-3-Clause 及各分发包附带声明。读写原始数组、线性过阈、边界插值、梯形面积和分段线性样条积分。后两者交叉检查同一组采样，不构成独立器件模型。|

[预登记协议](../../experiments/hu_fet/contract.json)固定了厂商资料和求解器散列。只有受信任的压缩包与成员才进入 ngspice。普通复核不需联网，不读取用户网表。外部 CSV 仅在本机按同一试验定义读取。模型限制与公开时间不匹配均是转用的否决条件。下一次可采用独立可追溯、同一器件和亚安培工作区的换流波形，先对齐测量端口、负载、温度、驱动阻抗及电压条件，再判断是否允许约束桥级损耗。在此之前保留 P6 的原参数与不确定性。
