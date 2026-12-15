"""Shape checks on the generated outlines: leftover sharp convex corners (nubs), new notches, tiny gaps."""
import sys, math, random, collections
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import paths
import kr
from shapely.ops import unary_union
from shapely.geometry import Point


def ink_of(ops_list, n=12):
    fl = [kr.flat_ops(o, n) for o in ops_list]
    ars = [kr.area(f) for f in fl]
    return unary_union(list(kr._ink([kr._poly(f) for f in fl], ars).values()))


def corners(geom, thr=35.0, min_edge=0.3):
    """(point, turn) of outline vertices turning more than thr degrees; positive = convex ink corner"""
    out = []
    for pg in (geom.geoms if hasattr(geom, 'geoms') else [geom]):
        if pg.geom_type != 'Polygon': continue
        for ring, inner in [(pg.exterior, False)] + [(r, True) for r in pg.interiors]:
            pts = list(ring.coords[:-1])
            pts = [p for k, p in enumerate(pts) if math.dist(p, pts[k - 1]) > min_edge]
            n = len(pts)
            if n < 3: continue
            if (kr.area(pts) > 0) == inner: pts.reverse()
            for k in range(n):
                a = pts[k - 1]; p = pts[k]; b = pts[(k + 1) % n]
                d1 = kr._unit(p[0] - a[0], p[1] - a[1]); d2 = kr._unit(b[0] - p[0], b[1] - p[1])
                t = math.degrees(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1]))
                if abs(t) > thr: out.append((p, t))
    return out


R = 4.0


def _parts(g, amin):
    return [q for q in (g.geoms if hasattr(g, 'geoms') else [g]) if q.geom_type == 'Polygon' and q.area > amin]


def check(cp):
    try:
        return _check(cp)
    except Exception as e:
        return [(-1, 'error', (0, 0), repr(e)[:80])]


def _check(cp):
    """-> list of (master, kind, point, size). A nub is ink that a disc of radius R cannot reach from inside
    (a sharp convex corner left on the rounded outline); a notch is the same for the background, where the
    sharp outline had no inner corner."""
    res = []
    try:
        B = kr.build(cp)
    except Exception as e:
        return [(-1, 'error', (0, 0), repr(e)[:80])]
    for mi in range(len(kr.MASTERS)):
        sharp = ink_of(B[(mi, 0)])
        rnd = ink_of(B[(mi, 2)])
        for q in _parts(rnd.difference(rnd.buffer(-R).buffer(R)), 1.2):
            c = q.representative_point(); res.append((mi, 'nub', (round(c.x), round(c.y)), round(q.area, 1)))
        old = sharp.buffer(R).buffer(-R).difference(sharp).buffer(3.0)
        for q in _parts(rnd.buffer(R).buffer(-R).difference(rnd), 1.2):
            if not q.intersects(old):
                c = q.representative_point(); res.append((mi, 'notch', (round(c.x), round(c.y)), round(q.area, 1)))
        if abs(rnd.area - sharp.area) > 0.25 * sharp.area:
            res.append((mi, 'area', (0, 0), round(rnd.area / sharp.area, 2)))
    return res


if __name__ == '__main__':
    from multiprocessing import Pool
    random.seed(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    n = int(sys.argv[1])
    cps = list(range(0xAC00, 0xD7A4)) if n == 0 else random.sample(range(0xAC00, 0xD7A4), n)
    with Pool(4) as pool:
        out = pool.map(check, cps, chunksize=20)
    cnt = collections.Counter(); ex = collections.defaultdict(list)
    for cp, r in zip(cps, out):
        for mi, kind, p, s in r:
            cnt[(mi, kind)] += 1; ex[(mi, kind)].append(chr(cp))
    bad = sum(1 for r in out if r)
    print('glyphs', len(cps), 'with findings', bad)
    for k in sorted(cnt): print(k, cnt[k], ''.join(dict.fromkeys(ex[k]))[:60])
    import pickle; pickle.dump(dict(zip(cps, out)), open(paths.build('verify%s.pkl' % ('_all' if n == 0 else '')), 'wb'))
