# LO-DPCC local equation audit

Wang and Zhu, PIER B 117 (2026), 59–77, doi:10.2528/PIERB26011701.
Article https://www.jpier.org/ac_api/download.php?id=26011701
Reviewer transcription and real expansion, not the article, DSP code or an admitted model.
The marks below refer to printed equations. Anchor offsets refer to this note only.

§3.1 p.62 (5a,b), C=I. Prior pd,pq is updated simultaneously. Measurements yd,yq.
G is the correction gain. Compare G=L and A G=L separately, L=A-zo I in (6).
A is the discrete Euler matrix (4),(8),(9). Host supplies A,B,G and iq/id references.
ud,uq is the queued command for [k,k+1) under (22),(28), in model coordinates.
No implicit EMF or saturation. A separate net-voltage interpretation must subtract
EMF at input and restore it at output. Never mix the two interpretations.

    cd = pd+gdd*(yd-pd)+gdq*(yq-pq)
    cq = pq+gqd*(yd-pd)+gqq*(yq-pq)
    nd = add*cd+adq*cq+b*ud
    nq = aqd*cd+aqq*cq+b*uq

§4.3 (23)–(26), §4.5 (28)–(32). One reference held at k+1 and k+2.
The outputs are raw voltages calculated now, first affecting the k+2 sample.
Set pole=0 for (25). Actuator, Park epoch and voltage limiting are external.

    vd = (rd-pole*(rd-nd)-add*nd-adq*nq)/b
    vq = (rq-pole*(rq-nq)-aqd*nd-aqq*nq)/b
