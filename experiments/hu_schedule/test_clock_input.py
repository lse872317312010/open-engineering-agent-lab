import unittest

from clock_input import example, parse, summary


class CheckInput(unittest.TestCase):
    def setUp(self):
        self.rows = example().splitlines(keepends=True)

    def test_edge(self):
        z = parse(b"".join(self.rows))
        self.assertEqual(summary(z)["misses"], 82)
        self.assertEqual(summary(z)["ties"], 41)
        self.assertEqual(list(z["slack_ns"][219:222]), [1, 0, -1])
        self.assertEqual(z["jitter_ns"][1], -2363)
        self.assertEqual(z["missed"].sum(), 82)

    def test_not_ready_or_overlap(self):
        self.rows[2] = b"1,27500,-20000,8000\n"
        parse(b"".join(self.rows))
        self.rows[2] = b"1,27500,-20001,8000\n"
        with self.assertRaisesRegex(ValueError, "ADC"):
            parse(b"".join(self.rows))
        self.rows[2] = b"1,27500,-20000,8000\n"
        self.rows[1] = b"0,0,0,30001\n"
        with self.assertRaisesRegex(ValueError, "overlap"):
            parse(b"".join(self.rows))
        self.rows[1] = b"0,0,0,30000\n"
        parse(b"".join(self.rows))

    def test_invalid(self):
        for alt in (
            b"2,25000,0,1",
            b"1,25000,0,50000",
            b"1,25000,0,-1",
            b"1,25000,0,0",
            b"1,22222,0,1",
            b"1,25000,0,1.1",
            b"1,25000,0,4611686018427387904",
        ):
            with self.subTest(alt=alt), self.assertRaises(ValueError):
                parse(b"".join([*self.rows[:2], alt + b"\n", *self.rows[3:]]))
        for bad in [self.rows[:-1], self.rows[1:], self.rows + [b"0,0,0,17\n"]]:
            with self.assertRaises(ValueError):
                parse(b"".join(bad))


if __name__ == "__main__":
    unittest.main()
