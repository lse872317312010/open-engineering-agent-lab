"""Numerical and provenance checks for the offline workbench. No network or device."""

import base64
import json
import shutil
import subprocess
import unittest
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "tools/workbench"
NODE = shutil.which("node")


def evaluate(js, payload=None):
    source = (
        """
    const M=require('./numerics.js')(require('./vendor/fft.js'))
    const data=JSON.parse(require('fs').readFileSync(0,'utf8'))
    const result = (function(){"""
        + js
        + """})()
    process.stdout.write(JSON.stringify(result))"""
    )
    response = subprocess.run(
        [NODE, "-e", source],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        cwd=LAB,
        timeout=30,
    )
    if response.returncode:
        raise AssertionError(response.stderr)
    return json.loads(response.stdout)


@unittest.skipUnless(NODE, "Node.js required for offline FFT kernel comparison")
class WorkbenchDSP(unittest.TestCase):
    def test_hann_blackman_and_rect_against_numpy(self):
        # Include lengths of the paired steps, host pulses and original B1.
        for length in [8, 13, 160, 301, 401, 1024, 20001]:
            n = np.arange(length)
            samples = 4.51 + 1.77 * np.sin(0.25 * n) + 0.87 * np.cos(6 * np.pi * n / length)
            variants = evaluate(
                """
                const t=data.map((_,i)=>i/20000)
                return ['rect','hann','blackman'].map(w=>M.spectrum(t,data,w,true))
                """,
                samples.tolist(),
            )
            for result, win in zip(
                variants,
                [np.ones(length), np.hanning(length + 1)[:-1], np.blackman(length + 1)[:-1]],
                strict=True,
            ):
                ref = 2 * np.abs(np.fft.rfft(win * (samples - samples.mean()))) / win.sum()
                ref[0] /= 2
                if length % 2 == 0:
                    ref[-1] /= 2
                np.testing.assert_allclose(result["amp"], ref, atol=1e-12, rtol=1e-10)
                np.testing.assert_allclose(result["x"], np.fft.rfftfreq(length, 1 / 20_000))
                self.assertAlmostEqual(result["cg"], win.mean())
                self.assertAlmostEqual(result["df"], 20_000 / length)

    def test_coherent_tone_and_special_bins(self):
        result = evaluate("""
            const t=Array.from({length:1600},(_,i)=>i/20000)
            return M.spectrum(t,t.map((x,i)=>1.25+2*Math.sin(2*Math.PI*2500*x)+
                .5*(-1)**i),'rect',false)
        """)
        self.assertAlmostEqual(result["amp"][0], 1.25)
        self.assertAlmostEqual(result["amp"][-1], 0.5)
        self.assertAlmostEqual(result["x"][-1], 10000)
        self.assertAlmostEqual(result["amp"][200], 2)
        self.assertAlmostEqual(result["x"][200], 2500)

    def test_reject_invalid_signals_and_unmatched_clocks(self):
        result = evaluate("""
            const y=[1,2,3,4,5,6,7,8], a=y.map(t=>t/1000)
            function rejected(fn){try{fn();return false}catch{return true}}
            return [
                rejected(()=>M.spectrum(a.slice(0,5),y.slice(0,5),'hann',false)),
                rejected(()=>M.spectrum([...a.slice(0,7),.009],y,'rect',true)),
                rejected(()=>M.spectrum([...a.slice(0,7),.007],y,'rect',true)),
                rejected(()=>M.spectrum(a,y.map(v=>v===3?NaN:v),'rect',false)),
                rejected(()=>M.bode([0,1],[1,2],[0,0],true)),
                rejected(()=>M.bode([1,1],[1,2],[0,0],true)),
                M.delta({x:a,y},{x:a.map(x=>x+1e-5),y})===null
            ]
        """)
        self.assertEqual(result, [True] * 7)

    def test_bode_and_phase_break(self):
        result = evaluate("""
            return M.bode([1,10,100,1000],[1,.1,0,2],
               [-170,170,0,170].map(x=>x*Math.PI/180),true)
        """)
        self.assertEqual(result["y"][:3], [0, -20, None])
        self.assertAlmostEqual(result["y"][-1], 20 * np.log10(2))
        self.assertIsNone(result["deg"][2])
        np.testing.assert_allclose([result["deg"][i] for i in [0, 1, 3]], [-170, -190, 170])

    def test_fft_suggestion_is_a_real_contiguous_interval(self):
        result = evaluate("""
            const t=[0,.00091,...Array.from({length:20},(_,i)=>.002+i*.001)]
            const duplicate=[...t.slice(0,12),t[11],...t.slice(12)]
            const ranges=[t,duplicate,t.slice(0,6)].map(a=>{
              const interval=M.fftInterval(a)
              if(!interval)return null
              const use=a.filter(v=>v>=interval.from&&v<=interval.to)
              return [interval.n, use.length, M.clock(use).jitter]
            })
            return ranges
        """)
        self.assertEqual(result[0][:2], [20, 20])
        for n, size, jitter in result[:2]:
            self.assertEqual(n, size)
            self.assertLessEqual(jitter, 1e-6)
        self.assertIsNone(result[-1])


@unittest.skipUnless((LAB / "data").exists(), "Requires the Actions workbench data artifact")
class WorkbenchFixtures(unittest.TestCase):
    def test_public_motor_fields_traces_and_current_grid(self):
        motor = json.loads((LAB / "data/motor.json").read_text("utf8"))

        def array(key, name):
            raw = zlib.decompress(base64.b64decode(motor["embedded"][key][name], validate=True))
            return np.frombuffer(raw, dtype="<u4" if name in ("tri", "edges") else "<f8")

        self.assertEqual(len(motor["fields"]), 2)
        self.assertEqual(len(motor["traces"]), 101)
        traces = {}
        for entry in motor["traces"]:
            values = array(entry["data"], "values").reshape(len(entry["head"]), entry["n"])
            self.assertTrue(np.isfinite(values).all())
            self.assertTrue((np.diff(values[0]) > 0).all())
            traces[(entry["kind"], entry["file"])] = values
        self.assertEqual(len(traces), 101)
        for field in motor["fields"]:
            key = field["mesh"]
            xy = array(key, "xy").reshape(field["nodes"], 2)
            cells = array(key, "tri").reshape(field["cells"], 3)
            az = array(key, "az")
            # Independent linear solve instead of expanding the determinant formula.
            vertices = xy[cells]
            potential = az[cells]
            matrix = vertices[:, 1:] - vertices[:, :1]
            rhs = potential[:, 1:] - potential[:, :1]
            gradient = np.linalg.solve(matrix, rhs[..., None])[..., 0]
            peak = np.linalg.norm(gradient, axis=1).max()
            self.assertAlmostEqual(peak, field["peak_t"], places=11)
            w = field["witness"]
            kind = "edge" if field["kind"] == "motion" else "locked"
            trace = traces[kind, w["trace"]]
            np.testing.assert_allclose(
                trace[:3, w["substep"]],
                [w["t_s"], w["request"]["id_a"], w["request"]["iq_a"]],
                rtol=1e-12,
            )
        points = np.array(motor["map"]["samples"])
        self.assertEqual(points.shape, (819, 9))
        self.assertTrue(np.isfinite(points).all())
        np.testing.assert_array_equal(points[:, 0], np.repeat(np.arange(91), 9))
        for grid in points.reshape(91, 9, 9):
            self.assertEqual(len(set(map(tuple, grid[:, 1:3]))), 9)
            np.testing.assert_array_equal(grid[:, 1:3], points[:9, 1:3])

    def test_standalone_snapshots_are_full_precision(self):
        assets = json.loads((LAB / "data/embedded.json").read_text("ascii"))
        science = json.loads((LAB / "data/fields.json").read_text("utf8"))

        def read(key, col):
            return np.frombuffer(zlib.decompress(base64.b64decode(assets[key][col])), dtype="<f8")

        snapshots = {}
        for record in science["fields"]:
            if record["family"] == "magnetic":
                for axis in ("bx", "by"):
                    a = read(record["arrays"][axis], "values")
                    self.assertEqual(len(a), record["cells"])
                    self.assertTrue(np.isfinite(a).all())
            elif record.get("case") == "forward-base" and record.get("h") == 20:
                values = read(record["arrays"]["rise"] + "/20", "values")
                self.assertEqual(len(values), record["nodes"])
                snapshots[record["model"]] = values
        self.assertEqual(set(snapshots), {"FE", "ROM 22", "ROM 33"})
        self.assertAlmostEqual((snapshots["FE"] * 1e6).max(), 16.383797008150482)
        self.assertAlmostEqual(
            max(abs(snapshots["FE"] - snapshots["ROM 33"])) * 1e6, 0.19455477007945
        )

    def test_paired_steps_and_nominal_bandwidth(self):
        control = json.loads((LAB / "data/control.json").read_text("utf8"))
        self.assertTrue(control["hu"]["checks_passed"])
        self.assertEqual(len(control["steps"]), 12)
        for row in control["steps"]:
            t, d, q, ref = np.array(row["samples"])
            np.testing.assert_allclose(np.diff(t), 50e-6)
            self.assertAlmostEqual(np.max(abs(d[5:])), row["peak_d_a"])
            self.assertAlmostEqual(
                np.abs(q[6:26] - ref[6:26]).sum() * 50e-6, row["q_iae_20_samples_a_s"]
            )
            self.assertEqual(row["limited_events"], 0)
        for file, values in control["responses"].items():
            f, *columns = np.asarray(values)
            self.assertEqual(len(f), 4096)
            self.assertTrue(np.all(np.diff(f) > 0))
            nominal = file.startswith("nominal")
            for j in range(2):
                level = 2**-0.5 if nominal else 1.0
                mag, phase = columns[2 * j : 2 * j + 2]
                i = np.flatnonzero(mag < level)[0]
                cross = np.interp(level, mag[i - 1 : i + 1][::-1], f[i - 1 : i + 1][::-1])
                if nominal:
                    match = next(
                        c
                        for c in control["steps"]
                        if f"{c['electrical_hz']:.3f}" in file
                        and c["controller"] == ("pi", "hu_dual")[j]
                    )
                    self.assertAlmostEqual(cross, match["nominal_q_bandwidth_hz"])
                else:
                    match = control["hu"]["fig6a_m2"][j]
                    self.assertAlmostEqual(cross, match["crossover_hz"])
                    measured = 180 + np.interp(cross, f, np.rad2deg(np.unwrap(phase)))
                    self.assertAlmostEqual(measured, match["phase_margin_deg"])

    def test_sfra_transfer_definitions(self):
        control = json.loads((LAB / "data/control.json").read_text("utf8"))
        sfra = control["sfra"]
        for case in sfra["spinning"].values():
            self.assertEqual(sorted(map(int, case["tones"])), sfra["limits"]["frequency_hz"])
            for tone in case["tones"].values():
                for run in tone["runs"].values():
                    self.assertLessEqual(
                        run["max_analytic_error"], sfra["limits"]["max_transfer_error"]
                    )
                    self.assertLessEqual(run["max_fit"], sfra["limits"]["relative_fit"])
                    self.assertLessEqual(run["condition_x"], sfra["limits"]["max_condition"])
                    m = {
                        k: np.array(v) @ np.array([1, 1j]) for k, v in run["matrices_re_im"].items()
                    }
                    np.testing.assert_allclose(
                        m["plant"] @ m["sensitivity"], m["disturbance"], atol=1e-8
                    )
                    np.testing.assert_allclose(
                        (np.eye(2) + m["return"]) @ m["sensitivity"], np.eye(2), atol=1e-8
                    )

    def test_injections_recover_complex_sfra_by_fft(self):
        control = json.loads((LAB / "data/control.json").read_text("utf8"))
        self.assertEqual(len(control["injections"]), 4)
        for trace in control["injections"]:
            with self.subTest(file=trace["file"]):
                signals = np.array(trace["samples"])
                t, x = signals[0], signals[1:]
                ts = control["sfra"]["limits"]["ts_s"]
                n = 1600
                np.testing.assert_allclose(t, np.arange(n, 2 * n) * ts)
                f = np.fft.rfftfreq(n, ts)
                k = np.argmin(abs(f - trace["frequency_hz"]))
                self.assertAlmostEqual(f[k], 2500.0)
                phasors = dict(
                    zip(trace["head"][1:], np.fft.rfft(x, axis=1)[:, k] * (2 / n), strict=True)
                )
                ref = trace["role"] == "reference"
                i = "dq".index(trace["axis"])
                excitation = phasors[("r_" if ref else "w_") + "dq"[i] + ("_a" if ref else "_v")]
                self.assertAlmostEqual(abs(excitation), trace["amplitude"])
                tone = control["sfra"]["spinning"][trace["op"]]["tones"]["2500"]
                run = tone["runs"][f"{trace['beta']}:{trace['amplitude']}"]
                k = "tracking" if ref else "disturbance"
                actual = np.array([phasors["y_d_a"], phasors["y_q_a"]]) / excitation
                expected = np.array(run["matrices_re_im"][k])[:, i, :] @ np.array([1, 1j])
                np.testing.assert_allclose(actual, expected, rtol=1e-11, atol=1e-12)

    def test_mesh_and_grid_catalog(self):
        fields = json.loads((LAB / "data/fields.json").read_text("utf8"))
        self.assertEqual(len(fields["fields"]), 137)
        for r in fields["fields"]:
            self.assertGreater(r["nodes"], 2)
            self.assertGreater(r["cells"], 0)
            self.assertTrue(np.all(np.diff(r["times"]) > 0))
        for grid in fields["maps"]:
            coords = [tuple(row[:2]) for row in grid["samples"]]
            self.assertTrue(np.isfinite(grid["samples"]).all())
            self.assertEqual(len(coords), len(set(coords)))
            self.assertEqual(len(coords), len({x for x, _ in coords}) * len({y for _, y in coords}))
        self.assertEqual([len(m["samples"]) for m in fields["maps"]], [567, 25, 25])


if __name__ == "__main__":
    unittest.main()
