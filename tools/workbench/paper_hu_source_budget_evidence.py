"""Private Hu FSCD timing/arithmetic evidence; not firmware or WCET validation."""

import json
import math
from pathlib import Path

from oeal.ir import document_hash
from tools.workbench.paper_lc_evidence import _digest, _file, require

DOI = "10.1109/tte.2025.3619989"
ENTRY = "benchmarks/hu_source_budget.py"
CODE_SHA = "24661d5c961a1e82e6b12270b2294218f2f1be6ea179d8a31b7319bdc3be347d"
RESULT_SHA = "60dcb633f516a11ea9672aab9ffc71fbca844ed947259fd2e7277e1a7d13869e"
PDF_SHA = "785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6"
MODEL_SHA = "ac13098a312ab07599b7a6a8dab7b6c3c63f5d0acc2a873384622cb9229e4d6e"
TEXT_SHA = "127269a7f2f4da23c01d490844eed43dcdddbea3b53aa2bb1dfa54f14e16f4d2"
ROW_SHA = "08fc0c7d0ccc293f6a59c8fc68e5895ba403242652865cbb35b0de311fb30095"
MANIFEST_SHA = "7277f2d041fe05ee2ae5e2233f304862ad116179627bfdca576bb2a4beafadf6"
ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ENTRY: CODE_SHA,
    "benchmarks/hu_fig13_source_holdout.py":
        "aae483cc9eda215139175bfbaee5a5ae42acccd6a1a8566dbb7e5f99889a8172",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
TIMES=[6.95,7.52,8.05,8.51,9.07,9.63,10.2,10.7,11.3,11.8]


def _bind(historical,manifest):
    # This accepts the raw bundled manifest row; the caller independently
    # validates the public catalog projection and must append to the prior Fig13 panel.
    require(type(historical) is dict and historical.get("doi")==DOI
            and historical.get("group")=="A" and historical.get("in_fixed_24")==1
            and document_hash(historical)==ROW_SHA,"reviewed Hu fixed24 identity differs")
    require(type(manifest) is dict and manifest.get("doi")==DOI
            and manifest.get("intake_cohort")=="fixed24"
            and document_hash(manifest)==MANIFEST_SHA,"reviewed Hu Fig13 manifest differs")


def _close(x,y):
    return type(x) in (int,float) and math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-10)


def _validate(r):
    require(r["paper_doi"]==DOI and r["source_pdf_sha256"]==PDF_SHA
            and r["source_pdf_kind"]=="accepted_manuscript" and r["source_pages"]==12
            and r["source_clock_MHz"]==200 and r["source_proposed_fixed_sample_hz"]==10000
            and r["source_conventional_execution_assumed_us"]==6.95
            and r["source_timing_model"]=="Th=Tsw/2; Ts=n*Th; Tc=m*Th"
            and r["native_model_sha256"]==MODEL_SHA and r["source_transcription_sha256"]==TEXT_SHA
            and r["source_raw_measurement_rows"]==0
            and all(r[k] is False for k in ("author_firmware_run","wcet_measured",
                                            "full_paper_acceptance","hardware_acceptance")),
            "Hu budget source or scope differs")
    a=r["source_THD_table3"]
    require([(v["fsw_hz"],v["n"],v["m"],v["source_THD_percent"]) for v in a]==[
        (fsw,n,m,thd) for fsw,ts in ((25000,[2.03,1.98,2.,1.99]),(10000,[4.16,4.14,4.13,4.11]))
        for (n,m),thd in zip(((2,1),(4,2),(5,2),(10,2)),ts,strict=True)],
        "Hu source THD inventory differs")
    for v in a:
        t=TIMES[v["n"]-1]
        require(v["fs_hz"]*v["n"]==2*v["fsw_hz"] and v["average_algorithm_time_us"]==t
                and _close(v["derived_load_percent"],t*v["fs_hz"]/10000)
                and _close(v["average_service_slack_us"],v["m"]*500000/v["fsw_hz"]-t),
                "Hu Table III arithmetic differs")
    b=r["source_average_exec_table4"]
    require([(v["n"],v["source_average_us"]) for v in b]==list(enumerate(TIMES,1)),
            "Hu Table IV inventory differs")
    for v in b:
        n=v["n"]
        t=v["source_average_us"]
        require(v["fsw_hz"]==5000*n and v["proposed_fs_hz"]==10000
                and _close(v["source_equivalent_mean_cycles"],t*200)
                and _close(v["conventional_one_per_cycle_load_percent"],6.95*n/2)
                and _close(v["conventional_two_per_cycle_load_percent"],6.95*n)
                and _close(v["proposed_derived_load_percent"],t),
                "Hu average-load arithmetic differs")
    f=r["source_fig16_marker_comparison"]
    require([(v["n"],v["series"]) for v in f]==[
        (n,k) for n in range(1,11) for k in ("conventional","proposed")]
        and r["source_fig16_marker_evaluations"]==20
        and r["source_fig16_markers_within_geometry_guard"]==20
        and _close(r["geometry_guard_pp"],.784896428627034)
        and r["conventional_one_per_cycle_within_guard"]==0,"Hu Fig16 marker identity differs")
    one=[]
    both=[]
    for v in f:
        n=v["n"]
        expect=6.95*n if v["series"]=="conventional" else TIMES[n-1]
        require(_close(v["derived_table_load_percent"],expect)
                and _close(v["abs_difference_pp"],abs(v["source_display_load_percent"]-expect))
                and v["abs_difference_pp"]<=r["geometry_guard_pp"]
                and v["within_geometry_guard"] is True,"Hu Fig16 center comparison differs")
        both.append(v["abs_difference_pp"])
        if v["series"]=="conventional":
            gap=abs(v["source_display_load_percent"]-6.95*n/2)
            require(_close(v["one_per_cycle_diff_pp"],gap) and gap>r["geometry_guard_pp"],
                    "Hu one-per-cycle counterexample differs")
            one.append(gap)
        else:
            require(v["one_per_cycle_diff_pp"] is None,"Hu Fig16 proposed label differs")
    require(_close(max(both),r["source_fig16_marker_max_difference_pp"])
            and max(both)<.05 and _close(max(one),r["conventional_one_per_cycle_max_difference_pp"])
            and abs(max(one)-34.75)<.01,"Hu Fig16 comparison summary differs")
    epochs=r["conditional_epoch_cases"]
    require([(v["n"],v["m"],v["synthetic_overhead_us"]) for v in epochs]==[
        (n,m,o) for n in range(1,11) for m in range(1,n+1) for o in (0.,2.,5.)],
        "Hu conditional slot inventory differs")
    counts={"0.0":0,"2.0":0,"5.0":0}
    for v in epochs:
        n,m,o=v["n"],v["m"],v["synthetic_overhead_us"]
        deadline=100*m/n
        slack=deadline-TIMES[n-1]-o
        require(v["fsw_hz"]==5000*n and _close(v["average_service_deadline_us"],deadline)
                and _close(v["average_service_slack_us"],slack)
                and v["average_meets_deadline"] is (slack>=0),
                "Hu conditional mean-service scope differs")
        if slack<0:
            counts[str(o)]+=1
    require(counts==r["average_service_deadline_negative_counts"]=={"0.0":2,"2.0":3,"5.0":4}
            and r["native_budget_evaluations"]==203
            and 0<=r["native_budget_reference_max"]<1e-9,"Hu timing budget counters differ")
    return r


def load_hu_budget_projection(result_path,result_sha,source_pdf,historical_row,manifest_row):
    _bind(historical_row,manifest_row)
    require(result_sha==RESULT_SHA,"reviewed Hu budget result required")
    p=Path(result_path).absolute()
    raw=_file(p.parent,p.name).read_bytes()
    require(_digest(raw)==RESULT_SHA,"Hu budget result bytes differ")

    def unique(items):
        out={}
        for k,v in items:
            require(k not in out,"duplicate Hu budget JSON key")
            out[k]=v
        return out

    r=json.loads(raw,object_pairs_hook=unique)
    require(type(r) is dict and
            (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()==raw,
            "noncanonical Hu budget aggregate")
    _validate(r)
    # Exact accepted manuscript is slightly above shared 4 MiB cap. The
    # exception is bounded to this exact 4,287,763-byte source.
    pdf=Path(source_pdf).absolute()
    require(pdf.is_file() and pdf.resolve()==pdf and pdf.stat().st_size==4287763,
            "Hu exact unlinked manuscript required")
    with pdf.open("rb") as f:
        data=f.read(4287764)
    require(len(data)==4287763 and _digest(data)==PDF_SHA,"Hu manuscript identity differs")
    for name,digest in PINS.items():
        require(_digest(_file(ROOT,name).read_bytes())==digest,"Hu budget implementation differs")
    return dict(report=r,result_sha=RESULT_SHA,code_sha=CODE_SHA)


def render_local_hu_budget(p):
    r=p["report"]
    parts=[
        '<section class="local-paper-evidence" data-local-evidence="hu-timing-budget">',
        '<h4>Hu FSCD · 表III/IV、Fig.16 原图算术与计算截止时限核对</h4>',
        '<p>精确12页机构收录录用稿，与已保留Fig.13响应实验独立。'
        '原作者报告的电流THD、平均执行时间、图中负载标记与本地计算分开；'
        '未执行原作者固件、硬件或WCET测量，不分发原图或原始记录。</p>',
        f'<p>源稿SHA-256 <code>{PDF_SHA}</code><br>审核代码 <code>{CODE_SHA}</code><br>'
        f'原生模型 <code>{MODEL_SHA}</code><br>派生结果 <code>{RESULT_SHA}</code></p>',
        '<h5>原作者表III：开关、采样率与相电流THD</h5>',
        '<p>两开关频率各四组(n,m)，采样率满足 n·fs=2·fsw。'
        '25kHz 的THD为1.98–2.03%，10kHz 为4.11–4.16%，'
        '各组显示跨度0.05个百分点。不是本次OEAL重放的THD。</p>',
        '<table><thead><tr><th>fsw Hz</th><th>(n,m)</th><th>fs Hz</th><th>源THD %</th>'
        '<th>派生平均计算负载 %</th></tr></thead><tbody>',
    ]
    for v in r["source_THD_table3"]:
        parts.append(f'<tr><td>{v["fsw_hz"]}</td><td>({v["n"]},{v["m"]})</td>'
                     f'<td>{v["fs_hz"]}</td><td>{v["source_THD_percent"]:.2f}</td>'
                     f'<td>{v["derived_load_percent"]:.3f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<h5>原作者表IV及Fig.16：平均执行时间与两种基准解释</h5>',
        '<p>200 MHz TMS320F28388D，n=1至10对应6.95至11.8 µs平均执行时间。'
        '图16固定提出方法fs=10 kHz；常规方法每次假定6.95 µs。'
        '源码运行次数和时隙定义不是本文实测，常规一次/完整开关周期与两次/周期分别计算。</p>',
        '<table><thead><tr><th>fsw kHz</th><th>平均时间 µs</th><th>提出 %</th>'
        '<th>常规一次/周期 %</th><th>常规两次/周期 %</th></tr></thead><tbody>',
    ]
    for v in r["source_average_exec_table4"]:
        parts.append(f'<tr><td>{v["fsw_hz"]/1000:.0f}</td>'
                     f'<td>{v["source_average_us"]:.2f}</td>'
                     f'<td>{v["proposed_derived_load_percent"]:.3f}</td>'
                     f'<td>{v["conventional_one_per_cycle_load_percent"]:.3f}</td>'
                     f'<td>{v["conventional_two_per_cycle_load_percent"]:.3f}</td></tr>')
    parts += [
        '</tbody></table>',
        '<p>源Fig.16的20个矢量标记与提出10kHz及常规两次/周期计算全部相容，'
        f'中心最大差 {r["source_fig16_marker_max_difference_pp"]:.4f} 个百分点，'
        f'几何保护 {r["geometry_guard_pp"]:.4f} 个百分点。'
        '常规一次/周期解释0/10相容，50kHz 最大差34.750个百分点；'
        '分别得到常规34.75%/69.50%，提出11.8%。'
        '这是图形与表格的对照，而非独立硬件负载测量或对作者错误的判断。</p>',
        '<h5>平均计算负载不等同于局部截止时限</h5>',
        '<p>原生203次算术计算与独立Decimal最大差 '
        f'{r["native_budget_reference_max"]:.3e}；165组条件时隙检验。'
        '固定Ts=100µs，Th=Ts/n，截止mTh；'
        '额外开销人为取0/2/5µs，各55组，平均截止不满足分别2/3/4组。'
        'n=10、fsw=50kHz时，11.8µs平均占11.8% CPU，'
        '但m=1的10µs局部时隙短1.8µs；m=2的20µs平均余量8.2µs。'
        '平均时间不包含全部ADC、ISR与PWM装载延迟，也不是WCET保证。'
        '不推断作者实际选择这些时隙或漏装载。</p>',
        '<p>0行作者原始测量；不宣称完整论文或硬件验收。</p>',
        '</section>',
    ]
    return "".join(parts)
