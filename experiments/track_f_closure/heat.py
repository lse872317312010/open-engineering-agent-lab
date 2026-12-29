"""Finite-hold energy closure of the OEAL RC plant at the published TNN cell port."""

import json
from fractions import Fraction
from math import fsum

import numpy as np

from benchmarks import f_tnn_real_data as real
from experiments.track_f.thermal import model as cell
from oeal import refined_thermal as rc

from .inputs import PARENT

H, TA, C = cell.DT, 25., rc.CAPACITIES
S, B = cell.INTERNAL, cell.BOUNDARY
STAMP = {"case": "1", "tick": "1", "time_s": "s", "next_time_s": "s", "node": "1"}
EDGE = {
    "case": "1", "tick": "1", "time_s": "s", "next_time_s": "s",
    "source": "1", "sink": "1", "resistance_k_per_w": "K/W",
    "mean_drop_k": "K", "mean_flow_w": "W", "transfer_j": "J", "left_j": "J",
}
NATIVE = {
    **STAMP, "start_c": "degC", "power_w": "W", "mean_c": "degC", "next_c": "degC",
    "storage_j": "J", "exchange_in_j": "J", "ambient_in_j": "J", "closure_j": "J",
    "left_defect_j": "J",
}
PORT = {
    **STAMP, "effective_w": "W", "bath_fraction": "1", "native_c": "degC",
    "euler_c": "degC", "two_boundary_c": "degC", "bath_delta_k": "K",
    "corrected_c": "degC", "double_scale_c": "degC",
}
CUT = {
    "profile": "1", "intervals": "1", "allowance_uk": "µK", "candidates": "1",
    "tick": "1", "time_s": "s", "separation_uk": "µK", "numerator_uk": "µK",
    "denominator_uk": "µK", "equal_linf_lower_uk": "µK",
}


def native_case():
    """Keep OEAL component names. Nothing here identifies a motor's heat capacity."""
    fixture = json.loads((PARENT / "sheng/input.json").read_bytes())["native_fixture"]
    if (fixture["order"] != list(rc.NAMES) or fixture["period_s"] != 0.5
            or fixture["ambient_c"] != 25):
        raise ValueError("different thermal fixture")
    return np.array(fixture["initial_c"], float), np.array(fixture["powers_w"], float)


def _cases():
    x, p = native_case()
    return [(x, p), (np.full(6, x[4]), np.zeros_like(p)), (np.full(6, TA), np.zeros_like(p))]


def _port(t, p, g, multiplier=1):
    order = S + B
    gamma = g[np.ix_(order, order)][cell.PAIRS]
    return 100 * cell.step(t[S]/100, t[B]/100, -np.log10(multiplier*C[S]),
                           multiplier*p[S]/100, multiplier*gamma)


def _native():
    plant = rc.ThermalNetwork(H, TA)
    nodes, weights = np.polynomial.legendre.leggauss(8)
    probes = [rc.ThermalNetwork(H*(v+1)/2, TA) for v in nodes]
    sampled = C[:, None]*plant.transition/H
    err = float(np.max(abs(sampled-sampled.T)))
    g = (sampled+sampled.T)/2
    np.fill_diagonal(g, 0.)
    power_map = C[:, None]*plant.power_transition/H
    bath = 1-plant.transition.sum(axis=1)
    if min(g.min(), power_map.min(), bath.min()) < 0 or err > 1e-11:
        raise ValueError("nonpassive sampled map or loss of reciprocity")
    native, ports, edges = [], [], []
    branches = (*rc.LINKS, *((i, -1, r) for i, r in rc.AMBIENT_LINKS))
    for case, (x, schedule) in enumerate(_cases()):
        plant.temperatures = x.copy()
        for k, p in enumerate(schedule):
            nxt = plant.advance(p)
            mean = np.zeros(6)
            for point, w in zip(probes, weights, strict=True):
                point.temperatures = x.copy()
                mean += w*point.advance(p)/2
            storage = C*(nxt-x)
            defect = storage - H*C*plant.rates(x, p)
            stamp = (case, k, H*k, H*(k+1))
            amb, exchange = np.zeros(6), np.zeros(6)
            for i, j, r in branches:
                drop = mean[i]-(mean[j] if j >= 0 else TA)
                flow = drop/r
                left = H*(x[i]-(x[j] if j >= 0 else TA))/r
                if j < 0:
                    amb[i] -= H*flow
                else:
                    exchange[i] -= H*flow
                    exchange[j] += H*flow
                values = (*stamp, i, j, r, drop, flow, H*flow, left)
                edges.append(dict(zip(EDGE, map(float, values), strict=True)))
            residual = storage-H*p-exchange-amb
            for i in range(6):
                values = (*stamp, i, x[i], p[i], mean[i], nxt[i], storage[i],
                          exchange[i], amb[i], residual[i], defect[i])
                native.append(dict(zip(NATIVE, map(float, values), strict=True)))
            pt = power_map @ p
            literal = _port(x, p, -plant.conductance)
            held = _port(x, pt, g)
            scaled = _port(x, pt, g, 2)
            for j, i in enumerate(S):
                signed = bath[i]*(TA-x[i])
                values = (*stamp, i, pt[i], bath[i], nxt[i], literal[j], held[j],
                          signed, held[j]+signed, scaled[j])
                ports.append(dict(zip(PORT, map(float, values), strict=True)))
            x = nxt
    return dict(heat_native=native, heat_port=ports, heat_edges=edges), dict(
        order=list(rc.NAMES), states=S, boundaries=B, ambient_c=TA, step_s=H,
        capacity_j_per_k=C.tolist(), links_k_per_w=list(map(list, rc.LINKS)),
        bath_k_per_w=list(map(list, rc.AMBIENT_LINKS)),
        effective_w_per_k=g.tolist(), effective_power_matrix=power_map.tolist(),
        bath_fraction=bath.tolist(), reciprocity_error_w_per_k=err,
    )


def _blocks(data):
    if data is None:
        return
    ids = data[:, -1]
    printed = len(data) == 20
    profiles = [17, 71] if printed else sorted(real.VAL | real.TEST)
    for pid in profiles:
        ix = np.flatnonzero(ids == pid)
        if len(ix) < 2 or np.any(np.diff(ix) != 1):
            raise ValueError("missing or split temperature record")
        cols = [real.HEADER.index(n) for n in real.NAMES + real.BOUNDARY]
        values = data[np.ix_(ix, cols)] * 1e6
        if not np.isfinite(values).all() or abs(values).max() > 1e10:
            raise ValueError("temperatures outside numeric contract")
        if printed and np.max(abs(np.rint(values)-values)) > 1e-5:
            raise ValueError("expected µK display grid")
        yield pid, np.rint(values).astype(np.int64), 5 if printed else 1


def _witness(pid, z, delta):
    y, t = z[:, 1], z[:, 2]
    gap = z[:-1, [0, 3, 4, 5]].min(axis=1) - y[:-1]
    numer, denom = -np.diff(y)-2*delta, np.diff(t)+2*delta
    good = np.flatnonzero((y[:-1]-t[:-1] > 2*delta) & (gap > 2*delta)
                          & (numer > 0) & (denom > 4*delta))
    k, a, b, sep = -1, 0, 1, 0
    for j in good:
        if int(numer[j])*b > a*int(denom[j]):
            k, a, b, sep = int(j), int(numer[j]), int(denom[j]), int(gap[j])-2*delta
    bound = min(sep/2, max(0, a-b)/4)
    row = (pid, len(z)-1, delta, len(good), k, k*H if k >= 0 else -1, sep, a, b, bound)
    return dict(zip(CUT, row, strict=True))


def _metrics(traces):
    n, p = traces["heat_native"], traces["heat_port"]
    edges = traces["heat_edges"]
    # Independent accounting boundary for the four simulated internal states.
    def cost(k):
        storage_less_input = fsum(r["storage_j"]-H*r["power_w"]
                                  for r in n[k*6:k*6+6] if r["node"] in S)
        outward = fsum(r["transfer_j"]*((r["source"] in S)-(r["sink"] in S))
                       for r in edges[k*7:k*7+7])
        return abs(storage_less_input+outward)

    return dict(
        holds=len(n)//6,
        four_node_closure_j=max(cost(k) for k in range(len(n)//6)),
        node_closure_j=max(abs(r["closure_j"]) for r in n),
        net_closure_j=max(abs(fsum(r["storage_j"]-H*r["power_w"]-r["ambient_in_j"]
                                  for r in n[k:k+6])) for k in range(0, len(n), 6)),
        left_defect_j=max(abs(r["left_defect_j"]) for r in n),
        literal_error_k=max(abs(r["euler_c"]-r["native_c"]) for r in p),
        sampled_error_k=max(abs(r["two_boundary_c"]-r["native_c"]) for r in p),
        corrected_error_k=max(abs(r["corrected_c"]-r["native_c"]) for r in p),
        scale_error_k=max(abs(r["two_boundary_c"]-r["double_scale_c"]) for r in p),
        uniform_hot_drop_k=max(r["two_boundary_c"]-r["native_c"]
                               for r in p if r["case"] == 1 and r["tick"] == 0),
        observed_pairs=sum(int(r["intervals"]) for r in traces.get("heat_cut", [])),
        cold_pair_candidates=sum(int(r["candidates"]) for r in traces.get("heat_cut", [])),
    )


def run(data=None):
    traces, params = _native()
    units = dict(heat_native=NATIVE, heat_port=PORT, heat_edges=EDGE)
    if data is not None:
        traces["heat_cut"] = [_witness(*block) for block in _blocks(data)]
        units["heat_cut"] = CUT
    return traces, _report(traces, params, units)


def _report(traces, params, units):
    return dict(
        doi="10.1016/j.engappai.2022.105537",
        scope="互易热网络在有限保持期间的能量闭合、外部热库项与冷节点组的热容比约束。",
        parameters=params, units=units, metrics=_metrics(traces),
        protocol="0 为 OEAL 原生六段功率，1 为均温 60 °C、2 为均温 25 °C，后两组均无功率。"
                 "每段 0.5 s，按原生 k 状态独立测试一个更新。正号为流入，mean 为区间平均。"
                 "支路表正向为 source 流向 sink，sink=-1 指环境。"
                 "Euler 使用原始 SI 参数，two_boundary 用等效热导和功率，"
                 "corrected 额外引入外部空气项。热容热导功率同时翻倍只用于尺度检验。"
                 "观测分支单独检查外部节点都更热、齿为最冷且升温、轭降温的相邻对。"
                 "时间从每段首样本起算。tick=-1 时无证据，0/1 为占位。"
                 "否则 numerator/denominator 为齿对轭热容比的必要下界，"
                 "equal_linf_lower 为热容相等时整段最大温差的必要下界。",
        limitations=[
            "六节点为 OEAL 合成系统，采样等效系数需要已知物理模型，未识别电机热容量。",
            "四状态端口在本例观察壳体和散热器。额外空气项是工程校正，未归入论文模型。",
            "冷组约束只适用于热导互易、损耗非负、热容为正和共同温标的显式更新。",
            "冷组见证不能推出最佳热容量比。显示舍入与传感器、采集和滤波误差须分开。",
            "实测分支不回归参数，无作者训练权重、划分复原、原文精度或硬件结论。",
        ],
    )


def _check_cut(rows, data):
    """Second enumeration by exact rational comparisons, no reuse of the selection masks."""
    for row, (pid, z, d) in zip(rows, _blocks(data), strict=True):
        r = []
        for k in range(len(z)-1):
            p, y, t, w, a, b = map(int, z[k])
            separation = min(p, w, a, b)-max(y, t)-2*d
            fall = y-int(z[k+1, 1])
            rise = int(z[k+1, 2])-t
            if min(separation, y-t-2*d, fall-2*d, rise-2*d) > 0:
                r.append((Fraction(fall-2*d, rise+2*d), -k, separation, fall, rise))
        _, neg, gap, fall, rise = max(r, default=(0, 1, 0, 2*d, 1-2*d))
        eps = min(gap/2, max(0, (fall-rise)/4-d))
        expected = (pid, len(z)-1, d, len(r), -neg, -neg/2 if r else -1,
                    gap, fall-2*d, rise+2*d, eps)
        if list(row) != list(CUT) or tuple(row.values()) != expected:
            raise ValueError("wrong reciprocal cold-pair bound")


def _series():
    """Endpoint and mean from 40 terms. Rebuild the grounded graph from edge resistances."""
    eye = np.eye(6)
    free = sum(np.outer(eye[i]-eye[j], eye[i]-eye[j])/r for i, j, r in rc.LINKS)
    ground = sum(np.outer(eye[i], eye[i])/r for i, r in rc.AMBIENT_LINKS)
    gen = np.c_[-free-ground, eye] / C[:, None]
    term = np.c_[eye, np.zeros_like(eye)]
    end, mean = term.copy(), term.copy()
    for j in range(1, 41):
        term = H*(gen if j == 1 else gen[:, :6] @ term)/j
        end += term
        mean += term/(j+1)
    return free, ground, end, mean


def verify(traces, report, data=None):
    """Check every recorded hold, heat port and ratio witness from round-tripped CSV."""
    units = dict(heat_native=NATIVE, heat_port=PORT, heat_edges=EDGE)
    if data is not None:
        units["heat_cut"] = CUT
    if (set(traces) != set(units) or any(not traces[name] or
            any(list(row) != list(cols) or not np.isfinite(list(row.values())).all()
                for row in traces[name]) for name, cols in units.items())):
        raise ValueError("wrong heat streams")
    _check_cut(traces.get("heat_cut", []), data)
    free, ground, end, mean = _series()
    f, d = end[:, :6], end[:, 6:]
    a = 1-f.sum(axis=1)
    eff = C[:, None]*f/H
    np.fill_diagonal(eff, 0.)
    params = report["parameters"]
    cmp = dict(effective_w_per_k=eff, effective_power_matrix=C[:, None]*d/H,
               bath_fraction=a, reciprocity_error_w_per_k=0.)
    required = dict(order=list(rc.NAMES), states=S, boundaries=B, ambient_c=TA, step_s=H,
                    capacity_j_per_k=C.tolist(), links_k_per_w=list(map(list, rc.LINKS)),
                    bath_k_per_w=list(map(list, rc.AMBIENT_LINKS)))
    if ({k: v for k, v in params.items() if k not in cmp} != required
            or set(params) != set(required) | set(cmp)
            or any(np.shape(params[k]) != np.shape(v)
                   or not np.allclose(params[k], v, rtol=0, atol=1e-10) for k, v in cmp.items())
            or report != _report(traces, params, units)):
        raise ValueError("changed heat parameters, metrics or scope")
    worst = {"K": 0., "J": 0., "W": 0., "1": 0.}

    def check(row, cols, values):
        for key, val in zip(cols, values, strict=True):
            u = cols[key] if cols[key] != "degC" else "K"
            err = float(abs(row[key]-val))
            if key in STAMP or key in {"source", "sink", "resistance_k_per_w"}:
                if err:
                    raise ValueError("wrong heat clock or node order")
                continue
            if err > {"K": 1e-9, "J": 2e-9, "W": 1e-9, "1": 1e-12}[u]:
                raise ValueError("heat mismatch in "+key)
            worst[u] = max(worst[u], err)

    count = 0
    for case, (x, schedule) in enumerate(_cases()):
        for k, power in enumerate(schedule):
            inp = np.r_[x-TA, power]
            y, avg = end @ inp + TA, mean @ inp + TA
            e = C*(y-x)
            internal = -H*free @ (avg-TA)
            amb = -H*ground @ (avg-TA)
            left = H*(power-(free+ground) @ (x-TA))
            pe = C*(d @ power)/H
            stamp = (case, k, k/2, (k+1)/2)
            extended = np.r_[avg, TA]
            start = np.r_[x, TA]
            for ix, (i, j, r) in enumerate((*rc.LINKS, *((b, -1, v)
                                                           for b, v in rc.AMBIENT_LINKS))):
                drop = extended[i]-extended[j]
                values = (*stamp, i, j, r, drop, drop/r, H*drop/r, H*(start[i]-start[j])/r)
                check(traces["heat_edges"][7*count+ix], EDGE, values)
            for i in range(6):
                values = (*stamp, i, x[i], power[i], avg[i], y[i], e[i], internal[i],
                          amb[i], 0., e[i]-left[i])
                check(traces["heat_native"][6*count+i], NATIVE, values)
            for col, i in enumerate(S):
                missing = a[i]*(TA-x[i])
                values = (*stamp, i, pe[i], a[i], y[i], x[i]+left[i]/C[i],
                          y[i]-missing, missing, y[i], y[i]-missing)
                check(traces["heat_port"][4*count+col], PORT, values)
            count += 1
            x = y
    m = report["metrics"]
    if (len(traces["heat_native"]) != 6*count or len(traces["heat_port"]) != 4*count
            or len(traces["heat_edges"]) != 7*count
            or max(m["net_closure_j"], m["node_closure_j"], m["four_node_closure_j"]) > 2e-9
            or max(m["corrected_error_k"], m["scale_error_k"]) > 1e-9
            or min(m["left_defect_j"], m["literal_error_k"]) < 1
            or m["uniform_hot_drop_k"] < 1e-5):
        raise ValueError("heat inventory, closure or missing negative control")
    return {"holds": count, "series_terms": 40, "max_abs_by_unit": worst,
            "ratio_blocks": len(traces.get("heat_cut", []))}
