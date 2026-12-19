import io

import pytest

import pdfplumber

TO_UNICODE_EMPTY = b"""/CIDInit /ProcSet findresource begin
12 dict begin
begincmap
/CMapName /Test def
/CMapType 2 def
1 begincodespacerange
<00> <FF>
endcodespacerange
1 beginbfchar
<7C> <>
endbfchar
endcmap
CMapName currentdict /CMap defineresource pop
end
end
"""


def build_pdf(content, mediabox, cmap=None):
    content = content.encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox "
            + mediabox.encode()
            + b" /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
    ]
    if cmap is None:
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    else:
        objects.append(
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/ToUnicode 6 0 R >>"
        )
    objects.append(
        b"<< /Length "
        + str(len(content)).encode()
        + b" >>\nstream\n"
        + content
        + b"\nendstream"
    )
    if cmap is not None:
        objects.append(
            b"<< /Length "
            + str(len(cmap)).encode()
            + b" >>\nstream\n"
            + cmap
            + b"\nendstream"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    return bytes(out)


@pytest.mark.parametrize(
    "content,mediabox,width_chars,height_chars",
    [
        (
            "BT /F1 12 Tf 1 0 0 1 100000 700 Tm (A) Tj ET",
            "[0 0 300 800]",
            41,
            62,
        ),
        (
            "BT /F1 12 Tf 1 0 0 1 72 -100000 Tm (A) Tj ET",
            "[0 0 300 800]",
            41,
            62,
        ),
        ("BT /F1 12 Tf 72 700 Td (A) Tj ET", "[0 0 30000 800]", 1000, 62),
        ("BT /F1 12 Tf 72 700 Td (A) Tj ET", "[0 0 300 100000]", 41, 1000),
    ],
)
def test_extract_text_layout_clamps_geometry(
    content, mediabox, width_chars, height_chars
):
    with pdfplumber.open(io.BytesIO(build_pdf(content, mediabox))) as pdf:
        text = pdf.pages[0].extract_text(layout=True)

    assert "A" in text
    assert len(text) <= (width_chars + 2) * (height_chars + 2)


@pytest.mark.parametrize(
    "kwargs,width_chars,height_chars",
    [
        ({"layout_width_chars": 5000}, 1000, 62),
        ({"layout_height_chars": 5000}, 41, 1000),
    ],
)
def test_extract_text_layout_clamps_explicit_dimensions(
    kwargs, width_chars, height_chars
):
    pdf_bytes = build_pdf("BT /F1 12 Tf 72 700 Td (A) Tj ET", "[0 0 300 800]")
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        text = pdf.pages[0].extract_text(layout=True, **kwargs)

    assert "A" in text
    assert len(text) <= (width_chars + 2) * (height_chars + 2)


def test_extract_text_layout_empty_text_on_tiny_page():
    pdf_bytes = build_pdf(
        "BT /F1 12 Tf 0.2 0.2 Td (|) Tj ET",
        "[0 0 1 1]",
        cmap=TO_UNICODE_EMPTY,
    )
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        assert pdf.pages[0].extract_text(layout=True) == ""
