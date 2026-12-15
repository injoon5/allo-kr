"""Compare the variable font's instances with the generator's own outlines at every weight/roundness master."""
import sys, pickle, random
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import paths
import numpy as np
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
import kr, buildvf, verify
from fontTools.pens.basePen import BasePen


class Flat(BasePen):
    def __init__(self, gs):
        super().__init__(gs); self.cs = []
    def _moveTo(self, p): self.cs.append([p])
    def _lineTo(self, p): self.cs[-1].append(p)
    def _qCurveToOne(self, c, p):
        a = self.cs[-1][-1]
        for i in range(1, 9):
            t = i / 8; m = 1 - t
            self.cs[-1].append((m * m * a[0] + 2 * m * t * c[0] + t * t * p[0], m * m * a[1] + 2 * m * t * c[1] + t * t * p[1]))


def _rpoly(pts):
    """polygon of a contour that may have sub-unit loops where collapsed corner points were rounded apart:
    everything the outline encloses (what a non-zero rasteriser fills)"""
    from shapely.geometry import Polygon
    from shapely.validation import make_valid
    from shapely.ops import unary_union
    p = Polygon(pts)
    if p.is_valid: return p
    parts = [g for g in getattr(make_valid(p), 'geoms', [make_valid(p)]) if g.geom_type in ('Polygon', 'MultiPolygon')]
    return unary_union(parts)


def ink_tt(glyph, glyf):
    pen = Flat(None); glyph.draw(pen, glyf)
    fl = [c[::-1] for c in pen.cs if len(c) > 2]
    ars = [kr.area(f) for f in fl]
    from shapely.ops import unary_union
    return unary_union(list(kr._ink([_rpoly(f) for f in fl], ars).values()))


def main(path, n=120):
    font0 = TTFont(path)
    cmap = font0.getBestCmap()
    cps = [c for c in cmap if 0xAC00 <= c <= 0xD7A3]
    random.seed(2); cps = random.sample(cps, min(n, len(cps)))
    ALL = [(mi, ri) for mi in range(4) for ri in range(3)]
    ref = {}
    for cp in cps:
        B = kr.build(cp)
        ref[cp] = [verify.ink_of(B[k], 16) for k in ALL]
    W = (100, 400, 700, 900); R = (0, 50, 100)
    worst = {}
    for k, (mi, ri) in enumerate(ALL):
        inst = instantiateVariableFont(TTFont(path), {'wght': W[mi], 'ROND': R[ri], 'opsz': 14})
        gl = inst['glyf']; mx = 0; who = None; devs = []
        for cp in cps:
            a = ink_tt(gl[cmap[cp]], gl); b = ref[cp][k]
            d = max(a.hausdorff_distance(b), 0.0) if not a.is_empty else 999
            devs.append(d)
            if d > mx: mx = d; who = chr(cp)
        worst[(W[mi], R[ri])] = (round(mx, 1), who, round(float(np.percentile(devs, 95)), 1))
        assert inst['hmtx'][cmap[cps[0]]][0] == buildvf.ADV
    for k, v in worst.items(): print(k, 'max dev', v[0], v[1], 'p95', v[2])
    for o, exp in ((9, buildvf.ADV + 34), (32, buildvf.ADV - 52)):
        inst = instantiateVariableFont(TTFont(path), {'wght': 400, 'ROND': 50, 'opsz': o})
        g = inst['glyf'][cmap[cps[0]]]; g0 = font0['glyf'][cmap[cps[0]]]
        print('opsz', o, 'advance', inst['hmtx'][cmap[cps[0]]][0], 'expected', exp, 'x shift', g.xMin - g0.xMin)

if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 120)
