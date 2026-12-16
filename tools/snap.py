"""Where a parted pair would pinch: the axis region in which a glyph shows its .join form instead.

The kiss pass parts two strokes that only graze, corner to corner, by rounding both corners (kr._kiss). At ROND 0
they overlap with square corners; at the master where they part, a clear gap is left between them. Interpolated in
between, the corners round off until the strokes touch at a point and then come apart: a pinch, at some ROND that
depends on the weight. Across that band the font shows the glyph's .join form instead (no kiss pass: both strokes
overlap with square corners, as drawn), switched by the rvrn feature.

The band is measured on the interpolated outlines the way the font draws them, normalized coordinates after avar:
it starts where the overlap left between the pair is under half of what it is at ROND 0, and ends where the gap
between them reaches the clearance the kiss pass parts at (KISS_MIN, KISS_F), less a quarter.
"""
import sys
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import kr
from shapely.geometry import Polygon

WN = (-1.0, 0.0, 0.53997802734375, 1.0)     # wght masters, normalized after avar
WSTEP = 0.05
RSTEP = 2
# wght samples: every WSTEP, and the masters, so that each master shows exactly what is measured at it
SAMPLES = sorted({round(-1 + s * WSTEP, 6) for s in range(int(round(2 / WSTEP)) + 1)} | set(WN))


def _lerp(a, b, f):
    if a is None: return None
    return [(oa[0],) + tuple((pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f) for pa, pb in zip(oa[1:], ob[1:]))
            for oa, ob in zip(a, b)]


def _interp(B, c, wn, r):
    """contour c at normalized wght wn and user ROND r, piecewise bilinear between the masters"""
    for i in range(3):
        if wn <= WN[i + 1] + 1e-9: break
    fw = (wn - WN[i]) / (WN[i + 1] - WN[i])
    j, fr = (0, r / 50) if r <= 50 else (1, (r - 50) / 50)
    lo = _lerp(B[(i, j)][c], B[(i, j + 1)][c], fr)
    hi = _lerp(B[(i + 1, j)][c], B[(i + 1, j + 1)][c], fr)
    return _lerp(lo, hi, fw)


def _poly(ops):
    return Polygon(kr.flat_ops(ops, 12)).buffer(0)


def _need(th, wn):
    """the clearance the kiss pass parts at, for the thinner stroke, between the masters"""
    for i in range(3):
        if wn <= WN[i + 1] + 1e-9: break
    f = (wn - WN[i]) / (WN[i + 1] - WN[i])
    t = th[i] + (th[i + 1] - th[i]) * f
    return max(kr.KISS_MIN, kr.KISS_F * t)


def _corners(wn, r):
    """the masters an outline at (wn, r) is interpolated from: (wght index, ROND index)"""
    ws = [i for i, w in enumerate(WN) if abs(w - wn) < 1e-6]
    if not ws:
        i = max(k for k in range(3) if WN[k] < wn); ws = [i, i + 1]
    rs = [r // 50] if r % 50 == 0 else [r // 50, r // 50 + 1]
    return [(i, j) for i in ws for j in rs]


def band(B, pairs, th):
    """-> [(wn, [(r_lo, r_hi), ...])] per wght sample: the ROND ranges (user units) where any pair is mid-way.
    A pair can only pinch between masters at least one of which parts it; at a master itself it is as designed."""
    out = []
    for wn in SAMPLES:
        bads = set()
        for (c1, c2), tp in zip(pairs, th):
            parted = {(i, j) for i in range(4) for j in range(3)
                      if _poly(B[(i, j)][c1]).distance(_poly(B[(i, j)][c2])) >= 0.75 * max(kr.KISS_MIN, kr.KISS_F * tp[i])}
            P0, Q0 = _poly(_interp(B, c1, wn, 0)), _poly(_interp(B, c2, wn, 0))
            ov0 = P0.intersection(Q0).area
            need = 0.75 * _need(tp, wn)
            for r in range(RSTEP, 101, RSTEP):
                cs = _corners(wn, r)
                if len(cs) == 1 or not parted & set(cs): continue
                P, Q = _poly(_interp(B, c1, wn, r)), _poly(_interp(B, c2, wn, r))
                if P.intersects(Q):
                    bad = P.intersection(Q).area < 0.5 * ov0
                else:
                    bad = P.distance(Q) < need
                if bad: bads.add(r)
        runs = []                                   # each bad r stands for half a step either side
        h = RSTEP / 2
        for r in sorted(bads):
            if runs and runs[-1][1] == r - h: runs[-1][1] = r + h
            else: runs.append([max(0, r - h), min(100, r + h)])
        out.append((wn, [tuple(x) for x in runs]))
    return out


def analyse(cp):
    """-> (pairs, band) for a glyph the kiss pass parts somewhere, else None; leaves kr.KISS_ON as it found it"""
    B = kr.build(cp)
    pairs = kr.PARTS_OF.get(cp, [])
    if not pairs: return None
    Gs = kr.LAST_E[cp][0]
    th = [[min(G['th'][c1], G['th'][c2]) for G in Gs] for c1, c2 in pairs]
    return B, pairs, band(B, pairs, th)


def boxes(bd):
    """band samples -> condition boxes [((wlo, whi), (rlo, rhi))] in normalized coordinates: each sample's ranges
    hold halfway to its neighbours"""
    out = []
    for k, (wn, runs) in enumerate(bd):
        a = -1.0 if k == 0 else (bd[k - 1][0] + wn) / 2
        b = 1.0 if k == len(bd) - 1 else (wn + bd[k + 1][0]) / 2
        for lo, hi in runs:
            out.append(((round(a, 4), round(b, 4)), (round((lo - 50) / 50, 4), round((hi - 50) / 50, 4))))
    merged = []
    for b in out:
        for i, m in enumerate(merged):
            if m[1] == b[1] and abs(m[0][1] - b[0][0]) < 1e-6:
                merged[i] = ((m[0][0], b[0][1]), b[1]); break
        else:
            merged.append(b)
    return merged


if __name__ == '__main__':
    for ch in sys.argv[1]:
        res = analyse(ord(ch))
        if not res: print(ch, 'no parts'); continue
        B, pairs, bd = res
        print(ch, pairs)
        for wn, runs in bd[::4]: print('   wn %+.2f  ROND %s' % (wn, runs))
        print('   boxes', boxes(bd))
