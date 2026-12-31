"""Exact MathWorks workbook Decimal span diagnostic; no torque fit or replay."""
import argparse
import hashlib
import io
import json
import os
import secrets
import stat
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom
from benchmarks import tulupov_cross_machine_timing as prior

ROOT = Path(__file__).resolve().parents[1]
PRIOR_SHA = "9c0e3c7795a3f5c96a88c2f5d61a958543ea4a14f720d26c9ae8a22f9518d871"
PRIOR_CODE_SHA = "a0a966b8097e1301d9d811f9e691580ad458fa873d9860241299ab4018dbcbad"
WORKBOOK = "data/MathWorks_dataset.xlsx"
WORKBOOK_SHA = "0375610e7ecf7e668e55314fe7c77c84dfad0b40fcaa9e71beedd42568c9c01e"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
D = Decimal


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root, old_result):
    path = Path(old_result).absolute()
    if path.resolve() != path or not path.is_file() or path.stat().st_size != 20361:
        raise ValueError("exact prior reviewed aggregate required")
    raw = path.read_bytes()
    if sha(raw) != PRIOR_SHA:
        raise ValueError("prior result digest differs")
    if sha(Path(prior.__file__).read_bytes()) != PRIOR_CODE_SHA:
        raise ValueError("reviewed prior runner differs")
    r = json.loads(raw)
    assets = prior.assets(root)
    manifest, files = prior.source_manifest(assets)
    if manifest != r["source"]["member_manifest"] or sha(files[WORKBOOK]) != WORKBOOK_SHA:
        raise ValueError("reviewed release manifest differs")
    return files[WORKBOOK], json.loads(raw, parse_float=D), r["source"]


def workbook_rows(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        book = ET.fromstring(z.read("xl/workbook.xml"))
        if [s.get("name") for s in book.findall(".//s:sheet", NS)] != ["Sheet1"]:
            raise ValueError("workbook sheet differs")
        strings = ET.fromstring(z.read("xl/sharedStrings.xml"))
        headers = ["".join(x.itertext()) for x in strings.findall("s:si", NS)]
        tree = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        rows = tree.findall(".//s:row", NS)
        if len(rows) != 963:
            raise ValueError("workbook row count differs")
        header = [headers[int(c.findtext("s:v", namespaces=NS))] for c in rows[0]]
        if header != ["I_d", "I_q", "Psi_d", "Psi_q", "Trq_msr"]:
            raise ValueError("workbook header differs")
        out = []
        for i, row in enumerate(rows[1:], 2):
            if row.get("r") != str(i) or [c.get("r") for c in row] != [
                f"{col}{i}" for col in "ABCDE"
            ] or any(c.find("s:f", NS) is not None for c in row):
                raise ValueError("workbook original row identity differs")
            values = [D(c.findtext("s:v", namespaces=NS)) for c in row]
            if not all(v.is_finite() for v in values):
                raise ValueError("nonfinite numeric cell")
            out.append((i, values[0], values[1], values[4]))
    return out


def nearest(v, stride):
    return (v/stride).to_integral_value(rounding=ROUND_HALF_EVEN)*stride


def summary(points, numerator, exact, printed):
    if not points:
        return dict(count=0, minimum=None, maximum=None, span_Nm=None,
                    nrmse_percent=None, matches_exact_numerator=False,
                    possible_with_printed_numerator=False)
    lo, hi = min(t for _,t in points), max(t for _,t in points)
    span = hi-lo
    if span <= 0:
        raise ValueError("zero torque span")
    nrmse = 100*numerator/span
    return dict(count=len(points), minimum=str(lo), maximum=str(hi), span_Nm=str(span),
                minimum_row=[i for i,t in points if t == lo],
                maximum_row=[i for i,t in points if t == hi],
                nrmse_percent=str(nrmse), matches_exact_numerator=exact[0]<=span<=exact[1],
                possible_with_printed_numerator=printed[0]<=span<=printed[1])


def diagnostic(rows, old):
    numerator = old["test"]["rmse_Nm"]
    if numerator != D("1.9773867927744682") or old["printed"][3:5] != [D("1.977"),D(".696")]:
        raise ValueError("prior numerator/display identity differs")
    with localcontext() as ctx:
        ctx.prec = 60
        exact = (100*numerator/D(".6965"),100*numerator/D(".6955"))
        printed = (100*D("1.9765")/D(".6965"),100*D("1.9775")/D(".6955"))
        quadrant = [r for r in rows if r[1]<=0 and r[2]>=0]
        filtered = [r for r in quadrant if abs(r[3])>=1]
        binned = [(r,nearest(r[1],D(5)),nearest(r[2],D(40))) for r in filtered]
        d_error = [abs(r[1]-d) for r,d,q in binned]
        q_error = [abs(r[2]-q) for r,d,q in binned]
        kept = [(r,d,q) for r,d,q in binned if abs(r[1]-d)<=5 and abs(r[2]-q)<=20]
        membership = defaultdict(list)
        for _r,d,q in kept:
            membership[q].append(d)
        allowed = {q for q,ds in membership.items() if len(ds)>=10 and len(set(ds))>=5}
        retained = [(r,d,q) for r,d,q in kept if q in allowed]
        test = np.random.default_rng(42).random(len(retained)) < .2
        train = [v for v,flag in zip(retained,test,strict=True) if not flag]
        held = [v for v,flag in zip(retained,test,strict=True) if flag]
        grid = defaultdict(list)
        for r,d,q in train:
            grid[q,d].append(r[3])
        means = [(f"{q},{d}", sum(v)/len(v)) for (q,d),v in sorted(grid.items())]
        def pts(a):
            return [(r[0],r[3]) for r in a]
        scopes = {
            "raw_all": pts(rows), "documented_current_quadrant": pts(quadrant),
            "documented_abs_torque_ge1": pts(filtered),
            "documented_bin_tolerance": pts([r for r,d,q in kept]),
            "documented_all_retained": pts([r for r,d,q in retained]),
            "documented_train_rows": pts([r for r,d,q in train]),
            "documented_test_rows": pts([r for r,d,q in held]),
            "documented_train_grid": means,
            # Source Eq NRMSE_span does not specify this convention.
            "alternative_raw_positive_torque": pts([r for r in rows if r[3]>0]),
        }
        values = {k:summary(v,numerator,exact,printed) for k,v in scopes.items()}
        if ([len(rows),len(quadrant),len(filtered),len(kept),len(retained),len(train),len(held),
             len(means)] != [962,962,917,917,917,716,201,577]
                or abs(D(values["documented_all_retained"]["span_Nm"])-
                       old["all_retained_torque_span_Nm"]) > D("1e-10")
                or abs(D(values["raw_all"]["span_Nm"])-old["raw_workbook_torque_span_Nm"])
                > D("1e-10")):
            raise ValueError("prior row/span identity differs")
        return dict(prior_rmse_Nm=str(numerator), printed_nrmse_percent=".696",
                    exact_numerator_compatible_span_Nm=list(map(str,exact)),
                    printed_numerator_conservative_span_Nm=list(map(str,printed)),
                    max_d_bin_error_A=str(max(d_error)), max_q_bin_error_A=str(max(q_error)),
                    q_half_bin_ties=sum(v==20 for v in q_error),
                    d_half_bin_ties=sum(v==D("2.5") for v in d_error),
                    bins_total=len(membership), bins_qualified=len(allowed),
                    stages=values, alternative_is_source_confirmed=False,
                    prior_heldout_fit_repeated=False, native_replayed=False)


def replay(root, old_result):
    workbook, old, source = pinned(root,old_result)
    result = diagnostic(workbook_rows(workbook),old["table5"]["MathWorks"])
    return dict(doi=old["doi"],data_doi=old["data_doi"],source=source["assets"],
                workbook_sha256=WORKBOOK_SHA,prior_result_sha256=PRIOR_SHA,
                prior_runner_sha256=PRIOR_CODE_SHA,
                runner_sha256=sha(Path(__file__).read_bytes()),
                original_numerical_acceptance=False, independent_hardware=False, **result)


def checked_output(path, source_root, verify_only):
    path = atom.checked_output(path, ROOT, verify_only)
    return atom.checked_output(path, source_root, verify_only)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root",type=Path)
    p.add_argument("prior_result",type=Path)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    a = p.parse_args(argv)
    path = checked_output(a.output,a.source_root,a.verify_only)
    with atom.output_directory(path) as fd:
        raw = (json.dumps(replay(a.source_root,a.prior_result), sort_keys=True,
                          indent=2,allow_nan=False)+"\n").encode()
        checked_output(path,a.source_root,a.verify_only)
        atom.same_parent(path,fd)
        if a.verify_only:
            f=os.open(path.name,os.O_NOFOLLOW|os.O_NONBLOCK|os.O_RDONLY,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("exact existing result differs")
            return
        name=".tulupov-span-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            checked_output(path,a.source_root,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__ == "__main__":
    main()
