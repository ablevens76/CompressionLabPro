"""Tests for CLI commands and JSON/CSV/Markdown/HTML report generators."""
from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from compressionlab.benchmark import benchmark_data, create_report
from compressionlab.cli import main as cli_main
from compressionlab.reports import (
    render_csv,
    render_html_dashboard,
    render_json,
    render_markdown,
)


class TestCliAndReports(unittest.TestCase):
    def test_cli_codecs_and_corpora(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli_main(["codecs"])
        self.assertEqual(rc, 0)
        self.assertIn("huffman", buf.getvalue())
        self.assertIn("zlib-6", buf.getvalue())

        buf2 = io.StringIO()
        with redirect_stdout(buf2):
            rc2 = cli_main(["corpora"])
        self.assertEqual(rc2, 0)
        self.assertIn("periodic_dna", buf2.getvalue())
        self.assertIn("random_prng", buf2.getvalue())

    def test_cli_analyze_and_benchmark_all_formats(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sample = Path(td) / "sample.txt"
            sample.write_bytes(b"ABCD" * 512)

            out_json = Path(td) / "report.json"
            out_csv = Path(td) / "report.csv"
            out_md = Path(td) / "report.md"
            out_html = Path(td) / "dashboard.html"

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = cli_main(["analyze", str(sample), "--json"])
            self.assertEqual(rc, 0)
            parsed = json.loads(buf.getvalue())
            self.assertAlmostEqual(parsed["entropy_h0"], 2.0, places=6)
            self.assertAlmostEqual(parsed["entropy_h1"], 0.0, places=6)

            buf_b = io.StringIO()
            with redirect_stdout(buf_b):
                rc_b = cli_main(
                    [
                        "benchmark",
                        "--file",
                        str(sample),
                        "--codecs",
                        "store,rle,huffman,lz77,zlib-6",
                        "--trials",
                        "2",
                        "--warmup",
                        "1",
                        "--json",
                        str(out_json),
                        "--csv",
                        str(out_csv),
                        "--md",
                        str(out_md),
                        "--html",
                        str(out_html),
                    ]
                )
            self.assertEqual(rc_b, 0)

            # JSON strict parse
            jdata = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(len(jdata["entries"]), 1)
            self.assertEqual(len(jdata["entries"][0]["results"]), 5)

            # CSV rows
            rows = list(csv.DictReader(out_csv.read_text(encoding="utf-8").splitlines()))
            self.assertEqual(len(rows), 5)
            self.assertTrue(all(row["verified_lossless"] == "True" for row in rows))

            # Markdown content
            md_text = out_md.read_text(encoding="utf-8")
            self.assertIn("CompressionLab Pro", md_text)
            self.assertIn("SHA-256", md_text)

            # Self-contained HTML (zero external CDN URLs — only W3C SVG XML namespace allowed!)
            import re

            html_text = out_html.read_text(encoding="utf-8")
            self.assertIn("<svg", html_text)
            self.assertIn("clp-data", html_text)
            urls = set(re.findall(r"https?://[^\s\"'<>]+", html_text))
            self.assertTrue(urls.issubset({"http://www.w3.org/2000/svg"}), f"Unexpected URLs: {urls}")

    def test_html_xss_and_csv_formula_escaping(self) -> None:
        evil_name = "=cmd|'/c calc'!A0</script><img src=x onerror=alert(1)>"
        entry = benchmark_data(
            b"test payload" * 50,
            label=evil_name,
            codec_ids=["store", "zlib-1"],
            trials=1,
            warmup=0,
            measure_memory=False,
        )
        report = create_report([entry], trials=1, warmup=0)

        html_out = render_html_dashboard(report)
        self.assertNotIn("</script><img", html_out)
        self.assertIn("\\u003c/script\\u003e", html_out)

        csv_out = render_csv(report)
        rows = list(csv.DictReader(csv_out.splitlines()))
        self.assertTrue(rows[0]["label"].startswith("'="))

        json_out = render_json(report)
        self.assertEqual(json.loads(json_out)["entries"][0]["label"], evil_name)

        md_out = render_markdown(report)
        self.assertIn("CompressionLab Pro", md_out)

    def test_cli_rejects_oversized_file(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            big = Path(td) / "big.bin"
            big.write_bytes(b"X" * 128)
            rc = cli_main(["analyze", str(big), "--max-bytes", "64"])
            self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
