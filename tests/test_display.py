#!/usr/bin/env python
import io
import logging
import os
import unittest
from zipfile import ZipFile

import PIL.Image
import pytest

import pdfplumber
from pdfplumber.table import TableFinder

logging.disable(logging.ERROR)

HERE = os.path.abspath(os.path.dirname(__file__))


@pytest.mark.parametrize("dimension,pixels", [("width", 503), ("height", 805)])
def test_to_image_size_with_cropbox(dimension, pixels):
    path = os.path.join(HERE, "pdfs/issue-1054-example.pdf")
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        image = page.to_image(**{dimension: pixels})
        assert image.bbox == page.cropbox

    assert getattr(image.original, dimension) == pixels
    assert image.original.getextrema()[0][0] < 255
    x0, top, x1, bottom = image.bbox
    for length, raster_size in zip((x1 - x0, bottom - top), image.original.size):
        assert abs(length * image.scale - raster_size) <= 1
    for fraction in (0, 0.25, 0.5, 0.75, 1):
        point = (x0 + fraction * (x1 - x0), top + fraction * (bottom - top))
        for coordinate, raster_size in zip(
            image._reproject(point), image.original.size
        ):
            assert abs(coordinate - int(fraction * raster_size)) <= 1


class Test(unittest.TestCase):
    @classmethod
    def setup_class(self):
        path = os.path.join(HERE, "pdfs/nics-background-checks-2015-11.pdf")
        self.pdf = pdfplumber.open(path)
        self.im = self.pdf.pages[0].to_image()

    @classmethod
    def teardown_class(self):
        self.pdf.close()

    def test_basic_conversion(self):
        self.im.reset()
        self.im.draw_rects(self.im.page.rects)
        self.im.draw_circle(self.im.page.chars[0])
        self.im.draw_line(self.im.page.edges[0])
        self.im.draw_vlines([10])
        self.im.draw_hlines([10])

    def test_width_height(self):
        p = self.pdf.pages[0]
        with pytest.raises(ValueError):
            p.to_image(resolution=72, height=100)

        im = p.to_image(width=503)
        assert im.original.width == 503

        im = p.to_image(height=805)
        assert im.original.height == 805

    def test_debug_tablefinder(self):
        self.im.reset()
        settings = {"horizontal_strategy": "text", "intersection_tolerance": 5}
        self.im.debug_tablefinder(settings)
        finder = TableFinder(self.im.page, settings)
        self.im.debug_tablefinder(finder)

        self.im.debug_tablefinder(None)

        # https://github.com/jsvine/pdfplumber/issues/1237
        self.im.debug_tablefinder(table_settings={})

        with pytest.raises(ValueError):
            self.im.debug_tablefinder(0)

    def test_bytes_stream_to_image(self):
        path = os.path.join(HERE, "pdfs/nics-background-checks-2015-11.pdf")
        page = pdfplumber.PDF(io.BytesIO(open(path, "rb").read())).pages[0]
        page.to_image()

    def test_curves(self):
        path = os.path.join(HERE, "../examples/pdfs/ag-energy-round-up-2017-02-24.pdf")
        page = pdfplumber.open(path).pages[0]
        im = page.to_image()
        im.draw_lines(page.curves)

    def test_cropped(self):
        im = self.pdf.pages[0].crop((10, 20, 30, 50)).to_image()
        assert im.original.size == (20, 30)

    def test_cropbox(self):
        path = os.path.join(HERE, "pdfs/issue-1054-example.pdf")
        with pdfplumber.open(path) as pdf:
            im = pdf.pages[0].to_image()
            assert im.original.size == (596, 842)
            im = pdf.pages[0].to_image(force_mediabox=True)
            assert im.original.size == (2227, 2923)

    def test_copy(self):
        assert self.im.copy().original == self.im.original

    def test_outline_words(self):
        self.im.outline_words(
            stroke="blue",
            fill=(0, 200, 10),
            stroke_width=2,
            x_tolerance=5,
            y_tolerance=5,
            keep_blank_chars=True,
        )

    def test_outline_chars(self):
        self.im.outline_chars(stroke="blue", fill=(0, 200, 10), stroke_width=2)

    def test__repr_png_(self):
        png = self.im._repr_png_()
        assert isinstance(png, bytes)
        assert 20000 < len(png) < 80000

    def test_no_quantize(self):
        b = io.BytesIO()
        self.im.save(b, "PNG", quantize=False)
        assert len(b.getvalue()) > len(self.im._repr_png_())

    def test_antialias(self):
        aa = self.pdf.pages[0].to_image(antialias=True)
        assert len(aa._repr_png_()) > len(self.im._repr_png_())

    def test_decompression_bomb(self):
        original_max = PIL.Image.MAX_IMAGE_PIXELS
        PIL.Image.MAX_IMAGE_PIXELS = 10
        # Previously, this raised PIL.Image.DecompressionBombError
        self.pdf.pages[0].to_image()
        PIL.Image.MAX_IMAGE_PIXELS = original_max

    def test_password(self):
        path = os.path.join(HERE, "pdfs/password-example.pdf")
        with pdfplumber.open(path, password="test") as pdf:
            pdf.pages[0].to_image()

    def test_acroform_widgets_rendered(self):
        # See https://github.com/jsvine/pdfplumber/issues/1367
        # Filled AcroForm field content should be drawn into the rendered
        # bitmap, which requires PDFium's form environment to be initialized.
        path = os.path.join(HERE, "pdfs/federal-register-2020-17221.pdf")
        with pdfplumber.open(path) as pdf:
            im = pdf.pages[0].to_image(resolution=150)
        # This region contains a filled form field that is blank unless the
        # form environment is initialized before rendering.
        region = im.original.crop((88, 26, 171, 67))
        colors = region.getcolors(maxcolors=region.size[0] * region.size[1])
        non_white = sum(count for count, color in colors if color != (255, 255, 255))
        assert non_white > 0

    def test_zip(self):
        # See https://github.com/jsvine/pdfplumber/issues/948
        # reproducer.py
        path = os.path.join(HERE, "pdfs/issue-948.zip")
        with ZipFile(path) as zip_file:
            with zip_file.open("dummy.pdf") as pdf_file:
                with pdfplumber.open(pdf_file) as pdf:
                    page = pdf.pages[0]
                    page.to_image()
