"""Presentation labels for existing ledger projections. No controller runs here."""
from pathlib import Path

MAIN = "1bf3f1ea079cbd3205aa1226185ae7b1dc85e54f"
REPO = "https://github.com/lse872317312010/open-engineering-agent-lab"
HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
PAPERS = {
    "zhang": dict(
        title="Zhang · IP 与 IPF", name="双惯量速度控制", doi="10.3390/machines13070573",
        url="https://www.mdpi.com/2075-1702/13/7/573", first="equal_ipf",
        path="result.json", channel="load_speed_rad_s", reference="reference_rad_s",
        question="一阶惯性环节改变了两侧速度响应吗？",
        description="同一双惯量机构，切换 IP 或 IPF。电流环使用母线电压的径向限幅，"
                    "逆变器把上一拍的静止坐标电压施加到关节。",
        source="式 1、13–16、28–36，图 13 和表 6。取未舍入惯量比及式 30 的 Kp，"
               "不使用表 3 有冲突的 0.521。ζ₁ 取第 5 节算例的 0.95。",
        assumptions="初始运动、电流、控制记忆和延迟均为零，温度 25 °C。"
                    "磁阻传感器用无量化角度的一拍差分近似。电气参数、电流环、延迟和"
                    "0.315 N·m 反向阶跃均为合成设置。未识别实机载荷幅值和阻尼。",
        clock="速度环与电流 PI 同为 50 µs，积分 5 µs，电压延迟一拍。"
              "0.3 s 加负载，0.6 s 末行保留末条命令，不再下发。",
        criterion="两侧速度在最后 50 ms 内始终处于目标值 ±5% 范围。"
                  "启动与加载时间按各自时间窗最后一次越界后首个采样点计算。",
        caveat="实机图 14–19 与表 7 没有提供同源的完整电流回路、时钟和载荷记录。"
               "此处不对照这些硬件曲线。表 3 冲突及理想转矩对照见独立复核包。",
        metric_order=["last_50ms_max_abs_rad_s", "both_initial_return_s",
                      "both_load_return_s", "final_load_rad_s"],
        focus=["load_speed_rad_s", "motor_speed_rad_s", "measured_rad_s", "torque_request_nm",
               "iq_request_a", "iq_reference_a", "iq_a", "voltage_limited"],
    ),
    "liu": dict(
        title="Liu · 连续扭转控制", name="位置环与扰动观测器", doi="10.3390/en17122974",
        url="https://www.mdpi.com/1996-1073/17/12/2974", first="nominal_modified",
        path="liu/result.json", channel="position_error_rad", reference="ref_rad",
        question="给定运动加快或负载升高时，位置误差能恢复吗？",
        description="在同一 PMSM 和电流 PI 上比较基础 CTA、标准观测器与改进观测器。"
                    "图中同时保留电流请求、限幅结果、实际电流以及平均 SVPWM 占空比。",
        source="第 2 节、式 8、10–13 与表 3。式 8 的电流项采用实际 iq。"
               "基础 CTA 旁路观测器，原始占位零不作为观测值绘图。",
        assumptions="从静止开始，20 ms 起作 0.08 rad 半余弦运动，160 ms 加载。"
                    "电流指令上限 4 A，母线 300 V。一拍差分测速，静止坐标电压同拍生效。",
        clock="控制周期 50 µs，积分 5 µs。350 ms 包含 7,000 拍。最后控制时刻为"
              " 349.95 ms，终态在结果记录的 endpoint 中另列。",
        criterion="最后 20 ms 含终态，位置误差保持在 ±0.1° 内算恢复。限幅后恢复单列。"
                  "比较峰值与收敛用相同运动及负载时序。",
        caveat="这些合成工况有自己的时钟、限流和轨迹。论文 5 µs 长历史及原图读数"
               "另外保存。式 10 的充分条件与表中增益存在冲突，运行不能证明稳定性。",
        metric_order=["peak_abs_tracking_deg", "post_load_peak_deg", "tail_max_abs_error_deg",
                      "final_error_deg"],
        focus=["position_error_rad", "angle_rad", "measured_speed_rad_s", "rho_hat_rad_s2",
               "iq_ref_a", "iq_limited_a", "iq_a", "voltage_limited"],
    ),
    "wang": dict(
        title="Wang · 关节 ADRC", name="双编码器与扩张状态观测器",
        doi="10.3390/app15105476", url="https://www.mdpi.com/2076-3417/15/10/5476",
        first="compatible_100", path="wang/result.json", channel="motor_actual_rad_s",
        reference="ref_rad_s", question="速度跟踪改善时，双编码器角度残差也会减小吗？",
        description="选择同转速下的 PI 基准、不同扰动输入和创新符号。"
                    "速度用 rad/s，折算到电机侧的角度残差用 rad，两者分别报告。",
        source="式 14–17、27–29、35、图 6 和表 1。减速比为 81。图 6 反号支路、"
               "式 28 以 z₃ 替代未知项的支路和修改补偿符号的支路明确分开。",
        assumptions="两路均假设为 20 位。力到加速度的系数、TD 和调节器整定取自"
                    "合成研究。40 µs 通信延迟后在下一电流拍读取。真实内环用原生状态。",
        clock="传感器与外环 1 ms，首读 50 µs。内环 50 µs，关节积分 5 µs。"
              "5 ms 指令于 5.05 ms 读取，滤波参考于 6.05 ms 首次变化。"
              "图 6 反号支路末次读取在 44.05 ms，执行该电流拍后在 44.10 ms 停止。",
        criterion="速度均方根误差相对 TD 滤波参考，另列真实角度残差。"
                  "同时显示参考限幅和观测器保护。提前终止只和同长度的 PI 前缀比较。",
        caveat="物理力矩映射、跟踪微分器、真实编码器串行顺序、作者整定及六轴轨迹"
               "尚缺。速度跟踪和振动抑制是不同指标，不能用这里的结果验收论文。",
        metric_order=["rms_ref_speed_error_rad_s", "rms_true_e_rad",
                      "peak_abs_feedback_error_rad_s",
                      "end_time_s"],
        focus=["motor_actual_rad_s", "ref_rad_s", "z2_rad_s", "residual_rad", "requested_nm",
               "accepted_nm", "iq_a", "voltage_limited"],
    ),
    "kahsay": dict(
        title="Kahsay · 双惯量 DOB", name="轴转矩估计与速度控制", doi="10.3390/en18081914",
        url="https://www.mdpi.com/1996-1073/18/8/1914", first="nominal", path="result.json",
        channel="load_speed_rad_s", reference="reference_rad_s",
        question="负载速度恢复时，估计的轴转矩是否可信？",
        description="同组 f7 增益下比较 DOB 与直接状态反馈。轴转矩与变化率分别反馈。"
                    "速度环误差为指令减电机速度，末段速度指标取负载侧。"
                    "图 4 接线用作反例。",
        source="式 1、6–8、图 3–4 与表 5。条件分支采用相关论文的 a=1、p=90 s⁻¹。"
               "取 100 rad/s 和 1 N·m 为合成基值，保留双惯量时间常数。",
        assumptions="按假设给定 0.20 s 一阶指令或裸阶跃。其数值受图 9b 读图启发，"
                    "不能用该图验证。1.5 s 加 0.65 N·m。电流 PI、电机、电压和限流均为合成。",
        clock="速度与 DOB 每 0.5 ms 更新，内环 50 µs，电压延迟一拍。主积分 50 µs。"
              "标称和过载另以 5 µs 复算。页面显示外环各拍，完整电流拍存入 NPZ。"
              "vd、vq 是新命令，αβ 来自上一个 50 µs 电流拍。"
              "末行保留上次命令，计数只用 60,000 个有效电流拍。",
        criterion="分别比较最后 200 ms 负载速度和轴转矩估计的平均绝对误差。"
                  "标称窗口门槛为 1 rad/s 与 0.02 N·m，另列限幅恢复、转矩或电压不足、估计偏差。",
        caveat="论文实验为双直流电机。这里的 PMSM 是合成驱动。原始指令、完整观测器接线、"
               "参数精度和优化历史仍缺。没有重跑作者优化。"
               "同一指令下的状态反馈是模拟基准，不能替代真机数据。",
        metric_order=["last_200ms_load_speed_mae_rad_s", "last_200ms_shaft_mae_nm",
                      "load_speed_final_rad_s", "final_est_shaft_nm"],
        focus=["load_speed_rad_s", "motor_speed_rad_s", "shaft_nm", "est_shaft_nm",
               "torque_request_nm", "iq_request_a", "iq_reference_a", "iq_a"],
    ),
}

METRICS = {
    "last_50ms_max_abs_rad_s": ["末段速度误差峰值", "rad/s"],
    "both_initial_return_s": ["启动后进入 5% 带", "s"],
    "both_load_return_s": ["加载后恢复", "s"],
    "final_load_rad_s": ["末端负载速度", "rad/s"],
    "peak_abs_tracking_deg": ["位置误差峰值", "°"],
    "post_load_peak_deg": ["加载后位置误差峰值", "°"],
    "tail_max_abs_error_deg": ["末段误差峰值", "°"],
    "final_error_deg": ["终态位置误差", "°"],
    "rms_ref_speed_error_rad_s": ["速度跟踪均方根", "rad/s"],
    "rms_true_e_rad": ["真实角度残差均方根", "rad"],
    "peak_abs_feedback_error_rad_s": ["测速误差峰值", "rad/s"],
    "end_time_s": ["终止时间", "s"],
    "last_200ms_load_speed_mae_rad_s": ["末段负载速度误差", "rad/s"],
    "last_200ms_shaft_mae_nm": ["末段轴转矩误差", "N·m"],
    "load_speed_final_rad_s": ["末端负载速度", "rad/s"],
    "final_est_shaft_nm": ["末端反馈轴转矩", "N·m"],
    "current_limited_ticks": ["电流指令限幅", "50 µs 内环拍"],
    "voltage_limited_ticks": ["电压限幅", "50 µs 内环拍"],
}

LABELS = {
    "zhang": {
        "equal": "等惯量", "medium": "惯量比 0.73", "light": "惯量比 0.56",
        "current": "限流 0.75 A", "undervoltage": "欠压 12 V", "high_speed": "指令 200 rad/s"},
    "liu": {"nominal": "常规运动", "rapid": "快速运动", "overload": "过载"},
    "wang": {"pi": "PI", "compatible": "改补偿符号", "printed": "未知项用 z₃",
             "oracle": "未知项已知", "feed": "输入振动项", "fig6": "图 6 反号"},
    "kahsay": {"nominal": "标称", "clipped": "限流 3 A", "overload": "过载",
               "step": "阶跃", "low_bus": "欠压", "two_x": "两倍惯量",
               "three_x": "三倍惯量", "drawn": "图 4 接线"},
}

STATUS = {
    "within_5pct_last_50ms": ["ok", "末段在 5% 带内"],
    "tracking_failure": ["bad", "末段失跟"],
    "recovered_after_clipping": ["warn", "限幅后恢复"],
    "torque_shortfall": ["bad", "转矩不足"],
    "voltage_shortfall": ["bad", "电压不足"],
    "observer_bias": ["bad", "估计偏差"],
    "nominal": ["ok", "正常运行"],
    "saturated": ["warn", "触发限幅"],
    "observer_guard": ["bad", "观测保护停止"],
}


def case_label(name, key, info):
    labels = LABELS[name]
    if name == "wang":
        law, rpm = key.rsplit("_", 1)
        return labels[law]+" · "+rpm+" rpm"
    if name == "liu":
        law = {"cta": "CTA", "standard": "标准观测器", "modified": "改进观测器"}
        return labels[info["case"]]+" · "+law[info["controller"]]
    if name == "zhang":
        return labels[info["plant"]]+" · "+info["controller"].upper()
    condition = "nominal" if key == "direct" else key.removesuffix("_direct")
    direct = key == "direct" or key.endswith("_direct")
    return labels[condition]+(" · 状态反馈" if direct else " · DOB")


def pair_key(name, key, info):
    if name == "zhang":
        return info["plant"]+("_ip" if info["controller"] == "ipf" else "_ipf")
    if name == "liu":
        return info["case"]+("_cta" if info["controller"] != "cta" else "_modified")
    if name == "wang":
        return ("compatible_" if info["law"] == "pi" else "pi_")+str(info["rpm"])
    if key == "direct":
        return "nominal"
    if key in ("nominal", "drawn"):
        return "direct"
    return key.removesuffix("_direct") if key.endswith("_direct") else key+"_direct"
