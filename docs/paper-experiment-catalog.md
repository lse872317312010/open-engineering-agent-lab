# Paper experiment entrypoints (read-only catalog)

For the optional selected-case LC local evidence panel, see
[the LC evidence integrity boundary](paper-lc-local-evidence.md).

The catalog is a deterministic routing projection of the reviewed entrypoints in
a reviewed base snapshot. Each entrypoint SHA pins its reviewed bytes,
including additions relative to that base; the catalog is not a claim that
every entrypoint existed at the earlier base commit. It does not replace the
paper discovery queue, the fixed24 / classic36 historical inventory, the model
compiler, studies, or evidence ledger. Its row count is **not** a coverage or
acceptance count.

From a trusted checkout (or installed OEAL package for metadata only):

```sh
PYTHONPATH=src:. python -m oeal paper-experiments
PYTHONPATH=src:. python -m oeal paper-experiments --doi 10.1109/41.564157
PYTHONPATH=src:. python -m oeal paper-experiments --queue /private/queue.json
```

A supplied queue must be a valid `paper-discover` queue, not a hand-written
list of candidates. Its existing batches and hashes are checked by the same
queue validator. The catalog joins by normalized DOI, preserves queue metadata
only, and keeps unmatched reviewed entries (including Leggate's classic
1.3). Standalone mode needs no queue. Historical cohort pointers are read-only:
follow their documented `benchmarks.paper_inventory` lookups for canonical
scientific state; this projection does not change old PDF or model gates.

Each row gives source status, documented scope/remaining gate, rights, local
input prerequisites, existing benchmark module and argument vector, a pinned
entrypoint-file SHA-256 from the reviewed base, documentation, and expected
artifact names. The entrypoint descriptor's content hash is deterministic.
Its byte pin identifies the entrypoint file, not every imported dependency or
the execution environment. Compare the file to the expected hash and review
its documented source/receipt checks before running. The command vectors use
placeholder tokens, not substitutions or shell syntax. The catalog does not
run them, open caller source data, download anything, import author code,
inspect private files, or produce a benchmark receipt. Benchmarks require the
repo checkout and their documented dependencies.

- **Bundled:** documented executable uses repo-contained code/transcriptions,
  not a claim of original author data or successful execution.
- **Operator local:** exact sources and rights must be supplied and checked by
  the existing benchmark. CREATOR remains CC BY-NC 4.0 private research only;
  Kurniawan's hardware permission is not the data license.
- **Blocked:** metadata/source evidence can be listed, but no command or
  expected artifact is offered. OpenMCT is blocked even in a discovery queue.

Read each linked document for input format, replay/verify semantics, output
restrictions, failure retention and numerical scope. Shared delay-suite
commands are one invocation covering multiple separate DOIs; do not execute
the same command once for each row. Existing CLI-published LC and SCARA
view/ledger outputs provide their actual model topology and evidence, not a
synthetic aggregate topology. Until a specific verified local receipt is
inspected, evidence remains `not_loaded_or_verified`.

The four experimental gates and scientific acceptance are never elevated by
this catalog. Exact online text (Leggate/Albu) is deliberately distinct from
a raw exact PDF digest, and private-author data readiness is never inferred.

## Offline human-facing view

The same catalog is the only capability authority for the offline projection:

```sh
PYTHONPATH=src:. python -m oeal paper-experiments --queue /local/queue.json > /local/catalog.json
PYTHONPATH=src:. python -m tools.workbench.paper_experiments \
  --catalog /local/catalog.json --output /fresh/paper-experiments.html
```

The view distinguishes all three cohorts and every gate; it displays
queue joins as metadata only. It validates the saved catalog against the
reviewed manifest, escapes labels, does not run commands or load private
receipts, and never invents unrepresented model topology or signals.
Use the actual benchmark-published model view and evidence objects when
the operator has verified them. A saved catalog from a different manifest
must be rendered with its corresponding reviewed checkout.

To combine the original 24 fixed and 36 classic papers with the current frontier
papers, append `--include-historical` to the HTML projection. It reads the
canonical pinned inventories, preserves all 240 historical gate values, and
embeds the seventeen overlapping catalog supplements without counting them twice.
The metadata candidates are a separate count and appear only when the
catalog joins the verified local discovery fixtures. The original classic
raw-PDF status remains separate from additional online-text observations.

Paper article fragment identifiers are stable across catalog insertions,
historical list reordering, and classic source-pointer corrections. Fixed
and frontier rows encode their normalized DOI losslessly as lowercase ASCII
hex with a cohort prefix; classic rows use the immutable roster identifier.
An overlapping supplement uses the same canonical article identity in the
standalone and combined views, never a second nested bookmark. Earlier
position-based fragment identifiers (such as `#paper-0` and
`#historical-fixed24-0`) are deliberately not redirected because their
identity may have changed. Group navigation fragments are unchanged.

The existing A/B replay pins the scientific CLI source and downstream
reviewed evidence inventories. The new read-only command is routed through
a thin package entrypoint; all previous commands are delegated to the
unchanged scientific CLI. No historical source digest, threshold, or trace
layout is replaced. The installed `oeal` command and `python -m oeal`
use the same router.

### Dec 30 archive-to-entrypoint consolidation

The six previously archived frontier scopes now each have a reviewed bounded
entrypoint: Wan voltage-hold overmodulation, Wen offline RLS, Li FCS-MPCC,
Zhu sixth-harmonic compensation, Sarigiannidis field weakening and Zhao
voltage compensation. The 29 catalog identities are unchanged; the number
of documented repository entries is 14, operator-local entries 9, and
entries without a callable benchmark 6. The 84-paper workbench and 67
metadata candidates are separate counts. These conditional experiments
retain all negative cases and are not full original numerical or hardware
acceptance. Commands only route to reviewed modules; the catalog remains
read-only and non-executing.


### Dec 30 source-first experimental intake

The current inventory includes 32 frontier identities, with original 24 fixed
and 36 classic rows unchanged (92 total); 75 deduplicated discovery candidates
remain a separate metadata quantity. The 41 reviewed catalog entries include
16 bundled, 20 operator-local and 5 blocked or archival-only identities.
The new callable diagnostic scopes are:

- Albu stiffness: source-transcribed fixed-point and stability checks, plus
  60,000 native simulation steps; unstable and singular branches retained.
- Lizarraga PID: 20 exact local measured DC-motor rejection logs; independent
  author objective replay, not successful position control or a PMSM model.
- Kotov backlash: exact local telemetry, private-input acknowledgment and
  rejected windows retained; no public redistribution or hardware acceptance.
- Mai FEM map: source-pinned angle holdout and compiled voltage expressions,
  not an independently validated FEM or dynamic ILC/NN controller. The linked
  energy-admission diagnostic retains coenergy/gauge residuals and blocks
  the angular dynamic plant.
- Bacha inverter fault data: 10,892 raw records, exact acquisition log and
  author feature checks; invalid bus voltage and timestamp/singularity
  evidence retained. No dynamic current-loop or independent hardware claim.

These entries do not alter historical scientific gates. Source files stay
operator-local and must satisfy the individual documentation and pins.
The frontier fixture list includes the explicitly named initial fixture and
the sorted dated wave fixtures; the renderer fails closed unless the reviewed
catalog and discovery DOI sets agree.

The source-first identity check also corrects the canonical pointers of
classic IDs 5.3, 7.2 and 7.5. The IEEE/ASME target DOIs are distinct from the
related 1990 IEEJ article, third-party IEEE metadata page and NASA record;
the original links and source-screen rationale are preserved here:
[JST 5.3 bibliography](https://jglobal.jst.go.jp/en/detail?JGLOBAL_ID=200902047445817579),
[related IEEJ article](https://doi.org/10.1541/ieejias.110.1171),
[7.2 old third-party pointer](https://www.researchgate.net/publication/3872951_Resonant_load_control_methods_for_industrial_servo_drives),
[7.5 related NASA report](https://ntrs.nasa.gov/citations/19900020564).
All three exact-source, model, publication and hardware gates remain pending;
no full text was acquired in this identity correction.

The fixed24 Xiang supplement now provides a local Fig.13/14 source-figure
calibration diagnostic, not a new paper identity or promoted historical
scientific gate. See `docs/frontier-xiang-figures.md` for image identity,
digitization uncertainty, nominal-condition mismatch and unavailable FFNN
weights/measurement traces. Historical supplements remain counted once.

The He fixed24 supplement audits displayed activation envelopes in four
published experimental rasters, including unresolved asynchronous plot
alignment. It cannot establish hardware timing or FFRLS initialization.
The new Kaufmann/Kozovsky paper entry uses two exact author 10 kHz records
to compare native dq conversion and literal/physical RMS window meanings;
the duration and speed mismatches remain visible. Neither diagnostic admits
a complete plant or grants hardware acceptance.

The Gao classic 6.2 supplement adds the distinct Fig.2 held plotted-branch
diagnostic with an exact authorized PDF; positive/negative marks are from
the same original acquisition rather than independent hardware. Its
conservative digitization interval overlap is retained.

- [Operator-local SCARA static evidence projection](paper-scara-local-evidence.md).

Ferkl's recent dual-servo preload paper is included as a source-transcribed
local three-inertia graph benchmark. It uses existing OEAL RK4 and an
independent FRF reference while preserving wrong-channel normalization,
frequency grid, dwell and finite-excitation failure evidence.

The fixed24 Sun source-math row links the additional local PDF figure
audit without creating a duplicate DOI or changing any prior gate.

- [Operator-local FCS native receipt evidence projection](paper-fcs-local-evidence.md).

Khorshidi's 2025 paper supplement uses the exact author AAM and recorded
Spot configurations to audit contact-nullspace projection and observability.
Contact velocity residuals and source timing ambiguity remain explicit;
this is not full inertial identification, contact force reconstruction,
or motor current-control acceptance.

- [Operator-local Sun archived native evidence projection](paper-sun-local-evidence.md).

Wallscheid classic 9.1 now includes an exact author-PDF Fig.5–8 histogram/bias diagnostic; the conditional displayed mean discrepancies are retained without attributing any author error or promoting thermal model gates.

Zhang's exact 2020 publisher source supports a source-bound generated
two-axis discrete current recurrence and a conditional OEAL native plant
run. The PDF importer glyph rejection is retained; the reviewed equation
transcription has its own exact anchors. Nominal cancellation is not the
unavailable author ESO, and saturation/timing/mismatch failures remain.

- [Operator-local Zhang flywheel evidence projection](paper-zhang-local-evidence.md).

- [Le Tien classic 6.4 point-to-point source display audit](classic-letien-fig12.md). The seven-axis display intervals remain separate from prior native observer evidence and original raw measurement acceptance.

- [Operator-local Gier historical Eq13 aggregate projection](paper-gier-local-evidence.md), from a pinned archived result, not a new raw source replay.

- [Colgate/Brown classic 8.7 original Z-width display audit](classic-colgate-figure4.md): plotted human-interaction stability is not a certified passive operating envelope.

- [Kang/Choi SVS current-reference and voltage-limit scheduling](../benchmarks/frontier_kang_svs.md) adds three generated static arithmetic models and original source-table comparisons; dynamic/hardware gates remain open.

- [Zmood/Holmes classic 4.2 frequency-source ambiguity](classic-zmood-bode.md) and [Dong source harmonic aperture](../benchmarks/dong_source_harmonics.md) preserve conditional original chart comparisons and previous failures.

- [Operator-local Kang SVS static model and constraint evidence](paper-kang-local-evidence.md), from three actual generated arithmetic models and exact receipt-bound static scans; no physical sampling clock or dynamic experiment is inferred.

- [Jiang original staged current display](../benchmarks/jiang_source_ink.md) and [Liu cross-cycle single-shunt geometry](frontier-liu-mdz.md) retain current-rating, ADC-epoch and voltage-hexagon failures.

- [Lan Fig.6 source vector diagnostic](../benchmarks/lan_source_fig6.md) compares conditional current-derived resistance and inductance bounds without reconstructing author ADC epochs.

- [Operator-local Liu static geometry and aggregate ADC evidence](paper-liu-local-evidence.md): actual canonical result digest and regenerated compiler-description binding; no producer-code receipt or time trace claimed.

- [Brescia isotropic PMSM issued-reference epoch/conditioning](frontier-brescia-epoch.md) uses exact institutional indexed source text and a typed recurrence, not original PDF bytes or author logs.

- [Jansen/Lorenz classic5.5 original modulation normalization](classic-jansen-fig10.md) retains the half/full source interpretation disparity without claiming original raw rotor maps.

- [Wang Fig.18 variable-switching source edge audit](../benchmarks/wang_source_fig18.md) checks observed edges and conditional zoom timing, not switch loss or actual raw sampling.

- [Yepes multiphase H9 source LUT](frontier-yepes-lut.md) independently checks original author sampled constraints, stronger all-phase/all-line conditions, and partial interpolation support. It does not infer source Simulink policy or hardware acceptance.

- [Operator-local Yepes H9 author LUT aggregate constraints](paper-yepes-local-evidence.md) verifies exact original author file identities and reported compiler digest; no invented per-node heatmap or dynamic trace.

Wave 24 adds two existing historical papers' distinct source-display
supplements: [Ichikawa SPM Fig.6/7/10](classic-ichikawa-spm-fig10.md)
and [Kahsay DOB Fig.12](../benchmarks/kahsay_source_fig12.md).
These expose uncertainty, censored peaks, and unresolved raw-data and
hardware gates; neither creates another paper identity or claims original
experimental reproduction. Both point to local authorized source PDFs.

Wave 25 adds the [Zezula paired author-log diagnostic](../benchmarks/frontier_zezula_fault.md)
and [operator-local aggregate evidence panel](paper-zezula-local-evidence.md),
a separate [Liu 2011 source-display audit](classic-liu-error-fig56.md), and
[Zhang source-receipt B1 preflight](../benchmarks/zhang_study_preflight.md).
The latter preserves the existing Zhang DOI, rejects incompatible current-only
streams and does not claim registered B1 acceptance.

The existing fixed24 [Huo Fig.11/12 DAC display audit](../benchmarks/huo_source_dac.md)
keeps the paper's phase-based bandwidth statement distinct from magnitude
bandwidth and compares the existing pinned native hypotheses without fitting.

Wave 26–27: [Wu hardware timing source](frontier-wu-hrpwm.md),
[Liu CTA full-history native simulation](../benchmarks/liu_source_test1.md),
[Kircanski Fig14 display audit](classic-kircanski-fig14.md), and
[Zhang protected archive replay](../benchmarks/zhang_study_replay.md) /
[new source-bound selected-case execution](../benchmarks/zhang_study_execute.md).
The portfolio navigation partitions declared entrypoint capabilities without
inferring actual scientific acceptance. Historical source gates stay unchanged.

The [two-paper checkout-only typed execution contract](../benchmarks/paper_study.md) calls only reviewed Zhang and LC cases with their own existing solver and evidence identity. It does not execute catalog argv.
The existing Zmood paper also has a distinct [source-bound switched R-L study](classic-zmood-switched-rl.md), not an additional paper identity.

Existing historical identities additionally expose the [LuGre Eq15 velocity observer](classic-lugre-velocity.md)
and [Wróbel Fig7 source-conditional predictive observer comparison](../benchmarks/wrobel_figure7.md).
Neither admits an unidentified original experiment or removes negative cases.

[Jakobeit exact author checkpoint study](frontier-jakobeit-mrl.md)
independently reconstructs saved held-out contexts and runs a bounded actual
actor/plant subset. Indexed column/angle alternatives and termination negatives
remain distinct from source full stochastic and hardware gates.

[Maré generic servo frequency quantity audit](../benchmarks/mare_frequency_contract.md)
and [Wensing classic passive impact with unilateral extension](classic-wensing-unilateral.md)
explicitly retain the source's assumptions and distinguish analytical from native and hardware scope.

The historical MTPA paper now includes a [source-clock standstill identification
experiment](../benchmarks/mtpa_standstill_id.md), with distinct signed terminal
voltage, finite derivative and held-flow estimator conditions.

[Long regenerative loss-model identifiability](frontier-long-regen.md) uses actual
manufacturer-transcribed and bench source logs; retains rank deficiency and
comparison-domain negatives without claiming a dynamic closed loop.

Wave32 source-only: [Han full nonlinear ADRC](classic-han-full-adrc.md),
[Zezula original ISC discrete-model data](frontier-zezula-isc-dtm.md), and
[Wang 2DOF RST source Fig15 parameter mismatch](../benchmarks/wang_rst_fig15.md).
This preserves source-specific limits, independent numerical comparisons and
conditional failures without claiming original hardware acceptance.

Wave34: [Bassani source workbook and harmonic injection](frontier-bassani-avc.md)
adds source-bound measured processing and conditional native current evidence.
The existing Colgate Fig.4 audit remains the canonical entry, complemented
by the [source-clock unilateral wall](classic-colgate-unilateral.md) experiment.
Both retain unavailable original closed-loop and independent hardware gates.

Existing canonical Gao and Gier source entries remain unchanged. Their new
[paired gravity/friction identification](classic-gao-paired-identification.md)
and [source-defined Fig.16 measurement-clock sequence](../benchmarks/gier_fig16_sequence.md)
add native experiments and explicit measurement mismatch limits.

[Duclusaud BAM eRob original archive](frontier-bam-erob.md) adds nine native
model branches on 60 released author logs without inventing a holdout split.

Classic 8.3 has no DOI-based catalog entry; its existing historical thesis
identity is preserved. [Katz chronological author-log thermal replay](classic-katz-measured-thermal.md)
retains timestamp duplicates, resets, conditional signed-loss proxy and
in-domain map gaps without fabricating a measured temperature.

[Hinkkanen native Eq24 study](../benchmarks/paper_study_hinkkanen.md) adds explicit
Design 4 and Design 2 typed dispatch with separate ledger traces and the retained
Appendix B failure. The [Zhang](zhang-model-confirmation.md), [LC](li-lc-confirmation-wrapper.md)
and [Zezula](zezula-fault-confirmation.md) fixed model confirmations have explicit
source-bound standalone entries and preserve legacy verifier hashes.

[TNN measured thermal reciprocity](paper-tnn-reciprocity.md) adds a historical
fixed-cohort source data entry with held-out profiles, not the authors’ trained
TNN or physically identified capacities.

[Laksar five-phase map and measured waveform audit](frontier-laksar-fivephase.md)
and [Liu series resistor and winding heat ambiguity](classic-liu-series-resistor.md)
retain source cross-asset mismatches and terminal observability limits.

[Wang joint ADRC source display and ratio audit](../benchmarks/wang_joint_source_measurements.md)
adds the original fixed-cohort displayed measurements, retaining condition ambiguity.
[De Luca storage passivity audit](classic-deluca-passivity.md) complements
classic 8.5’s prior residual diagnosis; no robot safety acceptance.

[Lisiński predictive gradient and PVVS causal horizon](frontier-lisinski-mppc.md)
adds independently computed horizon/voltage normalization variants with scoped
native current control and original source timing unknown.

[Jansen source-clock PWM branch](classic-jansen-pwm-clock.md) complements the
classic 5.5 source figure evidence, retaining sampling-phase and zero-saliency
negative-sequence counterexamples without a full induction-machine claim.

[Yuan PIN source speed ramp and native failed amplitude comparison](../benchmarks/yuan_source_speed_ramp.md)
retains the actual display-width uncertainty and source time-unit ambiguity.

[Yu/Hao RV metrology](frontier-yu-hao-rv-metrology.md) adds exact indexed
source-conditioned compensation and fixture sensitivity, with conditional stiffness
comparison and no raw measurement or hardware acceptance.
[Kircanski free-current/velocity](classic-kircanski-free-current.md) extends prior
classic7.4 original source figures without replacing the canonical Fig14 audit.

[Wohlleben actual four-bar data integrity and grouped discrepancy replay](frontier-wohlleben-fourbar.md)
retains exact unsigned current anomalies, independent conditional holdout and
original author model limits.

[Katz cross-block held-out support](classic-katz-cross-block.md) separately
compares exact author log blocks using training-only near-neighbor support
and preserves the voltage-matching limitation and unmeasured temperatures.

[Hu source Fig13 per-epoch holdout](../benchmarks/hu_fig13_source_holdout.md)
and [Zhu pole-arc source audit](classic-zhu-pole-arc.md) retain failed native
source comparisons and independently bounded display readings.

[Sorrentino harmonic-drive friction input and port audit](frontier-sorrentino-friction.md)
adds actual sampled source records and filtering/signed-port negatives without
inventing independent joint torque or author learned model.

[Zwerger original HIL plateau and arithmetic audit](../benchmarks/zwerger_hil_source_plateaus.md)
and [Zhu source measured vs FE display](classic-zhu-measured-fig2.md)
add measured-display bounds without inventing raw measurements.

[Liu LPTN author dataset thermal replay](frontier-liu-lptn.md) and
[Wensing bounding force tracking display](classic-wensing-force-tracking.md)
retain input normalization/metric semantics and original model limitations.

[Wolf/Iskandar motor and harmonic-drive friction](frontier-wolf-iskandar-friction.md)
adds source-conditioned static/correlation conditions and visible source marker
bounds without claiming real dynamic measurement or hardware acceptance.

[OLTEM source holdout fingerprint](../benchmarks/oltem_source_profile_fingerprint.md)
independently infers likely display IDs, without author split/weights;
[Briz original L sensitivity](classic-briz-l-sensitivity.md) complements
historical classic 5.1 under exact author PDF.

[Giovannitti original simulation optimizer replay](frontier-giovannitti-backlash.md)
adds actual saved source-objective reproduction, timing and calibration-unit
ambiguity while preserving physical tests as separate source reports.

[Wallscheid best-fit source display](classic-wallscheid-best-fit.md)
retains original measured-estimate deviation envelopes and PM sign conflict.
[Turlapati torque basis](frontier-turlapati-torque-basis.md),
[Ma conditional ridge prediction](../benchmarks/frontier_ma_arr.md), and
[Hebala mechanical-period necessary bound](../benchmarks/hebala_mechanical_period_guard.md)
add scoped identifiability, prediction, and mixed-eccentricity display gates;
they do not substitute for original measured or FEM data.

[LuGre Fig4 source breakaway display](classic-lugre-breakaway.md) and
[Singer/Seering shaping](classic-singer-input-shaping.md) add conditional
classic evidence with original detector/edition limits;
[Zhang Hall reconstruction](../benchmarks/frontier_zhang_hall.md)
and [Marchal measured calibration derived torque](frontier-marchal-load-torque.md)
distinguish actual source evidence from conditional native arithmetic.

[Bach delay-compensation diagnostic](../benchmarks/bach_delay_current_compensation.md)
and [Lin hybrid observer](../benchmarks/frontier_lin_hybrid_observer.md)
retain physical-clock and source-epoch guard failures.
[Kircanski source stiffness display](classic-kircanski-stiffness-display.md)
supplements the original classic 7.4 source comparison.
[OpenBLDCData PG quality diagnostic](openbldc-pg-quantization.md) and
[standalone private panel](openbldc-pg-quality-panel.md) are data-quality tools,
not additional paper identities. The exact raw CSV remains unavailable.

[Franzese relative calibration geometry](frontier-franzese-mukca.md)
independently checks saved FK points and held source configuration sets,
without implying measured absolute pose.

[Teler current sensor estimators](../benchmarks/frontier_teler_current_estimators.md)
compares displayed results with conditional estimator timing.
[Kahsay source difference balance](kahsay-sim-difference-balance.md)
retains conditional shaft-port and inertia ambiguity.

[Indy7 source friction parameter audit](frontier-indy7-friction-audit.md)
separates source table arithmetic and graphical rounding from conditional
native bristle and dissipativity counterexamples.

[Wang SSFM source friction audit](../benchmarks/frontier_wang_ssfm.md)
retains source fit and unit discrepancies, and
[Choi source display audit](choi-source-display.md) supplements the existing
fixed24 paper without implying source PDF or hardware admission.
[MSL impact shadow](msl-impact-shadow.md) is diagnostic-only, not a physical
skip policy; dependency-rich test parity is not yet established.

[Chen DC-link dead-time aperture](../benchmarks/chen_dclink_deadtime.md) and
[Cui harmonic current averaging](../benchmarks/frontier_cui_harmonics.md)
retain original timing, current estimator, source figure and harmonic-sequence
limitations without admitting a full hardware replay.

[Fang Fig.13](fang-source-fig13.md) and [Fang Fig.9/12](fang-source-plateaus.md)
supplement the fixed original current-loop source with retained mismatches.
[Wolfrom gearbox transfer audit](frontier-wolfrom-bandwidth.md) distinguishes
normalized ideal bandwidth from usable load-sensing sensitivity.

[Qu double-position feedback](frontier-qu-double-position.md) and
[Shi/Sheng thermal adaptation](frontier-shi-lptn-adaptation.md) add source-scoped
native mechanical and thermal experiments with unresolved model-port and
original-data constraints. [Zmood Fig12](classic-zmood-fig12-detune.md) and
[Xiang Fig15–20](../benchmarks/xiang_vector_source_measurement.md) add separate
source-number diagnostics to their existing paper identities without replacing
earlier evidence or claiming original hardware reproduction.
[Hu model-free direct speed control](../benchmarks/frontier_hu_mfpdsc.md)
adds exact source display diagnostics and conditional endpoint/delay/internal
state counterexamples; the author's measured stable experiment is not denied.

[MTPA Motor 2 source display](mtpa-motor2-source.md) supplements the fixed24 source
with same-map torque comparisons, retaining original curve mismatch and
separating Motor 1 standstill evidence from Motor 2 trajectory.
[LuGre Fig.3 friction lag](classic-lugre-fig3-lag.md) compares seven source
display apertures with a conditional velocity fixture and a memoryless
negative; the exact author input and hardware data remain unconfirmed.

[Sun observer pre-synchronization](../benchmarks/frontier_sun_presync.md)
distinguishes source display transitions and conditional observer/angle tests;
[Kim single-shunt HF injection](../benchmarks/kim_single_shunt_hfi.md) retains
dimensional, comparator and measurement-epoch uncertainty.
[Physical impact shadow](physical-impact-shadow.md) describes existing physical
workflow matches and test parity gaps, with no skip or dispatch authority.
[Wrobel Table1/2 metric audit](wrobel-metric-audit.md) supplements Fig.7 with
source rounding comparisons and conditional cost/weight negatives, not new
author hardware or observer implementation acceptance.

[He signed source table sweep](he-source-sweep.md) adds independent numerical
and conditional native sensitivity checks without replacing FFRLS/activation
evidence. [Jansen Fig8 loading](classic-jansen-fig8-loading.md) distinguishes
source magnitude and unknown phase and does not extrapolate the supported
500 Hz model to the source's 60 Hz condition.
[Gu virtual-vector adaptive gain](../benchmarks/gu_adaptive_gain.md) separates
source display and conditional gain identification, retaining normalization,
excitation, singular input and wrong-voltage-epoch failures.

[Wang finite-position-set PLL](../benchmarks/frontier_wang_fps.md),
[Xiang dual-encoder servo](frontier-xiang-dual-encoder.md) and
[Zhang incremental deadbeat/QRC](../benchmarks/zhang_idpcc_qrc.md)
add exact source and conditional native tests, retaining phase, graphical
uncertainty, saturation and source-timing negatives.
[Wang RST Fig11](wang-rst-fig11-locus.md) supplements the existing fixed24
identity with independent stability lattice and original source zoom
constraints; parameter conventions and author hardware remain unresolved.

[Lisinski PVVS predictive current control](../benchmarks/frontier_lisinski_pvvs.md)
adds source timing/ripple, candidate voltage feasibility and conditional
native epoch/gain mismatch checks. [Wensing Fig11 response](classic-wensing-fig11-response.md)
adds source vector display and modal holdout failure, not measured FRF.
[Hu computational budget](hu-source-budget.md) distinguishes source mean
execution/CPU load from local slot feasibility, without asserting WCET.

[Ortatepe sequential RLS](../benchmarks/frontier_ortatepe_srls.md) and
[Alzayed direct-voltage MTPA](../benchmarks/alzayed_direct_voltage.md)
add source-scoped rank, epoch, voltage feasibility and conditional native
results while retaining source convention and model failures.
[Ichikawa IPM Fig8/9](classic-ichikawa-ipm-fig89.md) supplements the
historical identity with source display and reference-voltage
non-identifiability witnesses, not actual physical loss attribution.

[Chen improved dual-vector predictive voltage](../benchmarks/frontier_chen_idv.md),
[Zhou variable-step flux](../benchmarks/zhou_variable_flux.md) and
[Ju flexible-joint peak audit](frontier-ju-flexible-joint.md)
add conditional source/native experiments with retained geometry, estimator and
model-fit negatives. [Liu Fig10 cooling](classic-liu-fig10-cooling.md) and
[Huo Fig8 simulation frequency response](huo-source-sim-bode.md)
supplement historical papers without replacing their previous evidence or
claiming actual thermal calibration, closed-loop controller or hardware.

[Lu composite deadbeat control](../benchmarks/frontier_lu_composite.md) and
[Liu angle-domain learning](../benchmarks/liu_angle_learning.md) add source-bound
frequency, unit, gain, and conditional native model witnesses. The original
speed loops are not reconstructed. Both local publications reject replacement.
[Kircanski contact ramps](classic-kircanski-contact-ramps.md),
[Zhu/Howe slot/pole factor](classic-zhu-slot-factor.md), and
[Gao source metrics](classic-gao-metrics.md) extend historical paper evidence
without replacing their old panels or advancing their scientific/hardware gates.

[Yu switching ESO / predictive current control](../benchmarks/frontier_yu_lns_dpcc.md)
and [Zhu deadbeat prediction](../benchmarks/zhu_deadbeat_prediction.md) add
source-scoped formula, timing and conditional native witnesses while retaining
all original-source, gain, current and observer limits.
[Kahsay objective fitness](kahsay-source-fitness.md) and
[De Luca balloon display](classic-deluca-balloon-display.md) extend original
source data/figure evidence without replacing existing historical panels or
asserting author optimization, true contact torque/work, or hardware acceptance.

[Skarolek GaN PWM pulse omission](../benchmarks/skarolek_gan_pulse.md) and
[Kovbasa GaN inverter dead-time correction](../benchmarks/frontier_kovbasa_gan_deadtime.md)
add measured-source and conditional numerical witnesses with distinct PWM/control
cadence, voltage proxies, holdout and current-sign boundaries. They do not
qualify author hardware or original controllers. [Yuan Fig13 spectrum](yuan-source-spectrum.md)
and [Colgate Fig3 extrema](classic-colgate-figure3.md) extend historical evidence
without replacing old experiments and retain negative/unknown source display cases.

[Sun source metrics](sun-source-metrics.md) appends printed spectral and
elapsed-time comparisons to the prior original-figure audit, preserving
source caption/prose ambiguity and all previous scientific gates. The
operator-local original file is not bundled or distributed.

[Wu low-switching-frequency DDCPLL](../benchmarks/wu_damped_deadbeat_pll.md)
and [Zhou deadbeat zero-crossing](../benchmarks/frontier_zhou_dp_czd.md) add
source and conditional recurrence/held-input evidence, retaining HIL versus
physical hardware and source-THD versus native-current boundaries.
[Briz Fig21 induction motor](classic-briz-induction-fig21.md) appends ink-union
and conditional dual-grid model checks without a full original motor claim.

[OLTEM comparator profiles](oltem-comparator-profiles.md),
[LuGre PID Fig8](classic-lugre-pid-fig8.md),
[Zezula Fig5 transient displays](../benchmarks/zezula_fig5_transients.md), and
[Zhao HOLD source display](../benchmarks/zhao_hold_source_display.md) extend
existing identities only. Original temperature-profile identities, simulated
position envelopes, plotted transient errors and observable recovery/quantization
bounds remain separate from raw measurements, complete controller reproduction,
and independent physical hardware acceptance. Manifest V1 remains unchanged.
