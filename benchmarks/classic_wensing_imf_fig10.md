# Wensing classic8.2 Fig10 IMF / directional IMF necessity

Exact author proof, DOI10.1109/TRO.2016.2640183, 14 pages, PDF4871537
bytes SHA839c9d00d293c638494e612e9e4e88d4c704a636a171a0804f59be575ebdf3f4.
Authorized prior private Library source archive SHA56155cd4e0d0ed669e8fa6f4d4cada09013f1ad2a4359ad95306298780effdae,
member papers/2017_Wensing_Cheetah_author-proof.pdf. No source distribution,
raw image, reconstructed curve or acquisition of new material. Source
Fig10 PDF index8, source Eq32–36 and Appendix. Five systems and four panels:
overall IMF, x/y/z directional IMF, knee angle rad. Original author model
includes full actuator mass/inertia, not simplified reflected inertia model
for Cheetah; other models are approximate. No full locked/free contact
inertia matrices or original CAD here.

For positive definite locked contact inertia L and free contact inertia
F with 0 < F ≤ L in PSD order, S=L-F. IMM = I-F L^(-1) is similar
to H=L^(-1/2) S L^(-1/2). Its eigenvalues are real in [0,1], so IMF
det(IMM)=det(S)/det(L)=product eigenvalues, ≤minimum eigenvalue of H.
Directional IMF for nonzero physical direction x is x^T S x/(x^T L x),
a generalized Rayleigh quotient ≥minimum eigenvalue. Thus IMF cannot
exceed **any** directional IMF in the same configuration under source
matrix assumptions, without assuming diagonal matrices. Under a
nonsingular velocity coordinate change v=C v', L'=C^T L C and S'=C^T S C;
the same physical direction is x'=C^(-1)x. Determinant ratio and Rayleigh
quotient are invariant; simply selecting new coordinate axes need not
preserve the individual physical direction. Two explicit dimensionless
positive matrix examples demonstrate that product of three physical-axis
DIMFs can overestimate or underestimate IMF even though each example pair commutes: the matrices are not both
diagonal in the selected physical axes. If both matrices are diagonal in those physical axes, equality
holds; source does not establish this. No use of arbitrary directional
averages or robot assembly guesses.

Read only selected interior knee angles .25,.75,1.25,1.75,2.25,2.75,3 rad
from four exact source vector paths per system. PDF page vector indices
are edition-specific; 247 page drawings, 157 linear segments per curve,
source legend text and colors checked. Axis tick calibration separately
for left/right plots because their horizontal spacing differs slightly.
Conservative geometric box: independent axis endpoint ±.5 PDF point,
stroke ±.5 point, collect extrema of intersecting path portions within
selected x aperture. Do not convert complete vector paths to raw curves.
Lower-left y panel has opaque legend; any source interval aperture
intersecting its cover is refused (no hidden data used).
Compare interval order: resolved if IMF upper≤DIMF lower, disjoint
violation if IMF lower>DIMF upper, otherwise unresolved overlap; no
statistical confidence or model validation from compatibility.
Conditionally assess diagonal equality only where all three directional
intervals visible; restrict only that hypothesis to [0,1] metric domain,
preserve untouched graphic intervals. Generic algebra witnesses not
claims of source robot matrices or mechanical simulation.

Source 90% and 52% values are configuration-averaged comparisons between
actual and hypothetical SEA models; weighting/configuration support
not given, no arbitrary angular averaging or ratio reconstruction.
No repeat of Fig4/5, Fig11, Fig13–15, SEA port or unilateral source
studies; no controller, original robot dynamics, collision safety or
hardware acceptance.
