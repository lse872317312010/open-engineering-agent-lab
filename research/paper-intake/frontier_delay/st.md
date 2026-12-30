# ST-MFCC local equation audit

Wang and Chen, Electronics 14 (2025), 4542, doi:10.3390/electronics14224542.
Updated record https://www.mdpi.com/2079-9292/14/22/4542/pdf?version=1763637679
Reviewer transcription of one axis and alternatives. No adaptive controller is admitted.
Page offsets here do not refer to the PDF. The step size is 100 microseconds (Table 2).

§4.2 pp.5–6 (11)–(14). e=i-ip, F_err=F-fp under matched gain.
Host evaluates twist=k1*sqrt(abs(e))*sign(e), slope=k2*sign(e), sign(0)=0.
u is the applied k-1 command. alpha in A/(V s) is positive in the physical host.
Euler from (11) uses fp. The alternative uses the updated estimate fn.
Neither is the printed (14). The oracle pair uses the error subscripts literally:
err0 and err1 must be furnished externally as errors, not estimates. It is noncausal.

    fn = fp+period_s*slope
    ie = ip+period_s*(alpha*u+twist+fp)
    isemi = ip+period_s*(alpha*u+twist+fn)
    fo = err0+period_s*slope
    io = ip+period_s*(alpha*u+twist+err1)

§4.1 (8) and Fig.3 place compensation outside the current gain. r is the stored
reference, a command at k targets k+2. The end-closure reading of the unmatched
bracket in (15) is an intentionally invalid dimensional probe. No automatic fix.

    ve = (r-ie)/(alpha*period_s)-fn/alpha
    vs = (r-isemi)/(alpha*period_s)-fn/alpha
    vbad = (r-ip-fp/alpha)/(alpha*period_s)

§4.3 Table 1 and (16). sg is the sign computed when sample k+2 arrives.
No implicit accumulator, positivity projection or deadband is specified here.

    direct = kalpha*sg
