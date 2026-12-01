# 2.2 kW 内置式永磁同步电机 · Fig. 4 复算

复算对象为 Tiitinen 等人的 *Stable and Passive Observer-Based V/Hz Control for Synchronous Motors*。论文 Fig. 4(a) 为台架对应工况的仿真，Fig. 4(b) 为台架测量和观测器输出。目标为核对算法、参数与图中响应。两幅面板的速度与速度给定量化对照见 figure4.json。[论文作者稿](https://acris.aalto.fi/ws/portalfiles/portal/93752434/sm_obs_vhz.pdf) · [DOI](https://doi.org/10.1109/ECCE50734.2022.9947858)

## 实验配置

三种配置使用同一刚性轴机械模型及线性、无饱和的 IPMSM 模型。极对数 3，定子电阻 3.6 Ω，dq 电感分别为 36 与 51 mH，总惯量 0.015 kg·m²。转速基准为 1500 r/min，线电压额定值 370 V，额定相电流有效值 4.3 A。转矩基准为 17.54329 N·m，14 N·m 额定负载约为 0.80 pu。负载于 1 s 时加载、7 s 时卸载；机械速度指令按 0、正额定、负额定、0 的次序变化。三种配置均采用作者示例的固定 540 V 直流母线、开关周期平均逆变器、250 µs 采样和单采样计算延迟。论文报告实验逆变器开关频率为 4 kHz，并采用电流前馈补偿逆变器非线性。台架测得的母线、开关纹波和机械扰动时序尚未作为本次仿真输入。[官方算例](https://github.com/Aalto-Electric-Drives/motulator/blob/8734bea080dc7c62d79212d7178fcaf582e0fa8a/examples/drive/obs_vhz/plot_obs_vhz_ctrl_pmsm_2kw.py)

| 输入 | stock 作者示例默认 | gains 只改两项增益 | paper 按 Fig. 4 文字与表 I 配置 |
|---|---:|---:|---:|
| 转矩反馈增益 kω / (N·m·s)⁻¹ | 6.538424 | 3 | 3 |
| 观测器高频阻尼系数 ζ∞ | 0.2 | 0.7 | 0.7 |
| 模型与控制器的 ψf / Wb | 0.545 | 0.545 | 0.55 |
| 定子磁链给定 | 作者的 MTPA 及电压限制 | 同 stock | 恒定 1 pu = 0.641084 Wb |

作者配置由 ατ = 2π·50 与空载转矩对负载角的斜率计算反馈增益。论文规定 kω = 3，Fig. 4 的 IPMSM 使用 ζ∞ = 0.7。论文对另一台 6.7 kW 同步磁阻电机的台架实验使用 0.2。paper 配置令式 (4) 的磁链参考为常数，式 (5) 使用未经附加 MTPV 限幅的滤波估计转矩。PWM 仍限制输出可实现电压。工程只在此单一 8 s 算例内比较这些配置。[控制器源码](https://github.com/Aalto-Electric-Drives/motulator/blob/8734bea080dc7c62d79212d7178fcaf582e0fa8a/motulator/drive/control/sm/_obs_vhz.py)

## 输出与量纲

trace.csv 从 0 至 8 s，每 1 ms 输出一行。连续状态取各自时刻的插值，采样控制器数据读取同一采样时钟，8 s 时沿用末次给定。i_x_pu 与 i_y_pu 是控制器同步坐标系中的电流；id_pu 与 iq_pu 是转子坐标系电流。tau_em_pu 是模型的电磁转矩，tau_est_pu 是观测器估算。delta_act_deg 是实际定子磁链相对转子 d 轴的角度；delta_deg 是控制坐标系相对转子 d 轴的角度。flux_pu 是原模型的定子磁链幅值。每列以包内基值换算。

在这组 1 ms 数据上，三种配置相对速度指令的 RMS 误差依次为 0.034467、0.017185 和 0.016967 pu。作者参数的磁链给定范围为 0.85012 至 0.94087 pu，仅修正增益后仍为 0.85012 至 0.94084 pu。gains 与 paper 的速度曲线 RMSE 为 0.000421 pu，而控制坐标系 x 轴电流曲线 RMSE 为 0.26759 pu。跨配置曲线差值以同一网格直接相减；论文原图的独立比较由 p9_score_fig4.py 计算。

## Fig. 4 独立速度比较

将 paper 配置的实际速度与原图的速度曲线按 10 ms 间隔对齐。相对仿真面板的速度 RMS 差约 3.625 r/min，相对台架面板的速度 RMS 差约 9.65 r/min。两幅面板的给定曲线本身相对配置给定也分别出现约 2.13、12.91 r/min RMS 差值。仿真图和台架图的速度曲线半线宽分别折合约 27.1 和 26.0 r/min。线宽、图中简化及给定轨迹差异均影响解释。图中速度比较不能替代逐点原始台架数据比较。

## 本地复算

使用 Python 3.12，解压实验包并切换到其根目录。实验包收录固定版本的 MIT 许可上游 Python 源文件、原示例、原文仿真与台架两幅面板的曲线摘录及分析脚本。运行前核对固定版本的 48 个 Python 文件合成摘要。可通过论文 DOI 或与目录中指纹一致的本地论文 PDF 选择本算例；不需要在运行期间联网读取论文。

```bash
python -m pip install -r requirements.txt
python p9_run_paper.py 10.1109/ECCE50734.2022.9947858 --output repeat
```

repeat 目录包含三套完整轨迹、逐配置指标、preflight.json、原图两幅面板的实际速度与给定速度比较 figure4.json 和记录来源及 SHA-256 的 run.json。使用新的输出目录可保留已有结果。仅在需要重新从作者稿抽取矢量图时安装 PyMuPDF，并运行 p9_figure4_reference.py；PDF 取自上方作者稿链接。图中曲线的摘录精度受绘图线宽、坐标轴分辨率及曲线重叠限制。

新论文可在本地用 `python -m pip install PyMuPDF==1.26.6` 安装读图依赖，再用 `python p9_prepare_paper.py input.pdf --output draft.json` 生成可编辑规格。草稿保存图、表和算法的页码，以及待核实的方程、参数、参考和评价字段。
