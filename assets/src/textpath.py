"""Render text to SVG <path> outlines so the README graphics look the same everywhere (GitHub
does not load web fonts inside SVG images)."""
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

import os
DIR = os.environ.get("FONT_DIR", os.path.join(os.path.dirname(__file__), "fonts")) + "/"
_cache = {}


def _load(key):
    if key not in _cache:
        data = open(DIR + key + ".ttf", "rb").read()
        face = hb.Face(data)
        font = hb.Font(face)
        tt = TTFont(DIR + key + ".ttf")
        _cache[key] = (font, tt, tt.getGlyphSet(), tt["head"].unitsPerEm)
    return _cache[key]


def measure(key, size, s, ls=0.0):
    font, tt, gs, upem = _load(key)
    buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    total = sum(p.x_advance for p in buf.glyph_positions) * size / upem
    return total + ls * size * len(s)


def text(key, size, x, y, s, fill, anchor="start", ls=0.0, extra=""):
    """ls = letter spacing in em. Returns (svg, width)."""
    font, tt, gs, upem = _load(key)
    buf = hb.Buffer(); buf.add_str(s); buf.guess_segment_properties()
    hb.shape(font, buf, {"kern": True, "liga": True})
    order = tt.getGlyphOrder()
    sc = size / upem
    w = measure(key, size, s, ls)
    cx = x - (w if anchor == "end" else w / 2 if anchor == "middle" else 0)
    pen = SVGPathPen(gs, ntos=lambda v: ("%.1f" % v).rstrip("0").rstrip("."))
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        name = order[info.codepoint]
        t = TransformPen(pen, (sc, 0, 0, -sc, cx + pos.x_offset * sc, y - pos.y_offset * sc))
        gs[name].draw(t)
        cx += pos.x_advance * sc + ls * size
    d = pen.getCommands()
    return f'<path {extra} fill="{fill}" d="{d}"/>', w
