"""Shared typed display map and exact LC opt-in tests."""

import importlib.util
import os
import re
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from oeal.paper_experiments import catalog
from tools.workbench import paper_lc_evidence as lc
from tools.workbench.paper_port_links import (
    CaseRef,
    PortRef,
    StreamRef,
    validate_case,
    validate_local_html,
)


class Contract(unittest.TestCase):
    def test_roles_and_identity(self):
        streams = (
            StreamRef("native", "case", "a" * 64, (("id", "A"),), 3, 0.0001, "interval_end"),
        )
        ports = (PortRef("i", "native", "id", "A", "k", 0, "native"),)
        ref = CaseRef("case", "b" * 64, "c" * 64, "d" * 64, "e" * 64, streams, ports)
        self.assertEqual(validate_case(ref, ref, {"i": "A"}), ref)
        for changes in (
            {"case": "other"},
            {"model": "0" * 64},
            {"source_manifest": "0" * 64},
            {"ledger": "0" * 64},
            {"confirmation": None},
            {"streams": (replace(streams[0], digest="0" * 64),)},
            {"ports": (replace(ports[0], stream="controller"),)},
        ):
            with self.assertRaises(ValueError):
                validate_case(replace(ref, **changes), ref, {"i": "A"})
        for bad in (
            replace(ref, streams=streams + streams),
            replace(ref, ports=ports + ports),
            replace(ref, ports=(replace(ports[0], unit="V"),)),
            replace(ref, ports=(replace(ports[0], column="missing"),)),
            replace(ref, ports=(replace(ports[0], offset=1, epoch="k+1", role="next_observed"),)),
            replace(ref, streams=(replace(streams[0], terminal="digital_execution"),)),
            replace(ref, streams=(replace(streams[0], case="other"),)),
        ):
            with self.assertRaises(ValueError):
                validate_case(bad, bad, {"i": "A"})

    def test_static_link_negatives(self):
        validate_local_html('<section id="a"><a href="#a">back</a></section>')
        for markup in (
            '<section id="a"><a href="#b">wrong</a></section>',
            '<b id="a"></b><i id="a"></i>',
            '<a href="https://example.test">foreign</a>',
            '<img src="raw.png">',
            "<script>x</script>",
            '<b onclick="x">bad</b>',
        ):
            with self.assertRaises(ValueError):
                validate_local_html(markup)

    def test_nonmatching_lc_before_read(self):
        row = catalog(doi=lc.DOI)["entries"][0]
        for name in ("wrong_sensor", "two_beat", "stale", "restored"):
            with self.assertRaisesRegex(ValueError, "exact confirmed table_zp"):
                lc.load_lc_projection(
                    "/missing", "0" * 64, name, row, port_confirmation=("/missing", "0" * 64)
                )


@unittest.skipUnless(
    os.getenv("OEAL_LC_LINK_ROOT") and os.getenv("OEAL_LC_LINK_CONFIRM"),
    "existing authorized LC archives required",
)
@unittest.skipUnless(importlib.util.find_spec("scipy"), "existing LC review dependencies")
class Actual(unittest.TestCase):
    def test_exact_case_only_and_default(self):
        root = Path(os.environ["OEAL_LC_LINK_ROOT"])
        confirm = Path(os.environ["OEAL_LC_LINK_CONFIRM"])
        row = catalog(doi=lc.DOI)["entries"][0]
        digest = "df7a94896e1a080919da930b250a79a140ec9280edc25d7222d4684869a816f8"
        conf = "eaf63e306be4f31ab5bc8c53b72e822e0ae02aabf8b1cdbd93e827ed29ebf6a9"
        with patch.object(
            lc.li_lc_native, "run_case", side_effect=AssertionError("no physical run")
        ):
            projection = lc.load_lc_projection(
                root, digest, "table_zp", row, port_confirmation=(confirm, conf)
            )
            default = lc.render_local_lc(lc.load_lc_projection(root, digest, "table_zp", row))
        full = lc.render_local_lc(projection)
        frag = lc._render_lc_links(projection["port_links"])
        self.assertEqual(full.replace(frag, "", 1), default)
        ref = projection["port_links"]["ref"]
        self.assertEqual(len(ref.ports), 38)
        self.assertEqual(len([p for p in ref.ports if p.stream == "native"]), 8)
        self.assertEqual(len([p for p in ref.ports if p.role == "digital_before"]), 14)
        self.assertEqual(len([p for p in ref.ports if p.role == "digital_after"]), 14)
        self.assertEqual(len([p for p in ref.ports if p.role == "digital_equation"]), 2)
        self.assertEqual(len(ref.streams), 2)
        self.assertIn("23.9ms", frag)
        self.assertIn("24ms", frag)
        self.assertIn("after 不是物理", frag)
        ids = re.findall(r'\bid="([^"]+)"', frag)
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(re.findall(r'\bhref="#([^"]+)"', frag)) <= set(ids))
        for bad in (str(root), str(confirm), "<script", "file:", "https:", "<img"):
            self.assertNotIn(bad, frag)
        for ld, cd in (("0" * 64, conf), (digest, "0" * 64)):
            with self.assertRaises(ValueError):
                lc.load_lc_projection(root, ld, "table_zp", row, port_confirmation=(confirm, cd))
