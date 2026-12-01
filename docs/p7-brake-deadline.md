# 已知 88 ms 考核时刻的定时补偿实验

已知制动考核时刻为仿真时钟 88 ms。取与第 48 版相同的 3.75 ms 末段补偿时长，在 84.25 ms 施加附加电流。制动请求在 0.25 ms 生效，控制器所用延迟为 84 ms。固定增益为 65 A/(N·m·s)，限幅 ±0.0375 A，估计负载比例为 1。六组初始机械角度与负载沿用第 48 版。

六次独立的开关仿真实际运行到 88 ms。在稳定时序、已知负载给定及固定目标转矩 −120 mN·m 下比较截止瞬间。制动解除命令后的续流、转矩响应和停机状态需另行仿真。

在工程根目录执行下列命令可重做一个原生工况。例如在 5.28°、84 mN·m 下运行。换用其他工况时请指定对应的角度、负载与独立输出路径。

```bash
bash brake-horizon.sh outputs/heavy88 --initial-angle-deg 5.28 --load-nm 0.084 --end-ms 88 --observer-bias model/observer-bias.json --impulse-gain 65 --impulse-limit-a 0.0375 --impulse-load-scale 1 --impulse-enable-ms 84
```

独立分析程序 p7_brake_deadline.py 和 p7_brake_duration.py 放在同一目录。命令中 SCHEDULED_DIR 为六组原生输出或六组对应的精简证据所在目录，EVIDENCE_DIR 为时长比较中包含各工况关闭补偿参考轨迹的目录。时长分析结果文件为 analysis.json。

```bash
python3 p7_brake_deadline.py SCHEDULED_DIR --references EVIDENCE_DIR --analysis analysis.json --output scheduled.json
```

每组精简证据含完整有效协议与 horizon.json 报告，dwell.csv.gz 保存全部开关驻留端点时刻与转矩，trim.csv.gz 保存每个有效控制采样时刻与实际附加电流。程序校验成对协议与相同场表，检查电流限幅、首次实际补偿时刻、启用前两条冲量与速度轨迹的一致性，并逐个驻留区间从 0.25 至 88 ms 积分有符号转矩误差。末段 3.75 ms 同时计算瞬时转矩误差的时间 RMS。绝对误差收益等于关闭补偿时的绝对误差减去当前配置的绝对误差。

## 结果

六组均在 84.25 ms 首次施加补偿。终点绝对误差相对关闭补偿有三组下降、三组上升，末段瞬时转矩误差 RMS 有四组上升。5.28° / 84 mN·m 工况的绝对误差由 1.84831 增至 1.86135 mN·m·s。7.78° / 63 mN·m 工况的绝对误差由 1.58077 降至 1.54689 mN·m·s，末段转矩误差 RMS 下降 0.292%。3° / 75 mN·m 工况的绝对误差下降 0.04784 mN·m·s，同时末段转矩误差 RMS 上升 0.898%。在已有 96 ms 同延迟试验的标称和重载两组中，比对 0 至 88 ms 的 1761 个控制时钟采样点，角速度与冲量误差在 10⁻⁸ 容差内一致。
