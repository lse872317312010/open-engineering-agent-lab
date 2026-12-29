"""Native model-view primitives. No signals are inferred from plots."""

from drive import COLUMNS, DT, KS, ZETA, H, require

from benchmarks.track_e import zhang
from oeal.model_view import _node, _param

SOURCE = "benchmarks/track_e/swarm/zhang/closed/drive.py:run"
JOINT = "src/oeal/multiphysics.py:"
PI = "src/oeal/current_control.py:current_control_step"

PORTS = "time_s reference_rad_s paper_tl_nm load_nm enabled"
MACHINE = "id_a iq_a electromagnetic_nm"
MECHANICS = "motor_angle_rad motor_speed_rad_s load_angle_rad load_speed_rad_s shaft_torque_nm"
THERMAL = "winding_c case_c board_c copper_w board_loss_w tripped"
READ = "measured_rad_s"
SPEED = "integral_nm command_nm"
REQUEST = "torque_request_nm iq_request_a"
CLIP = "iq_reference_a current_limited"
FF = "feedforward_d_v feedforward_q_v"
CURRENT = "integral_d_v integral_q_v vd_v vq_v voltage_limited"
TRANSFORM = "command_alpha_v command_beta_v"
APPLIED = "held_alpha_v held_beta_v"
INVERTER = "voltage_abs_v bus_v applied_d_v applied_q_v"

TIMING = {
    "row": "k h, k=0..12000, h=50 us. Step is right continuous. Stop at 0.6 s.",
    "state": "At k h, after preceding integration. Motor cycle is unwrapped.",
    "memory": "Pre-update controller state at k h. Terminal state retained.",
    "command": "Dispatched at k h for k<N. Endpoint repeats the preceding command (enabled=0).",
    "voltage": "Actual at k h from held αβ and current angle. Re-evaluated inside RK4.",
    "held": "Applied on [k h,(k+1)h), previous command. Pending at endpoint, never applied.",
    "reading": "Current minus previous angle, divided by h. Angle before zero is zero.",
}


def graph():
    nodes, owners, epochs = [], {}, {}

    def add(key, parent, label, source, formula, cols, epoch, *params):
        nodes.append(_node(key, parent, label, source, formula, list(params), []))
        for name in cols.split():
            require(name not in owners and name in COLUMNS, "duplicate or unknown column")
            owners[name] = key
            epochs[name] = epoch

    add("io", None, "参考与负载", SOURCE, "OEAL load = −TL", PORTS, "row")
    add("joint", None, "柔性轴与双惯量", JOINT+"joint_rhs",
        "Ts=Ks(θm−θL), Jm ωm′=Te−Ts, JL ωL′=Ts−load", MECHANICS, "state",
        _param("Ks", KS, "N m/rad", "§6"), _param("gear", 1., "1", "Eq. 1"))
    add("motor", None, "PMSM 电气状态", JOINT+"coupled_rhs",
        "Te=1.5 p ψ iq, Ld=Lq", MACHINE, "state", _param("RK4 Δt", DT, "s", "OEAL"))
    add("heat", "motor", "损耗与温度", JOINT+"thermal_rhs",
        "R=Rs[1+α(Tw−25 °C)], Pcu=1.5 R(id²+iq²)", THERMAL, "state")
    add("sense", "joint", "角度差分", SOURCE, "ym[k]=(θm[k]−θm[k−1])/h", READ, "reading",
        _param("h", H, "s", "OEAL"))
    add("speed", None, "IP 速度环", SOURCE,
        "z⁺=z+h KI(r−ym), u=z−KP ym", SPEED, "command",
        _param("ζ₁", ZETA, "1", zhang.DOI+" §5 sensitivity"))
    add("request", "speed", "转矩指令", SOURCE,
        "IP uses u. IPF uses f, f⁺=u+(f−u)exp(−h/Td). iq*=T*/Kt", REQUEST, "command")
    add("pi", None, "电流 PI 与回算", PI,
        "z′=z+Ki h e, v=limit(Kp e+z′+ff), z⁺=z′+(1−exp(−κh))(v−vraw)",
        CURRENT, "command")
    add("cap", "pi", "参考电流限幅", PI, "id*=0, iq*=clip(iq*,±Imax)", CLIP, "command")
    add("ff", "pi", "交叉耦合补偿", "src/oeal/foc.py:decoupling_voltage",
        "ff=(−p ym Lq iq, p ym (Ld id+ψ))", FF, "command")
    add("park", "pi", "逆 Park 变换", "src/oeal/transforms.py:inverse_park",
        "α+jβ=(vd+jvq) exp(j p θm)", TRANSFORM, "command")
    add("inverter", None, "平均逆变器", JOINT+"inverter_voltage",
        "||v|| ≤ Vdc/√3, dead time and device drop zero", INVERTER, "held")
    add("delay", "inverter", "电压锁存", SOURCE, "vhold[k]=vcmd[k−1]", APPLIED, "held",
        _param("delay", 1, "tick", "OEAL"))
    for key in ("integral_nm", "integral_d_v", "integral_q_v"):
        epochs[key] = "memory"
    for key in INVERTER.split():
        epochs[key] = "voltage"
    require(set(owners) == set(COLUMNS), "missing owner")
    targets = {
        "reference_rad_s": ["speed"], "load_nm": ["joint"], "motor_angle_rad": ["sense", "park",
                                                                                   "inverter"],
        "motor_speed_rad_s": ["motor"], "measured_rad_s": ["speed", "ff"],
        "command_nm": ["request"], "iq_request_a": ["cap"], "iq_reference_a": ["pi"],
        "id_a": ["pi", "ff", "heat"], "iq_a": ["pi", "ff", "heat"],
        "feedforward_d_v": ["pi"], "feedforward_q_v": ["pi"],
        "vd_v": ["park"], "vq_v": ["park"], "command_alpha_v": ["delay"],
        "command_beta_v": ["delay"], "held_alpha_v": ["inverter"], "held_beta_v": ["inverter"],
        "bus_v": ["pi"], "electromagnetic_nm": ["joint"], "winding_c": ["motor"],
        "applied_d_v": ["motor"], "applied_q_v": ["motor"],
    }
    return dict(nodes=nodes, owners=owners, targets=targets, epochs=epochs, timing=TIMING)
