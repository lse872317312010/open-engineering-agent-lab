"""Deterministic offline CLI and synthetic provider boundary checks."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from oeal.cli import main
from oeal.ir import document_hash
from oeal.paper_metadata import normalize_doi
from oeal.paper_queue import build_queue
from oeal.paper_source import read_json

CASES = Path(__file__).resolve().parents[1] / "examples" / "paper"


class TestDiscovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.out = self.root / "queue.json"

    @patch("oeal.paper_metadata.build_opener", side_effect=AssertionError("offline"))
    def test_prior_manifest_pins_edition_kind_doi_and_optional_queue(self, network):
        paper = CASES / "hu_dual.md"
        doi = "10.1109/TTE.2025.3619989"
        pin, first = self.root / "pin", self.root / "first"
        fixtures = ["--offline", str(CASES / "hu-discovery.json")]
        main(["paper-discover", *fixtures, "--output", str(self.out)])
        direct = ["paper-ingest", str(paper), "--source-kind", "transcription", "--citation", doi]
        main([*direct, "--output", str(pin)])

        def select(local=paper, prior=pin, kind="transcription", queue=self.out, dest=first):
            return main([
                "paper-ingest", str(local), "--source-kind", kind,
                "--candidate", str(queue), doi, "--match-source", str(prior), "--output", str(dest)
            ])

        log = io.StringIO()
        with redirect_stdout(log):
            self.assertEqual(select(), 0)
        self.assertIn("metadata_only", log.getvalue())
        self.assertIn("rights unverified", log.getvalue())
        replay = self.root / "replay"
        self.assertEqual(select(prior=first, dest=replay), 0)
        self.assertEqual(first.read_bytes(), replay.read_bytes())
        changed, wrong, fresh = (self.root / n for n in ("changed.md", "wrong", "fresh"))
        changed.write_bytes(paper.read_bytes() + b"\n")
        main([*direct[:-1], "10.1000/wrong", "--output", str(wrong)])
        main(["paper-discover", *fixtures, str(CASES / "motor-control-discovery.json"),
              "--output", str(fresh)])
        rebound = self.root / "rebound"
        self.assertEqual(select(queue=fresh, dest=rebound), 0)
        self.assertNotEqual(read_json(first)["citation"], read_json(rebound)["citation"])
        bad = self.root / "bad"
        tampered = read_json(pin)
        tampered["pages"][0]["text"] += "!"
        bad.write_text(json.dumps(tampered))
        for kwargs in (dict(local=changed), dict(kind="paper"), dict(prior=wrong),
                       dict(prior=bad), dict(prior=first, queue=fresh),
                       dict(local=CASES / "hinkkanen_syrm.md")):
            rejected = self.root / "absent"
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                select(**kwargs, dest=rejected)
            self.assertFalse(rejected.exists())
        network.assert_not_called()

    def test_unpinned_selection_is_metadata_only_and_cannot_relabel_reviewed_bytes(self):
        main(["paper-discover", "--offline", str(CASES / "hu-discovery.json"),
              str(CASES / "motor-control-discovery.json"), "--output", str(self.out)])
        out = self.root / "source.json"
        hu = "10.1109/TTE.2025.3619989"
        syrm = "10.1109/TIA.2015.2495288"

        def select(local, doi, kind="transcription"):
            return main(["paper-ingest", str(local), "--candidate", str(self.out), doi,
                         "--source-kind", kind, "--output", str(out)])

        for name, doi, kind in (("hinkkanen_syrm.md", hu, "transcription"),
                                ("hinkkanen_syrm.md", syrm, "paper"),
                                ("fang_mfcc.md", hu, "transcription")):
            with self.assertRaisesRegex(ValueError, "contradicts reviewed"):
                select(CASES / name, doi, kind)
            self.assertFalse(out.exists())
        unknown = self.root / "other.txt"
        unknown.write_text("Unrelated notes that cite other papers.")
        log = io.StringIO()
        with redirect_stdout(log):
            self.assertEqual(select(unknown, syrm), 0)
        self.assertIn("Prior manifest not supplied", log.getvalue())
        self.assertIn("identity and reuse rights unverified", log.getvalue())
        self.assertNotIn("model_confirmation", read_json(out))
        with self.assertRaises(ValueError):
            main(["generate-algorithm", str(CASES / "hinkkanen_d4.json"), "--paper", str(unknown),
                  "--source", str(out), "--output", str(self.root / "model")])
        self.assertFalse((self.root / "model").exists())

    @patch("oeal.paper_metadata.build_opener", side_effect=AssertionError("offline"))
    def test_replay_and_select(self, _network):
        def replay(source, target):
            return main(["paper-discover", "--offline", str(source), "--output", str(target)])

        fixture = CASES / "hu-discovery.json"
        self.assertEqual(replay(fixture, self.out), 0)
        for index, source in enumerate((fixture, self.out)):
            other = self.root / f"{index}.json"
            self.assertEqual(replay(source, other), 0)
            self.assertEqual(other.read_bytes(), self.out.read_bytes())
        with self.assertRaises(FileExistsError):
            replay(fixture, self.out)
        manifest = self.root / "source.json"
        doi = "https://doi.org/10.1109/TTE.2025.3619989"
        args = [
            "paper-ingest",
            str(CASES / "hu_dual.md"),
            "--source-kind",
            "transcription",
            "--candidate",
            str(self.out),
            doi,
            "--output",
            str(manifest),
        ]
        queue = read_json(self.out)
        with self.assertRaisesRegex(ValueError, "absent"):
            main(["10.1000/absent" if arg == doi else arg for arg in args])
        self.assertEqual(main(args), 0)
        source = read_json(manifest)
        self.assertEqual(source["source_kind"], "transcription")
        self.assertIn(document_hash(queue), source["citation"])
        queue["candidates"][0]["priority"] = 99
        self.out.write_text(json.dumps(queue))
        with self.assertRaisesRegex(ValueError, "differs"):
            main(args)

    def test_hu_candidate_preserves_trace_and_binds_manifest(self):
        def cli(*args):
            self.assertEqual(main(list(map(str, args))), 0)

        cli("paper-discover", "--offline", CASES / "hu-discovery.json", "--output", self.out)
        queue = read_json(self.out)
        doi = "10.1109/TTE.2025.3619989"
        paper = CASES / "hu_dual.md"
        sequence = CASES / "hu_dual-inputs.json"

        def replay(folder, *identity):
            root = self.root / folder
            source, model, run = root / "source.json", root / "model.json", root / "run"
            cli(
                "paper-ingest",
                paper,
                "--source-kind",
                "transcription",
                *identity,
                "--output",
                source,
            )
            shared = ("--paper", paper, "--source", source)
            cli("generate-algorithm", CASES / "hu_dual.json", *shared, "--output", model)
            cli("run-algorithm", model, *shared, "--sequence", sequence, "--output", run)
            manifest = read_json(source)
            generated = read_json(model)
            receipt = read_json(run / "receipt.json")
            for artifact in (generated, receipt):
                self.assertEqual(artifact["source_manifest_sha256"], document_hash(manifest))
                self.assertEqual(artifact["scientific_acceptance"], "not_evaluated")
            self.assertEqual(receipt["generated_model_sha256"], document_hash(generated))
            return (run / "trace.csv").read_bytes()

        baseline = replay("direct", "--citation", doi)
        self.assertEqual(replay("queued", "--candidate", self.out, doi), baseline)
        citation = read_json(self.root / "queued/source.json")["citation"]
        self.assertIn(f"[queue sha256={document_hash(queue)}]", citation)
        # Same transcription bytes, but the direct manifest lacks the queue binding.
        with self.assertRaisesRegex(ValueError, "differs from source-bound compilation"):
            cli(
                "run-algorithm",
                self.root / "queued/model.json",
                "--paper",
                paper,
                "--source",
                self.root / "direct/source.json",
                "--sequence",
                sequence,
                "--output",
                self.root / "mismatch",
            )
        self.assertFalse((self.root / "mismatch").exists())

    def test_combined_limit_before_merge(self):
        fixture = CASES / "hu-discovery.json"
        with patch("oeal.paper_queue.MAX_JSON_BYTES", fixture.stat().st_size):
            with self.assertRaisesRegex(ValueError, "combined input"):
                main(
                    [
                        "paper-discover",
                        "--offline",
                        str(fixture),
                        str(fixture),
                        "--output",
                        str(self.out),
                    ]
                )
        self.assertFalse(self.out.exists())

    def test_projection_dedup_and_ranking(self):
        a = dict(
            source="crossref", status="ok", query="motor", url="https://api.crossref.org/works"
        )
        b = dict(
            source="openalex", status="ok", query="drive", url="https://api.openalex.org/works"
        )
        a["response"] = {
            "message": {
                "items": [
                    {"DOI": "10.1000/a", "title": ["Control"]},
                    {"DOI": "doi:10.1000/B", "title": ["Motor control"], "abstract": "excluded"},
                    {"title": ["Unidentified"]},
                ]
            }
        }
        b["response"] = {
            "results": [
                {
                    "doi": "https://doi.org/10.1000/%62",
                    "title": "Motor control dataset",
                    "publication_year": 2024,
                },
            ]
        }
        queue = build_queue([a, b])
        first, second = queue["candidates"]
        self.assertEqual([first["doi"], second["doi"]], ["10.1000/b", "10.1000/a"])
        self.assertEqual(first["priority"], 3)
        self.assertEqual(first["evidence_level"], "metadata_only")
        self.assertEqual([row["batch"] for row in first["observations"]], [0, 1])
        self.assertEqual(queue["rejected_count"], 1)
        self.assertNotIn("excluded", json.dumps(queue))
        for bad in (
            dict(b, status="error"),
            dict(b, query=""),
            dict(b, url=b["url"] + "?api_key=x"),
        ):
            with self.assertRaises(ValueError):
                build_queue([bad])
        for bad in ("https://example.org/10.1000/a", "10.1/foo", "10.1000/a b", None):
            self.assertIsNone(normalize_doi(bad))

    @patch("oeal.paper_metadata.build_opener")
    def test_failed_fetch_is_not_empty_success(self, opener):
        request = opener.return_value.open
        request.side_effect = TimeoutError
        args = ["paper-discover", "--crossref", "FOC motor", "--output"]
        self.assertEqual(main([*args, str(self.out)]), 1)
        self.assertEqual(read_json(self.out)["provenance"][0]["error"], "TimeoutError")
        request.side_effect = None
        response = request.return_value.__enter__.return_value
        response.read.return_value = b'{"status":"ok","message":{"items":[]}}'
        empty = self.root / "empty.json"
        self.assertEqual(main([*args, str(empty)]), 0)
        self.assertEqual(read_json(empty)["provenance"][0]["status"], "ok")

    def test_public_fixtures_and_partial_failure_replay(self):
        failure = self.root / "error.json"
        failure.write_text(
            json.dumps(
                [
                    {
                        "source": "crossref",
                        "query": "PMSM",
                        "url": "https://api.crossref.org/works",
                        "status": "error",
                        "error": "HTTP 429",
                        "records": [],
                    }
                ]
            )
        )
        fixture = CASES / "motor-control-discovery.json"
        hu = CASES / "hu-discovery.json"

        def merge(target, *paths):
            return main(["paper-discover", "--offline", *map(str, paths), "--output", str(target)])

        self.assertEqual(merge(self.out, hu, fixture, failure), 1)
        queue = read_json(self.out)
        self.assertEqual(queue["rejected_count"], 0)
        self.assertEqual(len(queue["candidates"]), 17)
        self.assertEqual(queue["provenance"][-1]["error"], "HTTP 429")
        self.assertEqual(len(queue["provenance"]), 18)
        for batch, entry in zip(queue["batches"], queue["provenance"], strict=True):
            self.assertEqual(document_hash(batch), entry["batch_sha256"])
        software = {
            item["doi"] for item in queue["candidates"] if "software_doi" in item["signals"]
        }
        self.assertEqual(software, {"10.21105/joss.02498", "10.21105/joss.04232"})
        other = self.root / "again.json"
        self.assertEqual(merge(other, self.out, hu, fixture, failure), 1)
        self.assertEqual(self.out.read_bytes(), other.read_bytes())

    def test_input_snapshot_and_conflicting_observations(self):
        record = {
            "doi": "https://doi.org/10.1000/a?token=private",
            "title": "Control of reproductive health",
            "year": 2021,
        }
        batch = dict(
            query="example",
            source="repository",
            status="ok",
            url="https://example.org/item",
            records=[record],
        )
        queue = build_queue([batch])
        self.assertEqual(queue["candidates"][0]["signals"], ["control"])
        self.assertNotIn("private", json.dumps(queue))
        other = dict(batch, query="other", records=[dict(record, title="Motor dataset", year=2023)])
        merged = build_queue([batch, other])
        record["title"] = "changed after projection"
        self.assertEqual(merged, build_queue(merged["batches"]))
        item = merged["candidates"][0]
        self.assertEqual(item["signals"], ["motor", "control", "reproducibility"])
        self.assertEqual([o["year"] for o in item["observations"]], [2021, 2023])
        self.assertNotIn("changed after projection", json.dumps(merged))
        for suffix in ("?access_token=x", "#api_key=x", "?API-Key=x", "?mailto=x"):
            with self.assertRaises(ValueError):
                build_queue([dict(batch, url=batch["url"] + suffix)])
        for bad in (
            dict(batch, observed_on="2025-02-29"),
            dict(batch, status="error"),
            dict(batch, observed_via="guessed"),
            dict(batch, records=[dict(record, software_doi=record["doi"])]),
        ):
            with self.assertRaises(ValueError):
                build_queue([bad])

    @patch("oeal.paper_metadata.build_opener")
    def test_crossref_projection_strict_json_and_bound(self, opener):
        from urllib.parse import parse_qs, urlsplit

        from oeal.paper_metadata import MAX_RESPONSE_BYTES, fetch_crossref

        request = opener.return_value.open
        read = request.return_value.__enter__.return_value.read
        read.return_value = json.dumps(
            {
                "message": {
                    "items": [
                        {
                            "title": ["PMSM control"],
                            "DOI": "10.1000/Q",
                            "issued": {"date-parts": [[2024]]},
                            "abstract": "discarded",
                        }
                    ]
                }
            }
        ).encode()
        result = fetch_crossref("dq + PI", 1)
        self.assertEqual(
            result["records"], [{"title": "PMSM control", "doi": "10.1000/q", "year": 2024}]
        )
        self.assertEqual(result["observed_via"], "api")
        url = urlsplit(request.call_args.args[0].full_url)
        self.assertEqual(url.hostname, "api.crossref.org")
        self.assertEqual(
            parse_qs(url.query),
            {
                "query.bibliographic": ["dq + PI"],
                "rows": ["1"],
                "select": ["DOI,title,issued"],
            },
        )
        read.assert_called_once_with(MAX_RESPONSE_BYTES + 1)
        for malformed in (
            b'{"message":{"items":[], "items":[]}}',
            b'{"message":{"items":[]}, "n":NaN}',
            b"{}",
            b'{"message":{"items":[{},{}]}}',
            b"x" * (MAX_RESPONSE_BYTES + 1),
        ):
            read.return_value = malformed
            failed = fetch_crossref("test", 1)
            self.assertEqual((failed["status"], failed["records"]), ("error", []))
        request.reset_mock()
        for args in (("", 5), ("x", 0), ("x", 101)):
            with self.assertRaises(ValueError):
                fetch_crossref(*args)
        request.assert_not_called()

    @patch("oeal.paper_metadata.time.sleep")
    @patch("oeal.paper_metadata.build_opener")
    def test_live_queries_are_serial_and_stop_on_failure(self, opener, wait):
        request = opener.return_value.open
        request.return_value.__enter__.return_value.read.side_effect = [
            b'{"message":{"items":[{"DOI":"10.1000/a","title":["PMSM"]}]}}',
            TimeoutError,
        ]
        args = ["paper-discover", "--output", str(self.out), "--crossref", "PMSM"]
        with self.assertRaises(ValueError):
            main([*args, "--crossref", ""])
        request.assert_not_called()
        self.assertEqual(
            main([*args, "--crossref", "PMSM", "--crossref", "FOC", "--crossref", "servo"]), 1
        )
        queue = read_json(self.out)
        self.assertEqual([b["status"] for b in queue["batches"]], ["ok", "error", "skipped"])
        self.assertNotIn("observed_on", queue["batches"][-1])
        self.assertEqual(len(queue["candidates"]), 1)
        self.assertEqual(request.call_count, 2)
        wait.assert_called_once_with(1)
        with self.assertRaises(FileExistsError):
            main(args)
        self.assertEqual(request.call_count, 2)
