#!/usr/bin/env python3
"""Dependency-free unit tests for the deterministic parts of scrape.py."""

import sys
import types
import unittest
from pathlib import Path

# PDF parsing is outside these unit tests; avoid requiring pdfplumber in CI.
sys.modules.setdefault("pdfplumber", types.ModuleType("pdfplumber"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import scrape  # noqa: E402


class ScrapeTests(unittest.TestCase):
    def test_effective_date(self):
        xml = '<akt xmlns="urn:test"><kehtivuseAlgus>2026-02-23</kehtivuseAlgus></akt>'
        self.assertEqual(scrape.find_effective_date(xml), "23.02.2026")
        self.assertIsNone(scrape.find_effective_date("not xml"))

    def test_text_cleanup_and_headers(self):
        self.assertEqual(scrape._clean_cell("hüpo-\nkloriit"), "hüpo-kloriit")
        self.assertEqual(scrape._clean_cell("a\nb  c"), "a b c")
        self.assertEqual(scrape._detect_list_header(" II  NIMEKIRI "), 2)
        self.assertIsNone(scrape._detect_list_header("II NIMEKIRI extra"))

    def test_row_continuations(self):
        result = {i: [] for i in range(1, 7)}
        scrape._process_row(["Aine", "Substance"], 1, result)
        scrape._process_row(["", "continued"], 1, result)
        scrape._process_row(["jätk", ""], 1, result)
        self.assertEqual(result[1], [["Aine jätk", "Substance continued"]])

    def test_clean_results_deduplicates_sorts_and_corrects(self):
        result = {
            1: [
                ["Zeta", "Z"],
                ["Dilämmastikoksiid (N2O)", "Dilämmastikoksiid (N2O)"],
                ["Zeta", "duplicate"],
            ]
        }
        self.assertEqual(
            scrape.clean_results(result)[1],
            [["Dilämmastikoksiid (N2O)", "Nitrous oxide (N2O)"], ["Zeta", "Z"]],
        )

    def test_strip_generated_does_not_mutate(self):
        data = {"meta": {"source": "x", "generated": "now"}, "lists": []}
        self.assertEqual(scrape._strip_generated(data), {"meta": {"source": "x"}, "lists": []})
        self.assertEqual(data["meta"]["generated"], "now")


if __name__ == "__main__":
    unittest.main()
