# NeuralActuator source command-match ambiguity

Exact RSS 2026 paper identity [DOI 10.15607/RSS.2026.XXII.159](https://www.roboticsproceedings.org/rss22/p159.html), conference PDF binary not acquired. Author MIT dataset at exact reviewed commit d812ba3793e94a65de2315dbd3a845aa09efe082. Recovered existing authorized subset ZIP SHAee0c44287bc61ab7a70e7a1d1bcd8bc1cfb3d3facb25e147aa2016c441d435f1. All four CSVs and schema exact byte/Git blob identity from previous independent OLS benchmark, no author executable or pretrained checkpoint loaded. Public author dataset schema and HF card specify MIT data; no third-party robot models. No raw data redistribution.

New gate is separate from prior OLS: compare original held contact/reference force_x_plus task matched command vectors (goal_pos1–5 rad, goal_aperture mm) at 1e−12 aperture, all candidates, no time fitting. Exact command membership independently checked by rounded key grouping; source command grid clear. Reference force xyz all -999, **unavailable**, never zero labels. Row-index pairing and nearest printed time are not physical synchronization across distinct recordings. Multiple identical commands may occur at different epochs, even for a fixed command. A conditional contrast of measured arm current in A (mA/1000) or position in rad subtracts reference from contact within each command aperture. Compare row-index delta with whole matching candidate interval. Report strict sign or includes-zero counts, no correlation/model fit, forcing attribution, motor torque or power estimate, and no hardware acceptance. Reversed row pairing is a negative arbitrary alignment, not a reference reordering. No training or native dynamics replay; earlier OLS is untouched.

```sh
PYTHONPATH=src:. python -m benchmarks.neuralactuator_command_match /authorized/subset.zip
OEAL_NAD_SUBSET_ARCHIVE=/authorized/subset.zip PYTHONPATH=src:. python -m unittest discover -s tests -p test_neuralactuator_command_match.py -v
```
Fresh operator-controlled stdout only.
