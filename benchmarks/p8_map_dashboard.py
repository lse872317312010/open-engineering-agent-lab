"""Build an offline interactive magnetic-map report with Plotly."""
import argparse
import hashlib
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

RESPONSIVE_LAYOUT = """
const chart = document.getElementById('{plot_id}');
const viewport = window.matchMedia('(max-width: 680px)');
function arrange() {
    const narrow = viewport.matches;
    const height = narrow ? 1450 : 860;
    const innerHeight = height - 225;
    const y = narrow ? [[0.83, 1], [0.55, 0.72], [0.28, 0.45], [0, 0.17]]
                     : [[0.60, 1], [0.60, 1], [0, 0.40], [0, 0.40]];
    const x = narrow ? [[0, 1], [0, 1], [0, 1], [0, 1]]
                     : [[0, 0.39], [0.61, 1], [0, 0.39], [0.61, 1]];
    const update = {
        height,
        'margin': {l: narrow ? 60 : 74, r: narrow ? 66 : 85, t: 155, b: 70, autoexpand: false},
        'title.font.size': narrow ? 17 : 22,
        'updatemenus[0].y': 1 + 100 / innerHeight,
        'annotations[4].y': 1 + 39 / innerHeight,
        'annotations[4].font.size': narrow ? 11 : 12,
        'coloraxis.colorbar.x': 1.02,
        'coloraxis2.colorbar.x': narrow ? 1.02 : 0.41,
        'coloraxis3.colorbar.x': 1.02,
    };
    for (let panel = 0; panel < 4; panel++) {
        const axis = panel ? String(panel + 1) : '';
        update[`xaxis${axis}.domain`] = x[panel];
        update[`yaxis${axis}.domain`] = y[panel];
        update[`annotations[${panel}].x`] = (x[panel][0] + x[panel][1]) / 2;
        update[`annotations[${panel}].y`] = y[panel][1];
        update[`annotations[${panel}].font.size`] = narrow ? 13 : 16;
    }
    for (const [axis, panel] of [['coloraxis', 0], ['coloraxis2', 2], ['coloraxis3', 3]]) {
        const [bottom, top] = y[panel];
        update[`${axis}.colorbar.y`] = (top + bottom) / 2;
        update[`${axis}.colorbar.len`] = (top - bottom) * 0.9;
        update[`${axis}.colorbar.thickness`] = narrow ? 12 : 17;
    }
    Plotly.relayout(chart, update);
}
viewport.addEventListener('change', arrange);
arrange();
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prediction_vectors(data):
    vectors = tuple(np.asarray(data[name]).flatten() for name in (
        "current_dq", "flux_dq", "predicted_current_dq", "predicted_flux_dq",
    ))
    current = vectors[0]
    finite_complex = all(
        np.isfinite(vector).all() and np.iscomplexobj(vector) for vector in vectors
    )
    if (len(current) == 0 or any(vector.shape != current.shape for vector in vectors)
            or not finite_complex):
        raise ValueError("magnetic prediction arrays must be finite, complex and aligned")
    return vectors


def read_holdout(folder, fit, fit_digest):
    summary_path = folder / "summary.json"
    points_path = folder / "holdout-predictions.npz"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    predictions_digest = digest(points_path)
    if (summary["fit_summary_sha256"] != fit_digest
            or summary["model_sha256"] != fit["model_sha256"]
            or summary["predictions_sha256"] != predictions_digest):
        raise ValueError("final holdout identity differs from the supplied fit and prediction data")
    with np.load(points_path, allow_pickle=False) as data:
        vectors = prediction_vectors(data)
        coverage = (data["flux_map_input_coverage"], data["current_map_input_coverage"])
        linear = (data["linear_current_dq"], data["linear_flux_dq"])
    shape = vectors[0].shape
    if (len(vectors[0]) != summary["points"] or any(values.shape != shape for values in coverage)
            or any(not np.isin(values, ("inside", "outside", "unavailable")).all()
                   for values in coverage)
            or any(values.shape != shape or not np.iscomplexobj(values) for values in linear)
            or any(np.any(np.isfinite(values) & (labels != "inside"))
                   for values, labels in zip(reversed(linear), coverage, strict=True))):
        raise ValueError("final holdout coverage or interpolation data does not match its points")
    evidence = {"summary_sha256": digest(summary_path), "predictions_sha256": predictions_digest,
                "points": summary["points"], "passed": summary["passed"],
                "training_coverage": summary["training_coverage"], "errors": summary["errors"]}
    return vectors, coverage, linear, evidence


def point_views(vectors, coverage, label, status, *, scale_group="validation"):
    current, flux, pred_current, pred_flux = vectors
    views = {}
    for quantity, inputs, target, prediction, labels, in_unit, out_unit in (
        ("磁链", current, flux, pred_flux, coverage[0], "A peak", "Wb"),
        ("电流", flux, current, pred_current, coverage[1], "Wb", "A peak"),
    ):
        available = np.isfinite(prediction)
        if not available.any():
            continue
        x, y = inputs[available].real, inputs[available].imag
        target = target[available]
        prediction = prediction[available]
        point_status = labels[available]
        vector_error = np.abs(prediction - target)
        rmse = np.sqrt(np.mean(vector_error**2))
        coverage_text = np.select(
            [point_status == "inside", point_status == "outside", point_status == "unavailable"],
            ["训练凸包内", "训练凸包外", "覆盖不可判定"], default="验证样本",
        )
        uncovered = np.isin(point_status, ("outside", "unavailable"))
        symbol = np.where(uncovered, "circle-open", "circle")
        description = f"{status}<br>{len(target)} 点 · {quantity} RMSE {rmse:.4g} {out_unit}"
        for axis, observed, predicted in (("d", target.real, prediction.real),
                                           ("q", target.imag, prediction.imag)):
            name = f"{label} · {quantity} {axis}" if label else f"{quantity} {axis}"
            views[name] = {
                "x": x, "y": y, "coverage": coverage_text, "symbol": symbol,
                "observed": observed, "predicted": predicted, "vector_error": vector_error,
                "component_error": np.abs(predicted - observed), "description": description,
                "input_unit": in_unit, "output_unit": out_unit,
                "scale_key": (scale_group, quantity, axis),
            }
    return views


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fit-dir", type=Path, required=True)
    parser.add_argument("--final-holdout-dir", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    sidecar = args.output.with_suffix(args.output.suffix + ".json")
    if args.output.exists() or sidecar.exists():
        raise ValueError("output HTML and evidence sidecar must not already exist")
    source = args.fit_dir / "validation-predictions.npz"
    summary_path = args.fit_dir / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    validation = summary["results"]["validation"]
    errors = [float(validation[key]["rmse"]) for key in ("flux_error_wb", "current_error_a")]
    if not np.isfinite(errors).all():
        raise ValueError("validation metrics must be finite")
    with np.load(source, allow_pickle=False) as data:
        vectors = prediction_vectors(data)
    fit_digest = digest(summary_path)
    validation_points = len(vectors[0])
    validation_coverage = np.full(validation_points, "validation")
    views = point_views(vectors, (validation_coverage, validation_coverage),
                        "验证" if args.final_holdout_dir else "", "验证 · GradNet")
    final_evidence = None
    if args.final_holdout_dir:
        holdout, coverage, linear, final_evidence = read_holdout(
            args.final_holdout_dir, summary, fit_digest,
        )
        decision = "误差预算通过" if final_evidence["passed"] else "误差预算未通过"
        views.update(point_views(holdout, coverage, "留出 · GradNet", f"最终留出 · {decision}",
                                 scale_group="holdout"))
        views.update(point_views(holdout[:2] + linear, coverage, "留出 · 线性插值",
                                 "最终留出 · 训练凸包内的线性基线", scale_group="holdout"))
    initial = next(iter(views.values()))
    scales = {}
    for data in views.values():
        limits = scales.setdefault(data["scale_key"], {"coloraxis2": 1e-12, "coloraxis3": 1e-12})
        for axis, name in (("coloraxis2", "component_error"), ("coloraxis3", "vector_error")):
            limits[axis] = max(limits[axis], float(data[name].max()))
    initial_limits = scales[initial["scale_key"]]
    fig = make_subplots(rows=2, cols=2, subplot_titles=(
        "源数据", "模型预测", "分量绝对误差", "dq 向量误差"
    ))
    for row, col, key, coloraxis in ((1, 1, "observed", "coloraxis"),
                                      (1, 2, "predicted", "coloraxis"),
                                      (2, 1, "component_error", "coloraxis2"),
                                      (2, 2, "vector_error", "coloraxis3")):
        fig.add_trace(go.Scattergl(
            x=initial["x"], y=initial["y"], mode="markers",
            marker={"size": 8, "color": initial[key], "coloraxis": coloraxis,
                    "symbol": initial["symbol"]},
            customdata=initial["coverage"],
            hovertemplate=("d=%{x:.5g}<br>q=%{y:.5g}<br>数值=%{marker.color:.5g}"
                           "<br>%{customdata}<extra></extra>"),
            showlegend=False,
        ), row=row, col=col)
    detail_index = len(fig.layout.annotations)
    fig.add_annotation(text=initial["description"], x=0, y=1.07, xref="paper", yref="paper",
                       xanchor="left", yanchor="middle", showarrow=False, align="left")
    buttons = []
    for label, data in views.items():
        colors = [data["observed"], data["predicted"], data["component_error"],
                  data["vector_error"]]
        axis_updates = {f"annotations[{detail_index}].text": data["description"]}
        for axis in ("xaxis", "xaxis2", "xaxis3", "xaxis4"):
            axis_updates[axis + ".title.text"] = "d 输入 (" + data["input_unit"] + ")"
        for axis in ("yaxis", "yaxis2", "yaxis3", "yaxis4"):
            axis_updates[axis + ".title.text"] = "q 输入 (" + data["input_unit"] + ")"
        for axis in ("coloraxis", "coloraxis2", "coloraxis3"):
            axis_updates[axis + ".colorbar.title.text"] = data["output_unit"]
        for axis, upper in scales[data["scale_key"]].items():
            axis_updates[axis + ".cmax"] = upper
        buttons.append({"label": label, "method": "update",
                        "args": [{"x": [data["x"]] * 4, "y": [data["y"]] * 4,
                                  "marker.color": colors, "marker.symbol": [data["symbol"]] * 4,
                                  "customdata": [data["coverage"]] * 4}, axis_updates]})
    for row in (1, 2):
        for col in (1, 2):
            fig.update_xaxes(title_text="d 输入 (A peak)", row=row, col=col)
            fig.update_yaxes(title_text="q 输入 (A peak)", row=row, col=col)
    fig.update_layout(
        template="plotly_white", height=860,
        title={"text": "电机磁图 · 交互报告", "x": 0.02, "y": 0.978, "yanchor": "top"},
        updatemenus=[{"buttons": buttons, "direction": "down", "x": 0, "xanchor": "left",
                      "y": 1.16, "yanchor": "top"}],
        coloraxis={"colorscale": "Viridis", "colorbar": {"title": "Wb", "x": 0.46, "len": 0.38,
                                                            "y": 0.80}},
        coloraxis2={"colorscale": "Magma", "cmin": 0, "cmax": initial_limits["coloraxis2"],
                    "colorbar": {"title": "Wb", "x": 0.46, "len": 0.38, "y": 0.22}},
        coloraxis3={"colorscale": "Magma", "cmin": 0, "cmax": initial_limits["coloraxis3"],
                    "colorbar": {"title": "Wb", "x": 1.02, "len": 0.38, "y": 0.22}},
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.write_html(str(args.output), include_plotlyjs=True, full_html=True,
                   div_id="p8-magnetic-map-report", post_script=RESPONSIVE_LAYOUT,
                   config={"responsive": True, "displaylogo": False})
    evidence = {
        "validation_predictions_sha256": digest(source),
        "fit_summary_sha256": fit_digest, "output_html_sha256": digest(args.output),
        "points": validation_points, "fit_validation": validation,
        "versions": {"plotly": version("plotly"), "numpy": version("numpy")},
        "limitations": ["sampled point comparisons; continuous validity requires further evidence"],
    }
    if final_evidence is not None:
        evidence["final_holdout"] = final_evidence
    sidecar.write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
