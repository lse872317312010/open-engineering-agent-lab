# 将 Hu 电流环接入公开 SPMSM_001 的磁链反馈

本实验在 Pyleecan SPMSM_001 的公开几何和已有 xFEMM 磁场表上回放 Hu 双指令、双字回算与撤回沿归零。每 50 µs 读取电流反馈，每 25 µs 更新逆变器电压。受控对象通过电机磁链和端电压共同求解下一步电流。转子由理想夹具锁住，产生的转矩由夹具承受。证据等级为 model_simulated。[交互曲线与输入](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-public-motor-field) · [前序 48 V 合成模型](https://oeal-engineering-workbench.lse87231731.chatgpt.site/t3-current-recovery)

## 几何、材料与控制输入

| 项目 | 本实验输入 |
|---|---|
| 电机 | Pyleecan SPMSM_001，12 槽 8 极，50 mm 叠长，1 mm 标称径向气隙，3 mm 表贴磁钢 |
| 场模型 | 保留公开 FEMM 模型的材料、绕组和气隙边界。819 个原生场点覆盖 0–90° 的 91 个机械角、3 档 id、3 档 iq。可查询范围 id ±0.6 A、iq ±1.5 A |
| 驱动器 | 10.8 V 刚性母线，平均 SVPWM，线性调制电压矢量上限 6.235 V。一个半拍延迟 |
| 控制器 | 额定模型 L = 1.35 mH，控制参考限幅 0.88 A，固定相电阻 0.34716 Ω（沿用 P9 的 65°C 条件）。有限元磁链随电流及机械位置变化 |
| 试验 | 机械角 7.5°、52.3°，iq 指令 ±0.25、±0.80 A。5 拍预置、40 拍脉冲、240 拍归零。各按 25 µs 和 12.5 µs 的场积分复算 |
| 验收 | 沿用 2 ms 内进入 dq 矢量 50 mA 带并持续至 12 ms，末四分之一脉冲平均 iq 的带符号交付误差 ≤10% |

保留独立的原始模型版本、文件散列和公开几何许可证。表的角度插值采用周期三次样条，电流平面采用单元内双线性插值。每个积分子步求解磁链增量等于端电压减铜阻压降的时间积分。母线保持、锁轴和绕组恒温定义了这次试验的边界。[Pyleecan 原始电机](https://github.com/Eomys/pyleecan/blob/8654bd49fc005fdb19a38b1e39cd5d06198cdac1/pyleecan/Data/Machine/SPMSM_001.json) · [场表与闭环实现](https://github.com/lse872317312010/open-engineering-agent-lab/tree/85c2322c3c9c6e2766e8f3e15cf7325fea71b1c7) · [预登记](https://github.com/lse872317312010/open-engineering-agent-lab/commit/b5899bb)

## 结果

共 24 个角度、指令和控制器组合，各用两档积分，共 48 条轨迹。24 个组合两档均通过脉冲交付与归零，细化引起的最大 dq 电流矢量差为 1.51 µA，最大转矩差为 0.566 µN·m。该值衡量时间离散误差。

| 精细积分工况 | 原始 Hu | 双字回算 | 撤回沿归零 |
|---|---:|---:|---:|
| ±0.25 A，持续入带时间 | 0.15 ms | 0.15 ms | 0.15 ms |
| ±0.80 A，持续入带时间 | 0.25 ms | 0.25 ms | 0.20 ms |
| +0.80 A，52.3°，尾段平均 iq | +0.802 A | +0.743 A | +0.743 A |

52.3°、+0.8 A 的精细归零轨迹按预登记取实际电流模最大的一步。时刻 2.275 ms，处于撤回后 25 µs，iq 为 +0.746805 A。用这一时刻的实际三相电流和几何重新运行 xFEMM，在 19,715 节点、37,930 单元的网格上得到转矩 0.388907 N·m。表插值为 0.389275 N·m，两者差 −0.368 mN·m，磁链矢量差 2.007 µWb。网页磁密图由原生 .ans 的节点磁矢势求各三角形内梯度生成，显示实际网格坐标与 |B|（T）。该原生场复核只覆盖此工作点。ZIP 内提供 .fem 输入、Lua 查询、原始日志和 .ans 场解。

## 复算

解压工作台提供的公开电机复算 ZIP。随包有固定的电机模型、控制器、场表以及运行所需的 P9 Python 源文件。以下命令用 Python 3.12 在本机运行。

```sh
python -m pip install -r requirements.txt
sha256sum -c SHA256SUMS
python replay.py check-published
OPENBLAS_NUM_THREADS=1 python replay.py run --output repeat
```

如已安装 xFEMM，可在自己的复算轨迹上重做同一处场解。

```sh
python replay.py field --results repeat --solver /path/to/femmcli --output fresh-field
```

独立验收从占空比重建实际电压，重算每一子步的法拉第平衡和磁链、转矩、气隙磁密，检查控制器、延迟与归零触发，并比较两档积分。冻结数据下最大法拉第残差为 2.42 × 10⁻¹⁴ Wb。NPZ 同时含两种时钟，20/23 个控制/电压通道按保持段排列，8 个场通道含初始端点和每个场积分子步的端点。下一步是在该公开电机上引入转子运动与负载，并接入已有开关桥和热反馈。

## 从波形选定另一个原生场点

在网页选择机械角、电流指令、控制器和积分档，移动游标，导出所选端点的角度和实际 dq 电流 JSON，并下载同页的 point.py。将二者放入已解压的公开电机复算包。也可给脚本传 --kit 指定该目录。独立运行后把 field-point.json 载回网页，可再选择对应的 trial.ans 检查文件 SHA-256。匹配当前样本后会显示原生与场表的转矩及磁链偏差。

```sh
python point.py selected-field.json --solver /path/to/femmcli --output my-field
python point.py selected-field.json --check --output my-field
```
