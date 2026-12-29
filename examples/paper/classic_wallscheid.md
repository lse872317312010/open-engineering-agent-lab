# Wallscheid/Boecker source derivation, not original text
DOI 10.1109/TEC.2015.2473673; paper SHA 4f4ac5ba2c9c5b22d7607039f34188729837f42bd90939309a33fd998c294006; visual pages4-7 Fig2 Eq10/11/17 Table I. Temperature normalized by 1K relative to 25C. Boundary reference coolant temperature is an explicit assumed fixture. Heat sources provided externally, not author measured loss LUT.
dsy = gsysw*(sw-sy) + gsyst*(st-sy) + gsyb*(bsy-sy) + psy
nextsy = sy + period_s*dsy
dsw = gswsy*(sy-sw) + gswst*(st-sw) + gswpm*(pm-sw) + psw
nextsw = sw + period_s*dsw
dst = gstsy*(sy-st) + gstsw*(sw-st) + gstpm*(pm-st) + pst
nextst = st + period_s*dst
dpm = gpmsw*(sw-pm) + gpmst*(st-pm) + gpmb*(bpm-pm) + ppm
nextpm = pm + period_s*dpm
