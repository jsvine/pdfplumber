#!/usr/bin/env python3

import os
import unittest

from pdfminer.pdftypes import PDFStream

import pdfplumber

HERE = os.path.abspath(os.path.dirname(__file__))


class TestMCIDs(unittest.TestCase):
    """Test MCID extraction."""

    def test_empty_path_does_not_retag_previous_object(self):
        path = os.path.join(HERE, "pdfs/mcid_example.pdf")
        with pdfplumber.open(path) as pdf:
            page = pdf.pages[0]
            # The two moves in the second group produce no line of their own.
            stream = PDFStream(
                {},
                b"""
                /Figure << /MCID 7 >> BDC 0 0 m 5 5 l S EMC
                /Span << /MCID 8 >> BDC 1 1 m 2 2 m S EMC
                /Figure << /MCID 9 >> BDC 0 1 m 5 1 l 0 2 m 5 2 l S EMC
                """,
            )
            stream.set_objid(1, 0)
            page.page_obj.contents = [stream]
            assert [(line["tag"], line["mcid"]) for line in page.lines] == [
                ("Figure", 7),
                ("Figure", 9),
                ("Figure", 9),
            ]

    def test_mcids(self):
        path = os.path.join(HERE, "pdfs/mcid_example.pdf")

        pdf = pdfplumber.open(path)
        page = pdf.pages[0]
        # Check text of MCIDS
        mcids = []
        for c in page.chars:
            if "mcid" in c:
                while len(mcids) <= c["mcid"]:
                    mcids.append("")
                if not mcids[c["mcid"]]:
                    mcids[c["mcid"]] = c["tag"] + ": "
                mcids[c["mcid"]] += c["text"]
        assert mcids == [
            "Standard: Test of figures",
            "",
            "P: 1 ligne",
            "P: 2 ligne",
            "P: 3 ligne",
            "P: 4 ligne",
            "P: 0",
            "P: 2",
            "P: 4",
            "P: 6",
            "P: 8",
            "P: 10",
            "P: 12",
            "P: Figure 1: Chart",
            "",
            "P: 1 colonne",
            "P: 2 colonne",
            "P: 3 colonne",
        ]
        # Check line and curve MCIDs
        line_mcids = set(x["mcid"] for x in page.lines)
        curve_mcids = set(x["mcid"] for x in page.curves)
        assert all(x["tag"] == "Figure" for x in page.lines)
        assert all(x["tag"] == "Figure" for x in page.curves)
        assert line_mcids & {1, 14}
        assert curve_mcids & {1, 14}
        # No rects to test unfortunately!
