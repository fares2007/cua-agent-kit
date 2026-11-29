"""Minimal PNG decoding and pixel-difference helpers for eval evidence.

The harness avoids a Pillow dependency so ``uv run evals/run.py`` works with a
fresh Python 3.13 installation. Only the PNG subset emitted by cua-driver is
supported: 8-bit RGB or RGBA, non-interlaced.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path


class PngDecodeError(ValueError):
    pass


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def decode_png(path: str | Path) -> tuple[int, int, int, bytes]:
    """Return ``(width, height, bytes_per_pixel, packed_rgb_or_rgba)``."""
    data = Path(path).read_bytes()
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise PngDecodeError("not a PNG file")
    pos = 8
    width = height = bit_depth = color_type = interlace = None
    compressed = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        kind = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, bit_depth, color_type, _compression, _filter, interlace = struct.unpack(">IIBBBBB", chunk)
        elif kind == b"IDAT":
            compressed.extend(chunk)
        elif kind == b"IEND":
            break
    if width is None or height is None or bit_depth is None or color_type is None:
        raise PngDecodeError("missing IHDR")
    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise PngDecodeError(
            f"unsupported PNG encoding: bit_depth={bit_depth}, color_type={color_type}, interlace={interlace}"
        )
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    try:
        raw = zlib.decompress(bytes(compressed))
    except zlib.error as exc:
        raise PngDecodeError(f"invalid zlib stream: {exc}") from exc
    expected = (stride + 1) * height
    if len(raw) < expected:
        raise PngDecodeError(f"truncated pixel stream: {len(raw)} < {expected}")

    output = bytearray(width * height * bpp)
    previous = bytearray(stride)
    src = 0
    dst = 0
    for _y in range(height):
        filter_type = raw[src]
        src += 1
        row = bytearray(raw[src : src + stride])
        src += stride
        if filter_type == 0:
            pass
        elif filter_type == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif filter_type == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + previous[i]) & 0xFF
        elif filter_type == 3:  # Average
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = previous[i]
                row[i] = (row[i] + ((left + up) // 2)) & 0xFF
        elif filter_type == 4:  # Paeth
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = previous[i]
                upper_left = previous[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, upper_left)) & 0xFF
        else:
            raise PngDecodeError(f"unknown PNG row filter {filter_type}")
        output[dst : dst + stride] = row
        dst += stride
        previous = row
    return width, height, bpp, bytes(output)


def compare_pngs(
    before_path: str | Path,
    after_path: str | Path,
    *,
    edge_margin: int = 8,
    sample_step: int = 2,
) -> dict[str, float | int]:
    """Compare two same-sized PNGs, ignoring a small outer margin.

    Returns mean absolute grayscale delta and the fraction of sampled pixels
    whose grayscale delta exceeds 24. The margins avoid title-bar and scrollbar
    noise; the eval uses this only as a coarse independent motion check.
    """
    w1, h1, bpp1, pix1 = decode_png(before_path)
    w2, h2, bpp2, pix2 = decode_png(after_path)
    width = min(w1, w2)
    height = min(h1, h2)
    if width <= edge_margin * 2 or height <= edge_margin * 2:
        raise PngDecodeError("image too small after applying margin")
    total = 0
    changed = 0
    delta_sum = 0
    for y in range(edge_margin, height - edge_margin, sample_step):
        row1 = y * w1 * bpp1
        row2 = y * w2 * bpp2
        for x in range(edge_margin, width - edge_margin, sample_step):
            i1 = row1 + x * bpp1
            i2 = row2 + x * bpp2
            gray1 = (pix1[i1] * 299 + pix1[i1 + 1] * 587 + pix1[i1 + 2] * 114) // 1000
            gray2 = (pix2[i2] * 299 + pix2[i2 + 1] * 587 + pix2[i2 + 2] * 114) // 1000
            delta = abs(gray1 - gray2)
            delta_sum += delta
            if delta > 24:
                changed += 1
            total += 1
    if total == 0:
        raise PngDecodeError("no pixels sampled")
    return {
        "width": width,
        "height": height,
        "sampled_pixels": total,
        "mean_abs_delta": round(delta_sum / total, 4),
        "changed_fraction": round(changed / total, 6),
    }
