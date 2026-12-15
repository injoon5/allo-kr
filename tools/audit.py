"""Outline audit of the rounded ink (union of the strokes), per syllable, master and ROND.
kink   a convex turn of more than KINK degrees within 3 units of outline (a corner left sharp or a seam)
notch  a concave turn with rounded (convex) outline close on both sides: a dent between two rounded bumps
gap    a place where two parts of the ink come closer than GAP units without touching
Usage: audit.py ks|all|CHARS [out.pkl]"""
import sys, math, pickle
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import kr, paths
from shapely.geometry import Polygon
from shapely.ops import unary_union

KINK = 14.0
STEP = 0.5


def ink(contours):
    polys = []
    for ops in contours:
        if not ops: continue
        pts = kr.flat_ops(ops, 32)
        if len(pts) < 3: continue
        polys.append((kr.area(pts), Polygon(pts).buffer(0)))
    sol = unary_union([p for a, p in polys if a > 0])
    holes = [p for a, p in polys if a < 0]
    return sol.difference(unary_union(holes)) if holes else sol


def rings(g):
    for pg in getattr(g, 'geoms', [g]):
        if pg.geom_type != 'Polygon': continue
        yield pg.exterior, False
        for r in pg.interiors: yield r, True


def turns(ring, inner):
    L = ring.length
    n = max(int(L / STEP), 12)
    pts = [ring.interpolate(k * L / n).coords[0] for k in range(n)]
    if (kr.area(pts) > 0) == inner: pts.reverse()
    d = []
    for k in range(n):
        a, b = pts[k], pts[(k + 1) % n]
        l = math.dist(a, b) or 1e-9
        d.append(((b[0] - a[0]) / l, (b[1] - a[1]) / l))
    t = []
    for k in range(n):
        d1, d2 = d[k - 1], d[k]
        t.append(math.degrees(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1])))
    return pts, t


def window(t, k, w):
    n = len(t)
    return sum(t[(k + j) % n] for j in range(-w, w + 1))


def check_ink(R, th):
    kinks = []; notches = []
    for ring, inner in rings(R):
        pts, t = turns(ring, inner)
        n = len(t)
        w = 1                                   # turning within one unit of outline
        ws = [t[k] + t[(k + 1) % n] for k in range(n)]
        for k in range(n):
            # local extreme of the windowed turning
            if ws[k] > KINK and ws[k] >= ws[k - 1] and ws[k] > ws[(k + 1) % n]:
                kinks.append((round(pts[k][0]), round(pts[k][1]), round(ws[k])))
            if ws[k] < -KINK and ws[k] <= ws[k - 1] and ws[k] < ws[(k + 1) % n]:
                # convex turning just before and after: a dent between two bumps
                r = int(0.25 * th / STEP)
                before = sum(t[(k - j) % n] for j in range(w + 1, w + 1 + r))
                after = sum(t[(k + j) % n] for j in range(w + 1, w + 1 + r))
                if before > 25 and after > 25:
                    notches.append((round(pts[k][0]), round(pts[k][1]), round(ws[k]), round(min(before, after))))
    # near gaps
    g = max(6.0, 0.10 * th)
    F = unary_union([Polygon(pg.exterior) for pg in getattr(R, 'geoms', [R]) if pg.geom_type == 'Polygon'])
    C = F.buffer(g / 2, quad_segs=8).buffer(-g / 2, quad_segs=8).difference(F)
    gaps = []
    for q in getattr(C, 'geoms', [C]):
        if q.is_empty or q.area < 0.6 * g * g: continue
        c = q.centroid
        gaps.append((round(c.x), round(c.y), round(q.area)))
    return kinks, notches, gaps


def check(cp):
    res = {}
    try:
        B = kr.build(cp)
        for mi in range(4):
            th = [kr.thickness(kr.flat_ops(o, 8)) for o in B[(mi, 0)] if o and len(o) > 2]
            t = max([x for x in th if x > 0] or [1])
            for ri in (1, 2):
                res[(mi, ri)] = check_ink(ink(B[(mi, ri)]), t)
    except Exception as e:
        import traceback
        res['error'] = traceback.format_exc()
    return cp, res


if __name__ == '__main__':
    from multiprocessing import Pool
    which = sys.argv[1]
    if which == 'ks':
        cps = sorted(int(x, 16) for x in open(paths.build('ks.txt')).read().split(',') if 0xAC00 <= int(x, 16) <= 0xD7A3)
    elif which == 'all':
        cps = list(range(0xAC00, 0xD7A4))
    else:
        cps = [ord(c) for c in which]
    out_path = sys.argv[2] if len(sys.argv) > 2 else paths.build('audit.pkl')
    with Pool(4) as pool:
        out = dict(pool.imap_unordered(check, cps, chunksize=4))
    pickle.dump(out, open(out_path, 'wb'))
    if len(cps) <= 40:
        for cp in cps:
            r = out[cp]
            if 'error' in r: print(chr(cp), r['error']); continue
            for k, (a, b, c) in sorted(r.items()):
                if a or b or c: print(chr(cp), k, 'kink', a, 'notch', b, 'gap', c)
