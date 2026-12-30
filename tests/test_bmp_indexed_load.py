# The MIT License (MIT)
#
# Copyright (c) 2019 Matt Land
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""
`adafruit_imageload.tests.test_bmp_indexed_load`
====================================================

* Author(s):  Matt Land

"""

import io
import os
import struct
from unittest import TestCase, mock

from adafruit_imageload import load
from adafruit_imageload.bmp import indexed

from .displayio_shared_bindings import Bitmap_C_Interface, Palette_C_Interface


def _fake_bitmaptools_readinto(  # noqa: PLR0913
    bitmap,
    file,
    *,
    bits_per_pixel,
    element_size=1,
    reverse_pixels_in_element=False,
    swap_bytes_in_element=False,
    reverse_rows=False,
):
    """Python port of bitmaptools.readinto for 8 bits per pixel."""
    assert bits_per_pixel == 8 and not swap_bytes_in_element
    elements_per_row = (bitmap.width * bits_per_pixel + element_size * 8 - 1) // (element_size * 8)
    row_size = element_size * elements_per_row
    for y in range(bitmap.height):
        row = file.read(row_size)
        y_draw = bitmap.height - 1 - y if reverse_rows else y
        for x in range(bitmap.width):
            bitmap[x, y_draw] = row[x]


def _make_8bit_bmp(rows, top_down):
    """Build an uncompressed 8-bit BMP from top-to-bottom rows of indices."""
    width = len(rows[0])
    height = len(rows)
    stride = (width + 3) & ~3
    stored_rows = rows if top_down else rows[::-1]
    data = b"".join(bytes(row) + b"\x00" * (stride - width) for row in stored_rows)
    colors = 256
    data_offset = 14 + 40 + colors * 4
    dib = struct.pack(
        "<IiiHHIIiiII",
        40,
        width,
        -height if top_down else height,
        1,
        8,
        0,
        len(data),
        2835,
        2835,
        colors,
        0,
    )
    header = b"BM" + struct.pack("<IHHI", data_offset + len(data), 0, 0, data_offset)
    palette = b"".join(bytes((i, i, i, 0)) for i in range(colors))
    return header + dib + palette + data


class TestBmpIndexedLoad(TestCase):
    def test_order_bgra_to_rgba(self):
        test_file = os.path.join(os.path.dirname(__file__), "..", "examples", "images", "4bit.bmp")

        bitmap, palette = load(
            file_or_filename=test_file,
            bitmap=Bitmap_C_Interface,
            palette=Palette_C_Interface,
        )
        self.assertTrue(isinstance(bitmap, Bitmap_C_Interface), bitmap)
        self.assertEqual(16, bitmap.colors)
        self.assertEqual(15, bitmap.width)
        self.assertEqual(17, bitmap.height)

        bitmap.validate()
        # uncomment line below to see a string representation of the object
        # self.fail(str(bitmap))
        self.assertEqual(5, bitmap[0])  # check first row
        self.assertEqual(5, bitmap[11, 1])  # check second row

        self.assertEqual(16, palette.num_colors)
        palette.validate()
        # make sure bye order swapped
        self.assertTrue(palette[4] in [b"\x9d\x00\xff\x00", b"\x9d\x00\xff"])
        # uncomment line below to see a string representation of the object
        # self.fail(str(palette))

    def test_row_order_with_bitmaptools_readinto(self):
        rows = [[1, 2, 3], [4, 5, 6]]
        for top_down in (False, True):
            with self.subTest(top_down=top_down), mock.patch.object(
                indexed, "_bitmap_readinto", _fake_bitmaptools_readinto
            ):
                bitmap, _ = load(
                    io.BytesIO(_make_8bit_bmp(rows, top_down)),
                    bitmap=Bitmap_C_Interface,
                    palette=Palette_C_Interface,
                )
                for y, row in enumerate(rows):
                    for x, value in enumerate(row):
                        self.assertEqual(value, bitmap[x, y])
