"""Exact Wrobel source metric table, objective and observer-weight arithmetic audit."""

import argparse
import hashlib
import json
import re
import subprocess
from decimal import Decimal
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.3390/en18236113"
PDF_SHA = "8345b083462ffa8d2d33f2b5dea4b4e3c4914bb245d3b9cdd42b2bd6de342997"
PDF_SIZE = 4145391
TEXT = (
    "Source Eq23: objective is the product of the two speed absolute-error sums plus penalty K. "
    "Printed K is zero at shaft torque <= upper bound, else proportional to the excess. "
    "Source Eq24 and Eq26 are mean absolute errors (confirmed visually). "
    "Eq25 is one or two-layer error divided by ideal error times 100; "
    "Eq27 is single observer error divided by multi observer error times 100. "
    "Eq19 is weighted sum, Eq21 requires three weights sum one. "
    "Eq22 divides raw weight by sum with printed upper index n."
)
VARS = ("motor_speed", "load_speed", "shaft_torque", "electromagnetic_torque")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def extract(path):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != PDF_SIZE:
        raise ValueError("exact unlinked Wrobel PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("Wrobel source digest differs")
    text = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw,
                          capture_output=True, check=True, timeout=20).stdout.decode()
    pages = text.split("\f")
    if len(pages) != 14 or "Table 1. Simulation results" not in pages[7] or (
            "Table 2. Simulation test 1" not in pages[8]):
        raise ValueError("Wrobel source page identity differs")
    return pages[7], pages[8]


def lines(p8, p9):
    s = p8.replace("−", "-")
    t = p9.replace("−", "-")
    tok = r"(\d+\.\d+)\s*×\s*10(-\d+)"
    row1 = re.compile(r"^\s*(ω1|ω2|ms|me)\s+" + tok + r"\s+" + tok
                      + r"\s+" + tok + r"\s+(\d+\.\d+)\s+(\d+\.\d+)\s+100\s*$", re.M)
    row2 = re.compile(r"^\s*(ω1|ω2|ms|mL)\s+" + tok + r"\s+" + tok
                      + r"\s+(\d+\.\d+)\s+100\s*$", re.M)
    rows1 = row1.findall(s)
    rows2 = row2.findall(t)
    if [r[0] for r in rows1] != ["ω1", "ω2", "ms", "me"]*3 or [
            r[0] for r in rows2] != ["ω1", "ω2", "ms", "mL"]:
        raise ValueError("Wrobel source table row inventory differs")
    return rows1, rows2


def model():
    h = sha(TEXT.encode())
    source = verify_source(dict(schema="oeal.paper-source/1", citation=DOI,
                                source_kind="transcription", source_sha256=h, extractor="utf8",
                                pages=[dict(page=1, text=TEXT, sha256=h)]))
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    expressions = {
        "percent": "100*num/den", "objective": "e1*e2+penalty",
        "weighted": "w1*x1+w2*x2+w3*x3", "sumweights": "w1+w2+w3",
    }
    eq = [dict(name=n, expr=e, unit="1", anchor=anchor) for n, e in expressions.items()]
    return compile_model(dict(
        schema="oeal.algorithm-spec/1", id="wrobel-metric-audit",
        source_sha256=h, period_s=.0005,
        assumptions=["Arithmetic table enumeration, not a time-domain controller.",
                     "Inputs are source MAE aggregates or synthetic counterexample values."],
        inputs={n: "1" for n in ("num","den","e1","e2","penalty","w1","w2","w3","x1","x2","x3")},
        parameters={}, states={}, updates={}, equations=eq,
        outputs={n: n for n in expressions}), source)


def run(m, **kwargs):
    defaults = dict(num=1., den=1., e1=0., e2=0., penalty=0.,
                    w1=0., w2=0., w3=0., x1=0., x2=0., x3=0.)
    return m.step(defaults | kwargs)["outputs"]


def dec(mant, exponent):
    return Decimal(mant).scaleb(int(exponent))


def interval(x):
    half = Decimal("0.5").scaleb(x.as_tuple().exponent)
    return x-half, x+half


def ratio(m, a, b, printed):
    al, ah = interval(a)
    bl, bh = interval(b)
    low, high = 100*al/bh, 100*ah/bl
    pl, ph = interval(printed)
    native = run(m, num=float(a), den=float(b))["percent"]
    independent = float(100*a/b)
    gap = abs(native-independent)
    if gap > 1e-10:
        raise ValueError("source ratio native/decimal differs")
    return dict(recomputed_percent=native, printed_percent=float(printed),
                rounding_interval_percent=[float(low), float(high)],
                rounding_compatible=max(low, pl) <= min(high, ph), independent_gap_pp=gap)


def source_audit(p8, p9):
    m = model()
    a, b = lines(p8, p9)
    records = []
    estimator = []
    for j, row in enumerate(a):
        _, x, xe, y, ye, z, ze, printed1, printed2 = row
        s, t, i = dec(x,xe),dec(y,ye),dec(z,ze)
        sl, sh = interval(s)
        tl, th = interval(t)
        # Intervention vs single, not ratio to the ideal baseline.
        records.append(dict(test=j//4+1, variable=VARS[j%4],
                            two_layer_vs_single_percent=float(100*t/s),
                            two_layer_strictly_better_over_rounding=th < sl,
                            two_layer_strictly_worse_over_rounding=tl > sh,
                            single_vs_ideal=ratio(m,s,i,Decimal(printed1)),
                            two_layer_vs_ideal=ratio(m,t,i,Decimal(printed2))))
    for j, row in enumerate(b):
        _, x, xe, y, ye, printed = row
        s, t = dec(x,xe), dec(y,ye)
        estimator.append(dict(variable=(*VARS[:3],"load_torque")[j],
                              error_reduction_percent=float(100*(s-t)/s),
                              single_vs_two_layer=ratio(m,s,t,Decimal(printed))))
    all_ratios = [v[k] for v in records for k in ("single_vs_ideal","two_layer_vs_ideal")]
    all_ratios += [v["single_vs_two_layer"] for v in estimator]
    return dict(
        source_table1=records, source_table2=estimator,
        native_ratio_evaluations=len(all_ratios),
        ratio_reference_max_pp=max(v["independent_gap_pp"] for v in all_ratios),
        printed_ratio_rounding_compatible=sum(v["rounding_compatible"] for v in all_ratios),
        table1_two_layer_better=sum(v["two_layer_strictly_better_over_rounding"] for v in records),
        table1_two_layer_worse=sum(v["two_layer_strictly_worse_over_rounding"] for v in records),
        table2_two_layer_better=sum(v["error_reduction_percent"]>0 for v in estimator),
    )


def negatives():
    m = model()
    # Eq23a product favors zero error on one axis even if the other error is high;
    # stand-alone ranking witness, not actual feasible control trajectories.
    products = [run(m,e1=a,e2=b)["objective"] for a,b in ((0,30),(1,1),(30,0))]
    # Eq23b source printed positive-only penalty, even absolute upper bound
    # comparison is separate from source MPC's hard +/- torque constraints.
    penalty = []
    for s in (-3., -1.5, 1.5, 3.):
        literal = max(0.,s-1.5)
        symmetric = max(0.,abs(s)-1.5)
        penalty.append(dict(shaft_torque_pu=s,
                            printed_cost=run(m,penalty=literal)["objective"],
                            symmetric_cost=run(m,penalty=symmetric)["objective"]))
    # Eq22 upper index n could denote total number of observers, or current
    # weight index if read literally as variable; only all-three matches Eq21.
    raw = [1.,2.,3.]
    fixed = [v/sum(raw) for v in raw]
    prefix = [v/sum(raw[:i+1]) for i,v in enumerate(raw)]
    def weight_sum(w):
        return run(m,w1=w[0],w2=w[1],w3=w[2])["sumweights"]
    # Individual error traces decay; unconstrained signed normalised weights
    # can grow and amplify one. This is not Eq20 author weight reconstruction.
    witness = []
    for j in range(11):
        x = .75**j
        w = 2.**j
        wnorm = [w,1.-w,0.]
        y = run(m,w1=wnorm[0],w2=wnorm[1],w3=wnorm[2],x1=x)
        positive = run(m,w1=fixed[0],w2=fixed[1],w3=fixed[2],x1=x)
        if abs(y["weighted"]-1.5**j)>1e-10 or y["sumweights"]!=1.:
            raise ValueError("Wrobel signed weight witness differs")
        witness.append(dict(k=j, individual_error=x, signed_weighted_error=y["weighted"],
                            convex_weighted_error=positive["weighted"]))
    return dict(
        source_product_objective_cases=products,
        source_one_sided_penalty_cases=penalty,
        eq22_all_three_weight_sum=weight_sum(fixed),
        eq22_prefix_index_weight_sum=weight_sum(prefix),
        signed_weight_sum_alone_cases=witness,
    )


def audit(pdf):
    p8,p9 = extract(pdf)
    r = source_audit(p8,p9)
    r.update(negatives())
    r.update(paper_doi=DOI, source_pdf_sha256=PDF_SHA, source_pages=13,
             source_metric_pages=[8,9], source_equation_page=6,
             source_transcription_sha256=sha(TEXT.encode()),
             native_model_sha256=document_hash(model().description),
             source_raw_measurement_rows=0, source_fig4_5_simulation_run=False,
             full_paper_acceptance=False, hardware_acceptance=False)
    return r


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    raw=canonical(audit(a.pdf))
    if a.verify_only:
        if a.out.read_bytes()!=raw:
            raise ValueError("Wrobel reviewed aggregate differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__=="__main__":
    main()
