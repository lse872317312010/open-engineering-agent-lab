# Boglietti 2009 survey, local thermal conductance projection
DOI 10.1109/TIE.2008.2011622, exact institution PDF SHA256 6ae2b3747513e57b13c220f65058351ff282827a772127233e70502bdc87e30c, printed p874 Eq1–4. Independent transcription. Every temperature input is absolute Kelvin; normalized numeric quantities use SI conversion scales 1m,1m²,1W/(m K),1W/(m² K),1K,1W. Heat-transfer coefficients and resistances are numeric in these declared units. Host checks length, area, conductivity, convection coefficient positive; emissivity/view factor in (0,1], temperatures positive bounded. Eq3 is algebraically factored to preserve equal-temperature limit, not replace physics. Synthetic evaluation interval 1s (algebraic).
r_cond = length/(k*area)
h_rad = sigma*emissivity*view_factor*(t_hot**2+t_cold**2)*(t_hot+t_cold)
r_rad = 1/(h_rad*area)
r_conv = 1/(h_conv*area)
q_rad = (t_hot-t_cold)/r_rad
Eq3 source sigma=5.669e-8 W/(m² K^4). No source motor geometry, hotspot estimation, raw FEA or hardware claim. Celsius substituted as absolute temperature is a negative unit witness handled externally; compiler normalization alone cannot infer caller units.
