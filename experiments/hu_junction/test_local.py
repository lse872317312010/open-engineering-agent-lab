"""Local trace limits are independent of the registered 32-case scoreboard."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from heat import DT, RJC, ROOT, Foster
from local import BASE, DEVICES, analyze, export, parse, solve, verify


def example(total, assignment):
    text = [",".join(BASE + DEVICES)]
    for k, (p, j) in enumerate(zip(total, assignment, strict=True)):
        parts = [p / 6] * 6 if j == 0 else [p if i == j else 0 for i in range(1, 7)]
        text.append(",".join(map(str, [k, DT * (k + 1), 0, p, *parts])))
    return ("\n".join(text) + "\n").encode()


class Local(unittest.TestCase):
    def test_equal_single_and_rotating(self):
        net = Foster([DT], [1])
        slopes = []
        for ids in ([0, 0], [1, 1], [1, 2]):
            result, waves = analyze(parse(example([1, 1], ids)), net)
            self.assertTrue(result["allocated"])
            self.assertGreaterEqual(waves["hot_k"][-1], waves["lower_k"][-1] - 1e-12)
            self.assertLessEqual(waves["hot_k"][-1], waves["upper_k"][-1] + 1e-12)
            slopes.append(waves["hot_k"][-1])
        np.testing.assert_allclose(
            slopes, RJC * np.array([(1 - np.exp(-2)) / 6, 1 - np.exp(-2), 1 - np.exp(-1)])
        )
        self.assertLess(slopes[-1], slopes[1])
        self.assertEqual(result["hot_device"], 1)
        self.assertEqual(waves["hot_device"].tolist(), [1, 2])

    def test_absent_allocation(self):
        net = Foster([DT], [1])
        result, waves = analyze(parse((",".join(BASE) + "\n0,0.00005,0,0\n").encode()), net)
        self.assertFalse(result["allocated"])
        self.assertNotIn("hot_device", result)
        self.assertNotIn("hot_k", waves)
        self.assertEqual(result["peak_upper_k"], 0)

    def test_reject_input(self):
        prefix = ",".join(BASE) + "\n"
        allocation = ",".join(BASE + DEVICES) + "\n"
        good = "0,0.00005,0,1"
        for bad in (
            "",
            prefix,
            prefix + good + "\n" + good,
            prefix + good + ",0",
            prefix + "0,0,1,0",
            prefix + "1,0.00005,1,0",
            prefix + "0.1,0.00005,0,0",
            prefix + good + "\n\n",
            prefix + "0,50,0,0",
            prefix + good.replace(",1", ",nan"),
            prefix + "0,0.00005,-1,1",
            prefix + "0,0.00005,1,inf",
            allocation + good + ",1,1,0,0,0,0",
            allocation + good + ",2,-1,0,0,0,0",
            allocation + good + ",1,0,0,0,0",
            prefix.replace("series_w", "series_kw") + good,
        ):
            with self.subTest(case=bad), self.assertRaises(ValueError):
                parse(bad.encode())

    def test_verify(self):
        with tempfile.TemporaryDirectory() as work:
            file, report = (Path(work) / n for n in ("p.csv", "r.json"))
            file.write_bytes(example([2, 1, 0.2], [1, 3, 5]))
            solve(file, report)
            verify(file, report)
            with self.assertRaises(FileExistsError):
                solve(file, report)
            record = json.loads(report.read_bytes())
            for key, value in (
                ("evidence_level", "measured"),
                ("input_sha256", "0" * 64),
                ("payload", "AA=="),
                ("summary", {}),
            ):
                report.write_text(json.dumps(dict(record, **{key: value})))
                with self.assertRaises(ValueError):
                    verify(file, report)
            report.write_text(json.dumps(record))
            file.write_bytes(example([2, 1, 0.2], [2, 3, 5]))
            with self.assertRaises(ValueError):
                verify(file, report)

    def test_full_trace(self):
        key = "s40423-typ45-003750-f-hu_dual-8"
        with tempfile.TemporaryDirectory() as work:
            file, report = (Path(work) / n for n in ("p.csv", "r.json"))
            export(key, file, None)
            solve(file, report)
            result, waves = verify(file, report)
            self.assertFalse(result["allocated"])
            with np.load(ROOT / "evidence" / "registered" / "waves" / (key + ".npz")) as q:
                for k in q.files:
                    np.testing.assert_allclose(waves[k], q[k], atol=1e-10, rtol=0)


if __name__ == "__main__":
    unittest.main()
