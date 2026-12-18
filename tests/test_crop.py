#!/usr/bin/env python
import os

import pdfplumber

HERE = os.path.abspath(os.path.dirname(__file__))


def test_crop_clips_curve_points():
    """A cropped curve keeps no segments outside the crop box."""
    with pdfplumber.open(os.path.join(HERE, "pdfs/table-curves-polyline.pdf")) as pdf:
        page = pdf.pages[0]
        assert page.extract_tables() == [[["A1", "B1"], ["A2", "B2"]]]

        left = page.crop((40, 130, 150, 210))

        assert max(e["x1"] for e in left.edges) <= 150
        assert left.extract_tables() == [[["A1"], ["A2"]]]
