import pytest

from pdfplumber.utils import resolve_all

collect = pytest.importorskip("pdfplumber._attrs").collect


def test_filter_and_resolve():
    fields = {
        "bbox": (0, 1.25, -0.0, 3),
        "ignored": object(),
        "text": "abc",
        "nested": [{"data": (True, None, b"raw")}],
    }
    allowed = {"nested", "bbox", "text"}
    result = collect(fields, allowed, resolve_all)
    expected = {k: resolve_all(v) for k, v in fields.items() if k in allowed}
    assert list(result.items()) == list(expected.items())
    assert result["bbox"] is not fields["bbox"]
    assert result["nested"][0] is not fields["nested"][0]
    allowed.remove("bbox")
    assert list(collect(fields, allowed, resolve_all)) == ["text", "nested"]


def test_callback_errors_and_mutation():
    fields = {"value": [], "next": 1}
    allowed = set(fields)

    def fail(value):
        raise ValueError("resolution failed")

    with pytest.raises(ValueError, match="resolution failed"):
        collect(fields, allowed, fail)

    def mutate(value):
        fields.clear()
        return value

    with pytest.raises(RuntimeError):
        collect(fields, allowed, mutate)
