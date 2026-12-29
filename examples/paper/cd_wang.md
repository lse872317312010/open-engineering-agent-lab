# Wang et al., WEVJ 14(3) 64, 3 March 2023, DOI 10.3390/wevj14030064

https://www.mdpi.com/2032-6653/14/3/64
https://mdpi-res.com/wevj/wevj-14-00064/article_deploy/html/images/wevj-14-00064-g007-550.jpg
Independent, partial transcription of the published HTML and Fig. 7. Stationary α+jβ.
Controller Eq12 (§3.1). Predict i1=(1−RT/L)i+(T u−ψ Δe0)/L where e=exp(jθ),
Δe0=e[k+1]−e[k]. This is the final Eq12. Eq11 omits T on the resistive
term and differs in sign. The β EMF sign in Eq7 is also inconsistent with Eq12.
Controller Eq13. Next request L/T times (reference − i1) + R i1 + ψ Δe/T.
Printed Δe=Δe0 with stationary reference at k. A separate future-angle
hypothesis uses Δe=e[k+2]−e[k+1] and dq target projected at k+2. Neither
uses future measured currents. The integer delay is one 100 μs update (§4).
Complement convention. For physical upper duty H>M>L use (1−L,1−M,1−H)
as the sorted internal variables. This is one inferred convention, never
identified here as the author's comparator implementation.
Gate Eq22 (§3.2). Internal high clamped at 1, middle M'+1−H', low L'+1−H'.
Gate Eq23. d=middle−low. Thresholds upper=1−d/2, lower=middle−d/2.
Physical interpretation. Operating outside the band on the internal carrier
gives duty middle. Complement the leg state and carrier to get physical
high H−L, middle between 1−upper and 1−lower, low 0. Band width M−L.
Opposite interpretation. Feed physical H,M,L directly. Fig. 7 band-on with
high always on has width 1−middle. Band-off realizes duty middle. These
distinguish comparator conventions that the formulas alone do not specify.
Host. At every carrier peak, both halves' requested duties are known from
the FIFO and Eq13. If the highest leg would change at the valley, a guarded
candidate uses conventional pulses for both halves. Both alternatives start
and finish the full carrier at 000. Otherwise low clamp gives three leg
edges per half and no valley transition. This scheduling rule is independent.
Synthetic current sequence 0, 2, 4 A inspired by Fig. 13. Fixed speed. The
540 V rated voltage is used as assumed bus. The 19.3 A value is used as
a conservative vector-norm witness stop. Neither mapping is a device rating
interpretation. No dead time or inference of the experimental THD window.
