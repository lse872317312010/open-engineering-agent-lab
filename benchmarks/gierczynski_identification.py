"""Published supplement static identification replay; not dynamic/motor-model acceptance."""

import argparse
import hashlib
import io
import json
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/gierczynski_identification.md"
DOI = "10.3390/en17236096"
SUPPLEMENT_URL = "https://www.mdpi.com/article/10.3390/en17236096/s1"
SUPPLEMENT_SHA256 = "5eb81626c8d7eb80063eaa0421496d849a9c4ad49902457a7e28d9686c5c9649"
XML_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
COLS = ("id", "iq", "ud", "uq", "omega", "ud1", "ud2", "r1", "r2", "R",
        "dflux", "qflux", "torque", "measured_torque", "corrected_torque")


def workbook_rows(blob):
    """Read numeric cached cells in measured columns B:P from Arkusz1 only."""
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        root = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    for row in root.findall(".//m:row", XML_NS):
        numeric = {}
        for cell in row.findall("m:c", XML_NS):
            value = cell.find("m:v", XML_NS)
            if value is not None and cell.get("t", "n") == "n":
                column = cell.get("r").rstrip("0123456789")
                numeric[column] = float(value.text)
        if all(column in numeric for column in "BCDEFGHIJKLMNOP"):
            data = dict(zip(COLS, (numeric[c] for c in "BCDEFGHIJKLMNOP"), strict=True))
            if not all(math.isfinite(v) for v in data.values()) or data["omega"] == 0:
                raise ValueError("invalid source observation")
            yield int(row.get("r")), data


def observations(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SUPPLEMENT_SHA256:
        raise ValueError("unexpected supplement bytes; no implicit data replacement")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows = []
        workbook_hashes = {}
        for quadrant in range(1, 5):
            name = f"SupplementaryMaterials/Results_Q{quadrant}.xlsx"
            blob = archive.read(name)
            workbook_hashes[name] = hashlib.sha256(blob).hexdigest()
            rows.extend((quadrant, n, d) for n, d in workbook_rows(blob))
    if len(rows) != 2084 or any(sum(q == k for q, _, _ in rows) != 521
                                for k in range(1, 5)):
        raise ValueError("incomplete four-quadrant source")
    return rows, workbook_hashes


def specification(source):
    text = source["pages"][0]["text"]
    equations = []
    for name, unit, prefix, expr in (
        ("psi_d", "V*s", "Direct d flux:", "(uq-R*iq)/omega"),
        ("psi_q", "V*s", "Direct q flux:", "(R*id-ud)/omega"),
        ("Te", "V*s*A", "Torque (Eq. 4):", "1.5*p*(psi_d*iq-psi_q*id)"),
    ):
        start = text.index(prefix)
        end = text.index("\n", start)
        equations.append(dict(name=name, unit=unit, expr=expr,
                              anchor=dict(page=1, start=start, end=end,
                                          sha256=hashlib.sha256(
                                              text[start:end].encode()).hexdigest())))
    return dict(schema="oeal.algorithm-spec/1", id="gierczynski-static-identification",
                source_sha256=source["source_sha256"], period_s=1,
                assumptions=["Independent operating points; index not elapsed time.",
                             "Nonzero frozen electrical speed, measured steady dq values."],
                inputs=dict(id="A", iq="A", ud="V", uq="V", omega="1/s", R="V/A"),
                parameters={"p": {"unit": "1", "value": 4}}, states={},
                equations=equations, outputs=dict(dflux="psi_d", qflux="psi_q", torque="Te"),
                updates={})


def holdout(rows, fluxes):
    """Withhold odd/odd nodes; only use corners at even/even nominal nodes."""
    grid = {}
    for (quadrant, row, d), flux in zip(rows, fluxes, strict=True):
        nominal_i, nominal_q = round(d["id"] / 10), round(d["iq"] / 10)
        key = quadrant, nominal_i, nominal_q
        if key in grid or max(abs(d["id"] - nominal_i * 10),
                              abs(d["iq"] - nominal_q * 10)) > 0.1:
            raise ValueError("invalid grid point")
        grid[key] = row, d, flux
    report = []
    for key, (row, d, truth) in grid.items():
        q, i, j = key
        if not (i % 2 and j % 2):
            continue
        corners = [(q, i + di, j + dj) for di in (-1, 1) for dj in (-1, 1)]
        if not all(c in grid for c in corners):
            continue
        values = [grid[c][2] for c in corners]
        p = tuple(sum(point[k] for point in values) / 4 for k in range(2))
        t = 6 * (p[0] * d["iq"] - p[1] * d["id"])
        report.append(dict(quadrant=q, sheet_row=row, nominal_d_a=10*i, nominal_q_a=10*j,
                           source_d_wb=truth[0], source_q_wb=truth[1],
                           predicted_d_wb=p[0], predicted_q_wb=p[1],
                           flux_error_wb=math.hypot(p[0]-truth[0], p[1]-truth[1]),
                           measured_torque_nm=d["corrected_torque"],
                           predicted_torque_nm=t,
                           training_rows=[grid[c][0] for c in corners]))
    return report


def rms(values):
    return math.sqrt(sum(v*v for v in values) / len(values))


def probe(path):
    rows, hashes = observations(path)
    source = ingest_source(SOURCE, citation=DOI, source_kind="transcription")
    spec = specification(source)
    document = generate_algorithm(spec, source)
    sequence = {"inputs": [{k: d[k] for k in spec["inputs"]} for _, _, d in rows]}
    columns, output, receipt = run_generated(document, source, sequence)
    dcol, qcol, tcol = [columns.index("output." + k) for k in ("dflux", "qflux", "torque")]
    fluxes = [(r[dcol], r[qcol]) for r in output]
    err_d, err_q, err_T, err_meas, wrong_sign, no_R = [], [], [], [], [], []
    records = []
    for (quadrant, row, d), r in zip(rows, output, strict=True):
        err_d.append(r[dcol] - d["dflux"])
        err_q.append(r[qcol] - d["qflux"])
        err_T.append(r[tcol] - d["torque"])
        err_meas.append(r[tcol] - d["corrected_torque"])
        wrong_sign.append(6 * (r[dcol]*d["iq"] + r[qcol]*d["id"]) - d["torque"])
        no_R.append(math.hypot(d["uq"]/d["omega"] - d["dflux"],
                               -d["ud"]/d["omega"] - d["qflux"]))
        records.append(dict(quadrant=quadrant, sheet_row=row, **d,
                            replay_d_wb=r[dcol], replay_q_wb=r[qcol], replay_torque_nm=r[tcol]))
    hold = holdout(rows, fluxes)
    if not hold:
        raise AssertionError("empty held-out set")
    metric = dict(
        flux_d_max_abs_wb=max(map(abs, err_d)), flux_q_max_abs_wb=max(map(abs, err_q)),
        workbook_torque_max_abs_nm=max(map(abs, err_T)), measured_torque_rms_nm=rms(err_meas),
        measured_torque_max_abs_nm=max(map(abs, err_meas)),
        reversed_q_sign_torque_rms_nm=rms(wrong_sign), omitted_R_flux_rms_wb=rms(no_R),
        holdout_count=len(hold), holdout_flux_rms_wb=rms([h["flux_error_wb"] for h in hold]),
        holdout_measured_torque_rms_nm=rms([
            h["predicted_torque_nm"]-h["measured_torque_nm"] for h in hold
        ]),
    )
    status = ("component_checks_passed" if
              max(metric["flux_d_max_abs_wb"], metric["flux_q_max_abs_wb"]) < 1e-12
              and metric["workbook_torque_max_abs_nm"] < 1e-9
              and metric["reversed_q_sign_torque_rms_nm"] > 10
              and metric["omitted_R_flux_rms_wb"] > 0.01 else "component_checks_failed")
    return dict(schema="oeal.gierczynski-static-identification/1", status=status,
                source_sha256=SUPPLEMENT_SHA256, source_url=SUPPLEMENT_URL,
                workbook_hashes=hashes, generated_algorithm=document, pipeline_receipt=receipt,
                metrics=metric, records=records, holdout=hold,
                scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
                blockers=["FEM reference surface/independent flux truth unavailable",
                          "author dynamic current trajectory and exact surface fit not recovered",
                          "no reviewed closed-loop model admission"],
                evidence_level="author_data_replayed")


def write_or_verify_report(result, output, *, verify_existing=False):
    payload = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2).encode()
    if verify_existing:
        if output.is_symlink() or not output.is_file() or output.read_bytes() != payload:
            raise ValueError("missing, linked or changed report")
    else:
        with output.open("xb") as stream:
            stream.write(payload)
    return hashlib.sha256(payload).hexdigest()


def ledger_receipt(result, output, ledger, *, verify_existing=False):
    """Store narrow replay receipt, never duplicate source rows or claim higher evidence."""
    report_sha256 = write_or_verify_report(result, output, verify_existing=True)
    receipt = dict(
        schema="oeal.gierczynski-replay-receipt/1", evidence_level="model_simulated",
        input_provenance=dict(kind="author_experimental", source_sha256=result["source_sha256"],
                              source_url=result["source_url"]),
        report_sha256=report_sha256,
        pipeline_receipt=result["pipeline_receipt"],
        metrics=result["metrics"], status=result["status"],
        scientific_acceptance=result["scientific_acceptance"],
        closed_loop_admission=result["closed_loop_admission"],
    )
    if ledger.is_symlink():
        raise ValueError("linked ledger directory")
    if not verify_existing:
        ledger.mkdir(parents=True, exist_ok=False)
    return record_ledger_object(ledger, receipt, verify_existing=verify_existing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("supplement", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ledger", type=Path, help="new directory for immutable replay receipt")
    parser.add_argument("--verify-existing", action="store_true",
                        help="replay and verify existing report and ledger without writing")
    args = parser.parse_args()
    if args.verify_existing and args.ledger is None:
        parser.error("--verify-existing requires --ledger")
    result = probe(args.supplement)
    write_or_verify_report(result, args.output, verify_existing=args.verify_existing)
    if args.ledger is not None:
        digest = ledger_receipt(result, args.output, args.ledger,
                                verify_existing=args.verify_existing)
        print("ledger_object_sha256:", digest)
    print(json.dumps(result["metrics"], indent=2))
    if result["status"] != "component_checks_passed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
