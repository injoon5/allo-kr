"""Quick static proofs straight from the generator."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.reverseContourPen import ReverseContourPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.ttLib.tables._g_l_y_f import Glyph
from PIL import Image, ImageDraw, ImageFont
import kr

SCR = paths.BUILD
ALLO = paths.ALLO
PRET = paths.PRET_VF


def tt_glyph(contours):
    tp = TTGlyphPen(None)
    pen = Cu2QuPen(ReverseContourPen(tp), 1.0)
    for ops in contours:
        pen.moveTo(ops[0][1])
        for op in ops[1:]:
            if op[0] == 'L':
                if op[1] != ops[0][1] or op is not ops[-1]: pen.lineTo(op[1])
            else:
                pen.curveTo(op[1], op[2], op[3])
        pen.closePath()
    return tp.glyph()


def build(chars, mi, rond, out):
    order = ['.notdef', 'space'] + ['uni%04X' % ord(c) for c in chars]
    fb = FontBuilder(2048, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({32: 'space', **{ord(c): 'uni%04X' % ord(c) for c in chars}})
    glyphs = {'.notdef': Glyph(), 'space': Glyph()}
    for c in chars:
        glyphs['uni%04X' % ord(c)] = tt_glyph(kr.glyph(ord(c), mi, rond))
    fb.setupGlyf(glyphs)
    for g in glyphs.values(): g.recalcBounds(fb.font['glyf'])
    fb.setupHorizontalMetrics({g: (round(kr.adv(int(g[3:], 16), kr.MASTERS[mi][1])) if g.startswith('uni') else 554, getattr(glyphs[g], 'xMin', 0) if glyphs[g].numberOfContours else 0) for g in order})
    fb.setupHorizontalHeader(ascent=1984, descent=-494)
    fb.setupNameTable({'familyName': 'AlloKRProof', 'styleName': 'R'})
    fb.setupOS2(sTypoAscender=1984, sTypoDescender=-494, usWinAscent=2061, usWinDescent=494)
    fb.setupPost()
    fb.font.save(out)
    return out


def is_h(c):
    return ord(c) in kr.ref()


def draw_line(d, x, y, text, size, hfont, wght=400, rond=50):
    lf = ImageFont.truetype(ALLO, size); lf.set_variation_by_axes([14, wght, rond])
    hf = ImageFont.truetype(hfont, size)
    run = ''; cur = None
    def flush():
        nonlocal x, run
        if run:
            f = hf if cur else lf
            d.text((x, y), run, font=f, fill=0, anchor='ls'); x += f.getlength(run); run = ''
    for ch in text:
        h = is_h(ch)
        if cur is not None and h != cur: flush()
        cur = h; run += ch
    flush()
    return x


def rows(text, out, specs=((100, 50), (400, 50), (900, 50)), size=200, ref=False, width=None, us=None):
    """specs: (wght, rond) rows; us: optional override of the weight coordinate per row"""
    chars = sorted(set(c for c in text if is_h(c)))
    H = int(size * 1.3)
    width = width or int(len(text) * size * 0.9) + 60
    im = Image.new('L', (width, H * len(specs) * (2 if ref else 1) + 10), 255); d = ImageDraw.Draw(im)
    y = 0
    for n, (wght, rond) in enumerate(specs):
        mi = [m[0] for m in kr.MASTERS].index(wght)
        f = build(chars, mi, rond, '%s/p2_%d.ttf' % (SCR, n))
        draw_line(d, 20, int(y + H * 0.8), text, size, f, wght, rond); y += H
        if ref:
            pf = ImageFont.truetype(PRET, size); pf.set_variation_by_axes([wght])
            d.text((20, int(y + H * 0.8)), text, font=pf, fill=110, anchor='ls'); y += H
    im.save(out)
