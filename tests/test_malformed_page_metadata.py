#!/usr/bin/env python
import io

import pytest

import pdfplumber
from pdfplumber.utils.exceptions import MalformedPDFException


def build_pdf(page_dict, annot=None):
    objs = [
        (1, "<< /Type /Catalog /Pages 2 0 R >>"),
        (2, "<< /Type /Pages /Kids [3 0 R] /Count 1 >>"),
        (3, page_dict),
    ]
    if annot is not None:
        objs.append((4, annot))

    out = bytearray(b"%PDF-1.7\n")
    offsets = {}
    for num, body in objs:
        offsets[num] = len(out)
        out += f"{num} 0 obj\n{body}\nendobj\n".encode()

    xref = len(out)
    maxnum = max(offsets)
    out += f"xref\n0 {maxnum + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for num in range(1, maxnum + 1):
        offset = offsets.get(num)
        if offset is None:
            out += b"0000000000 65535 f \n"
        else:
            out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {maxnum + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


@pytest.mark.parametrize(
    "rotate",
    ["(90)", "/90", "[90]", "<< /A 1 >>", "(%d)"],
)
def test_malformed_page_rotation(rotate):
    pdf_bytes = build_pdf(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Rotate {rotate} >>"
    )
    with pytest.raises(MalformedPDFException):
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pdf.pages


@pytest.mark.parametrize("entry", ["123", "null", "true", "(text)"])
def test_malformed_annotation_entry(entry):
    pdf_bytes = build_pdf(
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
        f"/Annots [{entry}] >>"
    )
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        with pytest.raises(MalformedPDFException):
            pdf.to_dict()


@pytest.mark.parametrize(
    "annot,page_extra",
    [
        ("<< /Type /Annot /Subtype /Link >>", ""),
        ("<< /Type /Annot /Subtype /Link /Rect [10 10 50] >>", ""),
        ("<< /Type /Annot /Subtype /Link /Rect [10 10 50 50 99] >>", ""),
        ("<< /Type /Annot /Subtype /Link /Rect (hello) >>", ""),
        (
            "<< /Type /Annot /Subtype /Link /Rect [(a) (b) (c) (d)] >>",
            "/Rotate 90 ",
        ),
        (
            "<< /Type /Annot /Subtype /Link /Rect [10 10 50 50] /A (notadict) >>",
            "",
        ),
        ("<< /Type /Annot /Subtype /Link /Rect [10 10 50 50] /T /Name >>", ""),
        ("<< /Type /Annot /Subtype /Link /Rect [10 10 50 50] /T 123 >>", ""),
        (
            "<< /Type /Annot /Subtype /Link /Rect [10 10 50 50] "
            "/A << /URI 123 >> >>",
            "",
        ),
    ],
)
def test_malformed_annotation(annot, page_extra):
    pdf_bytes = build_pdf(
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
        f"{page_extra}/Annots [4 0 R] >>",
        annot=annot,
    )
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        with pytest.raises(MalformedPDFException):
            pdf.to_dict()


def test_valid_rotation_and_annotation():
    annot = (
        "<< /Type /Annot /Subtype /Link /Rect [10 10 50 50] "
        "/A << /S /URI /URI (https://example.com) >> >>"
    )
    pdf_bytes = build_pdf(
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] "
        "/Rotate 90 /Annots [4 0 R] >>",
        annot=annot,
    )
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        page = pdf.pages[0]
        assert page.rotation == 90
        annots = page.annots
        assert len(annots) == 1
        assert annots[0]["uri"] == "https://example.com"
        assert len(pdf.to_dict()["pages"][0]["annots"]) == 1
