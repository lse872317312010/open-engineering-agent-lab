"""Attach narrow, static code references to the selected graph, without executing the source."""
import ast
import hashlib
from functools import cache

from catalog import HERE, MAIN, PROJECT, REPO
from projection import require

M = "src/oeal/multiphysics.py:"
F = "src/oeal/foc.py:"
C = "src/oeal/current_control.py:"
P = "src/oeal/transforms.py:inverse_park"
PI = [C+"current_control_step", C+"radial_limit"]
JOINT = [M+"coupled_rhs", M+"joint_rhs", M+"joint_terms", M+"inverter_voltage", M+"thermal_rhs"]
HOST = dict(zhang="drive.py", liu="liu_loop.py", wang="wang_loop.py", kahsay="kahsay_loop.py")
TRACK = "benchmarks/track_e/"
FOC = {
    "zhang": ["pi", "cap", "ff", "park", "delay", "inverter"],
    "liu": ["pi", "limit", "hold"],
    "wang": ["foc"],
    "kahsay": ["current", "hold"],
}

# Grouping is a navigation aid. All directed edges come from the individual ledgers.
GROUPS = {
    "试验与时钟": ["io", "schedule", "clock", "target", "load"],
    "控制与反馈": ["sense", "readout", "speed", "request", "observer", "cta", "td", "packet",
               "force", "oracle", "eso", "torque", "feedback"],
    "电流环与驱动": ["pi", "cap", "ff", "park", "delay", "inverter", "limit", "hold",
                "current", "foc"],
    "电机与机构": ["motor", "joint", "plant", "heat"],
}
TRANSLATIONS = {
    "liu": dict(schedule="运动与加载", motor="刚性 PMSM", readout="角度差分", cta="连续扭转位置环",
                observer="超扭转观测器", limit="参考电流限幅", pi="双轴 PI 与回算",
                hold="平均 SVPWM"),
    "wang": dict(clock="通信时钟", target="转速指令", td="跟踪微分器", joint="PMSM 与柔性关节",
                 load="外载荷", packet="双编码器采集", force="振动输入", oracle="真实加速度分解",
                 eso="扩张状态观测器", speed="速度 PI", torque="转矩指令", foc="电流环与延迟"),
    "kahsay": dict(clock="指令与载荷", speed="标幺速度 PI", feedback="轴转矩与变化率反馈",
                   current="电流 PI 与限幅", hold="电压锁存", plant="PMSM 与双惯量"),
}

ATOMS = [
    ["电流指令", "r = clip₂(i*, Imax),  e = r − i", C+"radial_limit"],
    ["试积分", "z′ = z + Ki h e", C+"current_control_step"],
    ["比例与前馈", "u = Kp e + z′ + ff", F+"decoupling_voltage"],
    ["电压限幅", "v = clip₂(u, Vdc / √3)", C+"radial_limit"],
    ["回算", "z⁺ = z′ + (1 − exp(−κ h)) (v − u)  (Ki > 0)", C+"current_control_step"],
    ["逆 Park", "α + jβ = (vd + j vq) exp(j p θm)", P],
]


def refs(name, key, node):
    def local(function):
        return (HERE/name/"closed"/HOST[name]).relative_to(PROJECT).as_posix()+":"+function

    def original(function):
        return TRACK+name+".py:"+function

    drivers = {"zhang": [local("run")], "liu": [local("simulate")],
               "wang": [local("simulate")], "kahsay": [local("execute")]}
    special = {
        "zhang": dict(
            joint=[M+"joint_rhs", M+"joint_terms"], motor=[M+"coupled_rhs", M+"inverter_voltage"],
            heat=[M+"thermal_rhs", M+"losses"], speed=[original("design"), local("run")],
            request=[original("design"), local("run")], ff=[F+"decoupling_voltage"],
            park=[P], cap=[C+"radial_limit"], pi=PI, inverter=[M+"inverter_voltage"]),
        "liu": dict(
            schedule=[local("reference"), "src/oeal/trajectories.py:joint_reference"],
            motor=[F+"_advance_hold", F+"_advance_stationary",
                   "src/oeal/models/pmsm.py:state_derivative"],
            cta=[original("control"), local("simulate")], observer=[original("control")],
            limit=[C+"radial_limit"], pi=[*PI, local("drive")],
            hold=[F+"average_svpwm", local("drive")]),
        "wang": dict(
            td=[local("regulator_rhs")], joint=JOINT, packet=[local("capture")],
            force=[local("capture")], oracle=[local("capture")], eso=[local("regulator_rhs")],
            speed=[local("request"), local("regulator_rhs")], torque=[local("request")],
            foc=[local("CurrentLoop"), *PI]),
        "kahsay": dict(
            clock=[local("speed_request"), local("execute")],
            feedback=([local("execute")] if key.endswith("direct") else
                      [original("observer"), original("corrections"), local("advance_observer")]),
            current=PI, hold=[P, local("execute")], plant=JOINT),
    }
    return special[name].get(node, drivers[name])


@cache
def source(ref):
    path, fn = ref.split(":")
    file = PROJECT/path
    require(file.is_file() and file.resolve().is_relative_to(PROJECT), "source missing")
    content = file.read_text(encoding="utf-8")
    symbols = [x for x in ast.parse(content).body
               if isinstance(x, (ast.ClassDef, ast.FunctionDef)) and x.name == fn]
    require(len(symbols) == 1, "ambiguous or unresolved symbol "+ref)
    sym = symbols[0]
    snippet = "\n".join(content.splitlines()[sym.lineno-1:sym.end_lineno])
    url = (None if path.startswith(TRACK+"swarm/") else
           f"{REPO}/blob/{MAIN}/{path}#L{sym.lineno}-L{sym.end_lineno}")
    return dict(path=path, function=fn, start=sym.lineno, end=sym.end_lineno,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(), text=snippet, url=url)


def reading(name, case, node):
    """Short equation transcriptions. Branch choice is always from the frozen run."""
    inputs = case["inputs"]
    if name == "liu":
        law = inputs["controller"]
        r = "0" if law == "cta" else "ρ̂"
        return {
            "schedule": "θ*=0.04 [1−cos(πt′/T)]，运动结束后保持 0.08 rad。t′ 从 20 ms 起算。",
            "motor": "ω′=314 iq−0.3ω−TL/0.003，θ′=ω。内环读真实电流，刚性单惯量。",
            "readout": "y[k]=(θ[k]−θ[k−1])/(50 µs)，未卷绕角度。",
            "cta": ("e=θ*−θ，v=ω*−y，S(x,p)=sgn(x)|x|ᵖ。"
                    "314 iq*=θ*″+0.3 y−"+r+"+25·400^(2/3) S(e,1/3)+300 S(v,1/2)+z，"
                    "z′=920 sgn(e)+440 sgn(v)。"),
            "observer": ("d=y−ŷ，ŷ′=314 iq−0.3 y+ρ̂+100 S(d,1/2)+a₂d，"
                         "ρ̂′=300 sgn(d)+a₄d。"
                         +("a₂=30，a₄=50。" if law == "modified" else "a₂=a₄=0。")),
        }.get(node, "")
    if name == "wang":
        law = inputs["law"]
        feed = law["feed"]
        extra = {"bypass": "0", "oracle": "已知 fn", "estimate": "z₃", "vibration": "f"}[feed]
        return {
            "td": "ω*′=a，a′=ωTD²(r−ω*)−2ωTD a。",
            "packet": "e=θm−81θo。两路角度就近量化，每圈 2²⁰ 个码。时间标签以采集时刻为准。",
            "force": "f=0.1 Δ²e/H² + 2 Δe/H，H=1 ms。系数为合成值。",
            "oracle": "fn=αm−b₀Te−f。此分解依赖实际加速度，只有已知未知项分支使用它。",
            "eso": (f"p=({law['innovation']})(z₁−θm)，z₁′=z₂−β₁p，"
                    f"z₂′=z₃+({extra})+b₀T限−β₂p，z₃′=−β₃p。"),
            "speed": "PI=Kp(ω*−y)+Ki I。" + (
                "y 为电机角度后向差分。" if feed == "bypass" else "y=z₂。"),
            "torque": ("T*=PI/b₀。" if feed == "bypass" else
                       f"T*=[PI+({law['feedforward']})(a−fn−f)]/b₀。fn 取"
                       + ("实际加速度分解。" if feed == "oracle" else "z₃。")),
        }.get(node, "")
    if name == "kahsay":
        return {
            "speed": "e=(r−ωm)/100，u=kp e+I−k₁m−k₄d。负载速度仅用于表现评估。",
            "plant": "T₁ω₁′=me−ms，T₂ω₂′=ms−mL，Tc ms′=ω₁−ω₂。速度控制器采用标幺量。",
            "feedback": ("直接使用真实轴转矩及变化率。误差为零来自定义。"
                         if inputs["instance"]["case"]["mode"] == "direct" else
                         "v=ω₁−h。输入为实际电磁转矩。d 是变化率估计，记录其加权项 M k₄ d。"),
        }.get(node, "")
    if node == "request":
        return ("当前为 IPF，Td>0。" if inputs["law"] == "ipf" else
                "当前为 IP，Td=0，直接使用 u。")
    return ""


def attach_sources(data):
    name = data["name"]
    files = set()
    for key, run in data["cases"].items():
        for node in run["graph"]["nodes"]:
            i = node["id"]
            node["cn"] = TRANSLATIONS.get(name, {}).get(i, node["label"])
            node["code"] = refs(name, key, i)
            node["explanation"] = reading(name, run, i)
            node["drive"] = i in FOC[name]
            node["group"] = next(label for label, ids in GROUPS.items() if i in ids)
            files.update(node["code"])
    data["atoms"] = ATOMS
    files.update(s[2] for s in ATOMS)
    data["code"] = {ref: source(ref) for ref in sorted(files)}
    return data
