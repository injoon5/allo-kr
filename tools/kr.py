"""Hangul for Allo, derived from Pretendard's stroke contours (OFL).

For each glyph the reference contours are instanced at the design weight whose stems match Allo's target,
scaled like Interop, and Allo's corner / terminal rounding is applied to every exposed convex corner:
  free stroke ends: corner extent 0.35 x width at ROND 50 (handles 0.7038); full round at ROND 100
                    (along 0.53 w, across 0.5 w, handles 0.604 / 0.516); sharp at ROND 0
  other outer corners: extent 0.345 x stroke width per 50 ROND, handle 0.7387
  corners buried in another stroke, and concave corners, stay sharp
All masters share one point structure.
"""
import math, os, pickle, functools
import paths
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import unary_union, nearest_points
from shapely.prepared import prep

S = 0.6807
XREF, XALLO = 1236.0, 884.5
YREF, YALLO = 1028.5, 779.0
ADV = 1772
REF_TV = (68.0, 214.0, 448.0)
WGHT = (100, 400, 900)
TV = {100: 46.0, 400: 175.0, 900: 345.0}
MS = ('thin', 'regular', 'black')
KJ = 0.7387


def u_of(tv):
    t = tv / S
    a, b, c = REF_TV
    return (t - a) / (b - a) if t <= b else 1.0 + (t - b) / (c - b)


U = [u_of(TV[w]) for w in WGHT]

_ref = None


def ref():
    global _ref
    if _ref is None:
        _ref = pickle.load(open(paths.build('ref_hangul.pkl'), 'rb'))
        import os
        pp = paths.build('ref_punct.pkl')
        if os.path.exists(pp):
            _ref.update(pickle.load(open(pp, 'rb')))         # punctuation, proportional widths ('adv')
        for g in _ref.values():
            L = g['layers']
            if not all(m in L for m in ('thin', 'regular', 'black')) or not L['regular']: continue
            # stray slivers left in the source (a 2-unit triangle in one syllable) are not strokes
            junk = [ci for ci in range(len(L['regular']))
                    if max(abs(area(flat(L[m][ci]))) for m in ('thin', 'regular', 'black')) < 50.0]
            # a stroke drawn twice in the source (one copy a few units off the other) is one stroke
            R = L['regular']
            for a in range(len(R)):
                for b in range(a + 1, len(R)):
                    if a in junk or b in junk or len(R[a]) != len(R[b]): continue
                    if all(max(math.dist(p[:2], q[:2]) for p, q in zip(L[m][a], L[m][b])) < 16.0
                           for m in ('thin', 'regular', 'black')):
                        junk.append(b)
            for m in ('thin', 'regular', 'black'):
                L[m] = [c for ci, c in enumerate(L[m]) if ci not in junk]
    return _ref


def adv(cp, u=1.0):
    """advance width: Hangul is fixed, punctuation keeps the reference's own (weight dependent) widths"""
    g = ref()[cp]
    if 'advs' not in g: return ADV
    A = g['advs']
    return lerp3(A['thin'], A['regular'], A['black'], u)


def lerp3(a, b, c, u):
    return a + (b - a) * u if u <= 1 else b + (c - b) * (u - 1)


def instance(cp, u):
    """reference contours at weight coordinate u, in Allo units: [[(x, y, type)]]"""
    g = ref()[cp]
    L = g['layers']
    if 'advs' in g:
        xa = adv(cp, u) / 2; xr = xa * 2896 / 2048        # centred in its own advance
    else:
        xr, xa = XREF, XALLO
    out = []
    for ct, cr, cb in zip(L['thin'], L['regular'], L['black']):
        out.append(_unzero(_despike([(xa + (lerp3(a[0], b[0], c[0], u) - xr) * S, YALLO + (lerp3(a[1], b[1], c[1], u) - YREF) * S, b[2][0])
                                     for a, b, c in zip(ct, cr, cb)])))
    return out


def _unzero(c):
    """a straight piece that shrinks to nothing at this weight (two nodes meeting at the tip of a leg) is laid along
    the segment after it, so the corner keeps one clear turn and its rounding runs on through the node"""
    segs = segments(c); m = len(segs)
    on = [i for i in range(len(c)) if c[i][2] != 'o']
    out = None
    for k, sg in enumerate(segs):
        if sg[0] != 'L' or math.dist(sg[1], sg[2]) >= 0.5: continue
        nx = segs[(k + 1) % m]
        if _seg_len(nx) < 4.0: continue
        d = _tan_out(nx)
        idx = on[(k + 1) % len(on)]
        if out is None: out = list(c)
        x, y, t = out[idx]
        out[idx] = (x + d[0] * 0.75, y + d[1] * 0.75, t)
    return out or c


def _despike(c):
    """a short straight piece that the outline runs back along at once (a node a few units past where the curve
    beside it starts, left over from interpolating the masters) is folded away: the node moves to just past
    the other end of the piece, in the direction the outline carries on"""
    n = len(c)
    c = list(c)
    for k in range(n):
        if c[k][2] == 'o': continue
        j = (k + 1) % n
        if c[j][2] == 'o': continue                      # the piece k -> j must be straight
        A, P = c[k], c[j]
        l = math.dist(A[:2], P[:2])
        if not (0.05 < l < 10.0): continue
        d = ((P[0] - A[0]) / l, (P[1] - A[1]) / l)
        # outline after P
        q = c[(j + 1) % n]
        tn = _unit(q[0] - P[0], q[1] - P[1]) if math.dist(q[:2], P[:2]) > 1e-6 else None
        if tn and d[0] * tn[0] + d[1] * tn[1] < -0.8:
            nP = (A[0] + tn[0] * l, A[1] + tn[1] * l)
            dx, dy = nP[0] - P[0], nP[1] - P[1]
            c[j] = (nP[0], nP[1], P[2])
            if q[2] == 'o': c[(j + 1) % n] = (q[0] + dx, q[1] + dy, q[2])
            continue
        # outline before A
        r = c[k - 1]
        tp = _unit(A[0] - r[0], A[1] - r[1]) if math.dist(r[:2], A[:2]) > 1e-6 else None
        if tp and d[0] * tp[0] + d[1] * tp[1] < -0.8:
            nA = (P[0] - tp[0] * l, P[1] - tp[1] * l)
            dx, dy = nA[0] - A[0], nA[1] - A[1]
            c[k] = (nA[0], nA[1], A[2])
            if r[2] == 'o': c[k - 1] = (r[0] + dx, r[1] + dy, r[2])
    return c


# ---------- contour as segments ----------

def segments(c):
    """-> list of segments ending at each on-curve node: (kind, p0, [c1, c2,] p1), cyclic, starting after the last node"""
    n = len(c)
    on = [i for i in range(n) if c[i][2] != 'o']
    segs = []
    for a, b in zip(on, on[1:] + [on[0] + n]):
        p0 = c[a][:2]; p1 = c[b % n][:2]
        if b - a == 1:
            segs.append(('L', p0, p1))
        else:
            segs.append(('C', p0, c[(a + 1) % n][:2], c[(a + 2) % n][:2], p1))
    return segs


def flat(c, n=6):
    pts = []
    for s in segments(c):
        if s[0] == 'L':
            pts.append(s[2])
        else:
            p0, p1, p2, p3 = s[1:]
            for i in range(1, n + 1):
                t = i / n; m = 1 - t
                pts.append((m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                            m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1]))
    return pts


def area(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))


def thickness(pts):
    A = abs(area(pts)); P = sum(math.dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
    return (P - math.sqrt(max(P * P - 16 * A, 0.0))) / 4


def _unit(dx, dy):
    l = math.hypot(dx, dy)
    return (dx / l, dy / l) if l > 1e-9 else (0.0, 0.0)


def _tan_in(s):
    return _unit(s[2][0] - s[1][0], s[2][1] - s[1][1]) if s[0] == 'L' else _unit(s[4][0] - s[3][0], s[4][1] - s[3][1])


def _tan_out(s):
    return _unit(s[2][0] - s[1][0], s[2][1] - s[1][1])


def _chord(s):
    return math.dist(s[1], s[-1])


# ---------- geometry helpers ----------

def _poly(pts):
    p = Polygon(pts)
    return p if p.is_valid else p.buffer(0)


def _ink(polys, ars):
    """per solid: its polygon minus the counters nested directly in it"""
    solids = [i for i in range(len(polys)) if ars[i] > 0]
    holes = {i: [] for i in solids}
    for j in range(len(polys)):
        if ars[j] > 0: continue
        rp = polys[j].representative_point()
        best = None
        for i in solids:
            if polys[i].contains(rp) and (best is None or polys[i].area < polys[best].area):
                best = i
        if best is not None: holes[best].append(polys[j])
    return {i: (polys[i].difference(unary_union(holes[i])) if holes[i] else polys[i]) for i in solids}


def _union_corners(geom):
    """convex corners of the ink outline: (point, dir in, dir out, run before, run after), where a run is
    (length to the neighbouring corner, straight?, neighbour convex?)"""
    out = []
    for pg in (geom.geoms if hasattr(geom, 'geoms') else [geom]):
        if pg.geom_type != 'Polygon': continue
        for ring, inner in [(pg.exterior, False)] + [(r, True) for r in pg.interiors]:
            pts = list(ring.coords[:-1])
            pts = [p for k, p in enumerate(pts) if math.dist(p, pts[k - 1]) > 0.05]
            n = len(pts)
            if n < 3: continue
            if (area(pts) > 0) == inner: pts.reverse()          # ink on the left
            dirs = [_unit(pts[(k + 1) % n][0] - pts[k][0], pts[(k + 1) % n][1] - pts[k][1]) for k in range(n)]
            lens = [math.dist(pts[k], pts[(k + 1) % n]) for k in range(n)]
            turn = []
            for k in range(n):
                d1 = dirs[k - 1]; d2 = dirs[k]
                turn.append(math.degrees(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1])))
            for k in range(n):
                if turn[k] <= 25: continue
                # forward run
                L = 0.0; straight = True; j = k
                for _ in range(n):
                    L += lens[j]; j = (j + 1) % n
                    if abs(turn[j]) > 25: break
                    if abs(turn[j]) > 2.5: straight = False
                fwd = (L, straight, turn[j] > 25)
                L = 0.0; straight = True; j = k
                for _ in range(n):
                    j = (j - 1) % n; L += lens[j]
                    if abs(turn[j]) > 25: break
                    if abs(turn[j]) > 2.5: straight = False
                bwd = (L, straight, turn[j] > 25)
                out.append((pts[k], dirs[k - 1], dirs[k], bwd, fwd))
    return out


def flat_ops(ops, n=8):
    pts = []; cur = ops[0][1]
    for o in ops[1:]:
        if o[0] == 'L':
            if math.dist(o[1], cur) > 1e-9: pts.append(o[1])
        else:
            p0 = cur; p1, p2, p3 = o[1:]
            if math.dist(p0, p3) > 1e-9:
                for i in range(1, n + 1):
                    t = i / n; m = 1 - t
                    pts.append((m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
                                m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1]))
        cur = o[-1]
    return pts


def _seg_len(s):
    return _chord(s) if s[0] == 'L' else _arc(s)


def _seg_at(s, d, from_end):
    """point at distance d along the segment, measured from its end (or start)"""
    l = max(_seg_len(s), 1e-6)
    t = min(1.0, d / l)
    if from_end: t = 1.0 - t
    if s[0] == 'L':
        return (s[1][0] + (s[2][0] - s[1][0]) * t, s[1][1] + (s[2][1] - s[1][1]) * t)
    p0, p1, p2, p3 = s[1:]; m = 1 - t
    return (m ** 3 * p0[0] + 3 * m * m * t * p1[0] + 3 * m * t * t * p2[0] + t ** 3 * p3[0],
            m ** 3 * p0[1] + 3 * m * m * t * p1[1] + 3 * m * t * t * p2[1] + t ** 3 * p3[1])


# ---------- rounding ----------

def _cap_params(w, rond):
    if rond <= 50:
        f = rond / 50.0
        return 0.35 * w * f, 0.35 * w * f, 0.7038, 0.7038
    f = (rond - 50) / 50.0
    return (0.35 + 0.18 * f) * w, (0.35 + 0.15 * f) * w, 0.7038 + (0.604 - 0.7038) * f, 0.7038 + (0.516 - 0.7038) * f


def _cap_at(segs, i, side, w, rond):
    """terminal rounding of corner i whose end is the outgoing ('out') or incoming ('in') segment, w wide.
    A slanted end keeps the same visible radius at both of its corners: the radius comes from the stroke's
    width across, the tangent lengths and handles follow each corner's angle (a right angle is unchanged)."""
    n = len(segs)
    d1 = _tan_in(segs[i]); d2 = _tan_out(segs[(i + 1) % n])
    a = math.atan2(abs(d1[0] * d2[1] - d1[1] * d2[0]), d1[0] * d2[0] + d1[1] * d2[1])   # turning angle
    a = min(max(a, math.radians(40)), math.radians(140))
    al, ac, ha, hc = _cap_params(w * math.sin(a), rond)
    k = math.tan(a / 2)
    g = (math.tan(a / 4) / k) / math.tan(math.pi / 8)
    al *= k; ac *= k; ha = min(ha * g, 0.95); hc = min(hc * g, 0.95)
    return [al, ac, ha, hc] if side == 'out' else [ac, al, hc, ha]


def _trim_end(s, d):
    """segment with its end pulled back by distance d along the segment; returns (new segment, new end point)"""
    if s[0] == 'L':
        u = _unit(s[2][0] - s[1][0], s[2][1] - s[1][1])
        p = (s[2][0] - u[0] * d, s[2][1] - u[1] * d)
        return ('L', s[1], p), p
    t = max(0.0, 1.0 - d / max(_arc(s), 1e-6))
    a, b = _split(s, t)
    return a, a[-1]


def _trim_start(s, d):
    if s[0] == 'L':
        u = _unit(s[2][0] - s[1][0], s[2][1] - s[1][1])
        p = (s[1][0] + u[0] * d, s[1][1] + u[1] * d)
        return ('L', p, s[2]), p
    t = min(1.0, d / max(_arc(s), 1e-6))
    a, b = _split(s, t)
    return b, b[1]


def _arc(s):
    p0, p1, p2, p3 = s[1:]
    return 0.5 * (math.dist(p0, p1) + math.dist(p1, p2) + math.dist(p2, p3)) + 0.5 * math.dist(p0, p3)


def _split(s, t):
    p0, p1, p2, p3 = s[1:]
    l = lambda a, b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    a = l(p0, p1); b = l(p1, p2); c = l(p2, p3); d = l(a, b); e = l(b, c); f = l(d, e)
    return ('C', p0, a, d, f), ('C', f, e, c, p3)


def _collapse(s, p):
    return ('L', p, p) if s[0] == 'L' else ('C', p, p, p, p)


def round_contour(c, st, ext):
    """c: instanced contour; st: per corner 0 / 'C' (rounding) / 'L' (straight cut), the structure shared by
    all masters; ext: per corner None or (ein, eout, hin, hout) at this master, or (ein, eout, None, (c1, c2))
    with explicit control points. A rounding longer than its edge runs on into the next segment when the node
    between them is smooth; the used-up edge then collapses to a point, so the structure stays the same.
    -> ops [('M', p), ('L', p) | ('C', c1, c2, p), ...] (closed)"""
    segs = segments(c)
    n = len(segs)
    if st is None:
        ops = [('M', segs[-1][-1])]
        for s in segs:
            ops.append(('L', s[2]) if s[0] == 'L' else ('C', s[2], s[3], s[4]))
        return ops
    new = list(segs)
    corner = [None] * n
    moved = {}
    for i in range(n):
        if not st[i]: continue
        j = (i + 1) % n
        ein, eout, hin, hout = ext[i] if ext[i] else (0.0, 0.0, 0.0, 0.0)
        la = _seg_len(segs[i]); lb = _seg_len(segs[j])
        h = (i - 1) % n
        if ein > la + 1e-6 and n > 3 and not (ext[h] and max(ext[h][0], ext[h][1]) > 0):
            new[h], A = _trim_end(new[h], ein - la)
            d1 = _tan_in(new[h]); new[i] = _collapse(new[i], A); moved[h] = A
        else:
            new[i], A = _trim_end(new[i], min(ein, la))
            d1 = _tan_in(segs[i]) if segs[i][0] == 'L' or ein < 1e-6 else _tan_in(new[i])
        h = (j + 1) % n
        if eout > lb + 1e-6 and n > 3 and not (ext[j] and max(ext[j][0], ext[j][1]) > 0):
            new[h], B = _trim_start(new[h], eout - lb)
            d2 = _tan_out(new[h]); new[j] = _collapse(new[j], B); moved[j] = B
        else:
            new[j], B = _trim_start(new[j], min(eout, lb))
            d2 = _tan_out(segs[j]) if segs[j][0] == 'L' or eout < 1e-6 else _tan_out(new[j])
        if hin is None and hout[0] == 'cap':
            # a cap's handles: along the side's own tangent where the cut actually lands, or a fixed vector
            _, l1, v1, l2, v2 = hout
            c1 = (A[0] + d1[0] * l1, A[1] + d1[1] * l1) if l1 is not None else (A[0] + v1[0], A[1] + v1[1])
            c2 = (B[0] - d2[0] * l2, B[1] - d2[1] * l2) if l2 is not None else (B[0] + v2[0], B[1] + v2[1])
            corner[i] = (c1, c2, B)
        elif hin is None:
            corner[i] = (hout[0], hout[1], B)
        else:
            # handles from how far the cut actually reaches back from the corner (less than asked for when the
            # rounding runs on along a short piece that folds back)
            V = segs[i][-1]
            gi = min(ein, math.dist(A, V) * 1.02) if ein > la + 1e-6 else ein
            go = min(eout, math.dist(B, V) * 1.02) if eout > lb + 1e-6 else eout
            corner[i] = ((A[0] + d1[0] * gi * hin, A[1] + d1[1] * gi * hin),
                         (B[0] - d2[0] * go * hout, B[1] - d2[1] * go * hout), B)
    for k, p_ in moved.items():
        if corner[k] is not None: corner[k] = (p_, p_, p_)
    ops = [('M', new[0][1])]
    for i in range(n):
        s = new[i]
        ops.append(('L', s[2]) if s[0] == 'L' else ('C', s[2], s[3], s[4]))
        if corner[i] is not None:
            c1, c2, B = corner[i]
            ops.append(('C', c1, c2, B) if st[i] == 'C' else ('L', B))
    return ops


def _bez(P, t):
    m = 1 - t
    return (m ** 3 * P[0][0] + 3 * m * m * t * P[1][0] + 3 * m * t * t * P[2][0] + t ** 3 * P[3][0],
            m ** 3 * P[0][1] + 3 * m * m * t * P[1][1] + 3 * m * t * t * P[2][1] + t ** 3 * P[3][1])


def _seg_param(s, t):
    return (s[1][0] + (s[2][0] - s[1][0]) * t, s[1][1] + (s[2][1] - s[1][1]) * t) if s[0] == 'L' else _bez(s[1:], t)


def _cross_params(arc, s, N=48):
    """first crossing of the cubic arc with segment s -> (t on arc, t on s) or None"""
    a = [_bez(arc, k / N) for k in range(N + 1)]
    b = [_seg_param(s, k / N) for k in range(N + 1)]
    for i in range(N):
        p, r = a[i], (a[i + 1][0] - a[i][0], a[i + 1][1] - a[i][1])
        for k in range(N):
            q, w = b[k], (b[k + 1][0] - b[k][0], b[k + 1][1] - b[k][1])
            den = r[0] * w[1] - r[1] * w[0]
            if abs(den) < 1e-12: continue
            tt = ((q[0] - p[0]) * w[1] - (q[1] - p[1]) * w[0]) / den
            uu = ((q[0] - p[0]) * r[1] - (q[1] - p[1]) * r[0]) / den
            if -1e-9 <= tt <= 1 + 1e-9 and -1e-9 <= uu <= 1 + 1e-9:
                return (i + tt) / N, (k + uu) / N
    return None


# ---------- which corners get rounded, and by how much ----------
# Strokes stay separate, overlapping contours with the reference's own point structure, so every master is
# compatible by construction. What is rounded is decided on the union of the strokes:
#   a stroke corner that is a convex corner of the union is rounded like an Allo corner: a terminal when the
#     union has a short straight edge between two convex corners there, otherwise an outer join;
#   a stroke corner hidden under a neighbouring stroke is cut back just far enough to stay hidden once the
#     neighbour's corners are rounded;
#   everything else (inner corners, ends buried in another stroke) stays sharp.
# The point structure is the union of what any master needs; a master that does not need a cut gets a zero-size one.

TV700 = 276.0
U_MAX = 2.0
# masters of the weight axis: (wght, weight coordinate u in the reference)
MASTERS = ((100, u_of(46.0)), (400, u_of(175.0)), (700, u_of(TV700)), (900, U_MAX))
RONDS = (0.0, 50.0, 100.0)
W700 = 0.53997802734375          # where wght 700 sits between the 400 and 900 masters (after avar)
STATS = {'mismatch': 0, 'chamfer': 0, 'runaway': 0}


def _own_convex(segs, i):
    n = len(segs)
    d1 = _tan_in(segs[i]); d2 = _tan_out(segs[(i + 1) % n])
    cross = d1[0] * d2[1] - d1[1] * d2[0]; dot = d1[0] * d2[0] + d1[1] * d2[1]
    return math.degrees(math.atan2(abs(cross), dot)) > 25 and cross > 0


def _close_gaps(inst, tol=3.0, lap=2.0):
    """two strokes drawn end-on to each other with a hairline between them (a unit or two, as in the thin
    master's corners) are meant to be joined: the end is pushed into the other stroke."""
    fl = [flat(c, 12) for c in inst]
    solid = [i for i in range(len(inst)) if area(fl[i]) > 0]
    if len(solid) < 2: return inst
    polys = {i: _poly(fl[i]) for i in solid}
    out = None
    for a in solid:
        for b in solid:
            if a >= b: continue
            d = polys[a].distance(polys[b])
            if not (0.0 < d < tol): continue
            done = False
            for p, q in ((a, b), (b, a)):
                c = (out or inst)[p]; n = len(c)
                for m in range(n):
                    if c[m][2] != 'l' or c[m - 1][2] == 'o': continue
                    P0 = c[m - 1]; P1 = c[m]
                    if max(polys[q].distance(Point(P0[0], P0[1])), polys[q].distance(Point(P1[0], P1[1]))) > d + 0.5: continue
                    dx, dy = P1[0] - P0[0], P1[1] - P0[1]; l = math.hypot(dx, dy)
                    if l < 4.0: continue
                    nx, ny = dy / l * (d + lap), -dx / l * (d + lap)
                    if out is None: out = [list(k) for k in inst]
                    cc = out[p]
                    cc[m - 1] = (P0[0] + nx, P0[1] + ny, P0[2]); cc[m] = (P1[0] + nx, P1[1] + ny, P1[2])
                    done = True; STATS['closed'] = STATS.get('closed', 0) + 1
                    break
                if done: break
    return out or inst


def _flush_ends(inst):
    """a stroke end that stands a few units proud of the outer edge of the stroke it continues (the foot of ㄴ or the
    bottom bar of ㄹ sticking out past the upright by a few units in the heavy reference) is set flush with that
    edge, so the two read as one shape with one outer corner"""
    fl = [flat(c, 12) for c in inst]
    solid = [i for i in range(len(inst)) if area(fl[i]) > 0]
    if len(solid) < 2: return inst
    polys = {i: _poly(fl[i]) for i in solid}
    th = {i: thickness(fl[i]) for i in solid}
    out = None
    for a in solid:
        c = (out or inst)[a]; n = len(c)
        on = [k for k in range(n) if c[k][2] != 'o']
        segs = segments(c); m = len(segs); tA = th[a]
        for k in range(m):
            s = segs[k]
            if s[0] != 'L': continue
            pa, pb = s[1], s[2]
            w = math.dist(pa, pb)
            sa, sb = segs[k - 1], segs[(k + 1) % m]
            if not (8.0 <= w <= 1.6 * tA and w <= 0.9 * min(_seg_len(sa), _seg_len(sb))): continue
            if not (_own_convex(segs, (k - 1) % m) and _own_convex(segs, k)): continue
            ex, ey = (pb[0] - pa[0]) / w, (pb[1] - pa[1]) / w
            nx, ny = ey, -ex
            da = _tan_in(sa); db = _tan_out(sb)
            ca = da[0] * nx + da[1] * ny; cb = -(db[0] * nx + db[1] * ny)
            if ca < 0.7 or cb < 0.7: continue
            best = None
            for b in solid:
                if b == a or not polys[a].intersects(polys[b]): continue
                tB = th[b]
                for q in segments(inst[b]):
                    if q[0] != 'L': continue
                    L = math.dist(q[1], q[2])
                    if L < 0.5 * tB: continue
                    qx, qy = (q[2][0] - q[1][0]) / L, (q[2][1] - q[1][1]) / L
                    if qx * ex + qy * ey < 0.98: continue          # same direction: an edge facing the same way
                    dlt = (pa[0] - q[1][0]) * nx + (pa[1] - q[1][1]) * ny
                    if not (0.5 < dlt < 0.1 * min(tA, tB)): continue           # a few units: never shortens a stroke
                    # the edge runs alongside the end
                    u0 = (q[1][0] - pa[0]) * ex + (q[1][1] - pa[1]) * ey
                    u1 = (q[2][0] - pa[0]) * ex + (q[2][1] - pa[1]) * ey
                    ov = min(max(u0, u1), w) - max(min(u0, u1), 0.0)
                    if ov < min(0.15 * w, 10.0): continue
                    if best is None or dlt < best: best = dlt
            if best is None: continue
            qa = (pa[0] - da[0] * best / ca, pa[1] - da[1] * best / ca)
            qb = (pb[0] + db[0] * best / cb, pb[1] + db[1] * best / cb)
            if out is None: out = [list(x) for x in inst]
            cc = out[a]
            ia, ib = on[k], on[(k + 1) % len(on)]
            for idx, (vx, vy), side, j in ((ia, (qa[0] - pa[0], qa[1] - pa[1]), sa, ia - 1), (ib, (qb[0] - pb[0], qb[1] - pb[1]), sb, (ib + 1) % n)):
                cc[idx] = (cc[idx][0] + vx, cc[idx][1] + vy, cc[idx][2])
                if side[0] == 'C' and cc[j][2] == 'o': cc[j] = (cc[j][0] + vx, cc[j][1] + vy, cc[j][2])
            STATS['flushed'] = STATS.get('flushed', 0) + 1
            c = cc; segs = segments(c)
    return out or inst


BURIED = set()          # (stroke, corner) a stroke end was carried onto, filled by _land_ends for the master in hand
LAST_E = {}             # the masters' analyses and corner extents of the last syllable built, for inspection


def _land_ends(inst):
    """a stroke end that lands on another stroke's corner (a stem whose end just reaches the corner of the stroke
    below) is carried on into that stroke until the corner lies deep enough inside it to stay sharp and hidden
    once rounded: the two strokes then meet in clean inner corners instead of a notch between the corner's
    rounding and the end's side. Only where the longer end keeps clear of every other stroke."""
    fl = [flat(c, 12) for c in inst]
    solid = [i for i in range(len(inst)) if area(fl[i]) > 0]
    if len(solid) < 2: return inst
    polys = {i: _poly(fl[i]) for i in solid}
    th = {i: thickness(fl[i]) for i in solid}
    out = None
    for a in solid:
        c = (out or inst)[a]; n = len(c)
        on = [k for k in range(n) if c[k][2] != 'o']
        segs = segments(c); m = len(segs)
        tA = th[a]
        for k in range(m):
            s = segs[k]
            if s[0] != 'L': continue
            pa, pb = s[1], s[2]
            w = math.dist(pa, pb)
            sa, sb = segs[k - 1], segs[(k + 1) % m]
            if not (8.0 <= w <= 1.6 * tA and w <= 1.6 * min(_seg_len(sa), _seg_len(sb))): continue
            if not (_own_convex(segs, (k - 1) % m) and _own_convex(segs, k)): continue
            ex, ey = (pb[0] - pa[0]) / w, (pb[1] - pa[1]) / w
            nx, ny = ey, -ex                                   # outward (ink on the left)
            da = _tan_in(sa); db = _tan_out(sb)                # sides, running into / out of the end
            ca = da[0] * nx + da[1] * ny; cb = -(db[0] * nx + db[1] * ny)
            if ca < 0.5 or cb < 0.5: continue
            endline = LineString([pa, pb])
            need = 0.0; partner = None; landed = []; seat = None
            for b in solid:
                if b == a: continue
                if polys[b].distance(endline) > max(3.0, 0.06 * tA): continue
                tB = th[b]
                sgB = segments(inst[b]); mb = len(sgB)
                for i in range(mb):
                    if not _own_convex(sgB, i): continue
                    V = sgB[i][-1]
                    u = (V[0] - pa[0]) * ex + (V[1] - pa[1]) * ey   # along the end
                    h = (V[0] - pa[0]) * nx + (V[1] - pa[1]) * ny   # beyond the end (+) or inside the stroke (-)
                    if not (2.0 < u < w - 2.0): continue
                    if not (-0.95 * tB < h < max(3.0, 0.06 * tA)): continue
                    # a square corner of a stroke the end lands on: one side along the end, the other running away
                    # from it (not the pointed tip of two legs)
                    d1 = _tan_in(sgB[i]); d2 = _tan_out(sgB[(i + 1) % mb])
                    p1 = abs(d1[0] * ex + d1[1] * ey); p2 = abs(d2[0] * ex + d2[1] * ey)
                    other = d2 if p1 >= p2 else (-d1[0], -d1[1])   # the side leaving the corner across the end
                    away = other[0] * nx + other[1] * ny             # runs on past the end, not back into it
                    if max(p1, p2) < 0.85 or away < 0.7: continue
                    d = h + 0.3 * min(tA, tB)
                    landed.append((b, i, h))
                    if d > need: need = d; partner = b
            if partner is None and not landed:
                # an end that only just reaches the side of a stroke running across it (the leg of ㅋ or ㄱ resting
                # on the bar of ㅜ): carried in until both its corners lie inside, so it merges like the others do
                for b in solid:
                    if b == a: continue
                    tB = th[b]; PB = polys[b]
                    if PB.distance(endline) > max(3.0, 0.06 * tA): continue
                    sg = [(pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f) for f in (0.0, 0.25, 0.5, 0.75, 1.0)]
                    dep = [(PB.boundary.distance(Point(p)) * (1 if PB.contains(Point(p)) else -1)) for p in sg]
                    tol = max(3.0, 0.06 * tA); lim = 0.3 * min(tA, tB)
                    # touching or in along part of it, never more than a sliver off at the other corner
                    if max(dep) < -tol or min(dep) < -0.15 * tA or max(dep) > 0.5 * tB: continue
                    if min(dep[0], dep[-1]) > lim - 1.0: continue
                    # it rests on the stroke from outside: just behind the end the stroke is not there (an end
                    # lying along the stroke's far edge, like the upright of ㄴ in its foot, is a flush corner)
                    mid = sg[2]
                    if PB.contains(Point(mid[0] - nx * lim, mid[1] - ny * lim)): continue
                    # the stroke's edge runs along the whole end
                    q = nearest_points(PB.boundary, Point(sg[2]))[0]
                    bb = PB.boundary
                    s0 = bb.project(q)
                    p1_ = bb.interpolate(max(s0 - 0.4 * w, 0.0)); p2_ = bb.interpolate(min(s0 + 0.4 * w, bb.length))
                    L_ = math.dist((p1_.x, p1_.y), (p2_.x, p2_.y))
                    if L_ < 0.6 * w: continue
                    if abs(((p2_.x - p1_.x) * ex + (p2_.y - p1_.y) * ey) / L_) < 0.95: continue
                    d = lim - min(dep[0], dep[-1])
                    if d > need:
                        need = d; partner = b
                        # each corner just deep enough: the hidden end lies along the stroke it rests on
                        seat = (max(lim - dep[0], 0.0), max(lim - dep[-1], 0.0)); seat_dep = dep
                if partner is not None:
                    landed = [(partner, -1, 0.0)]
            if partner is None or need > 0.8 * tA: continue
            if need < 1.0:
                BURIED.update((b_, i_) for (b_, i_, h_) in landed if i_ >= 0)
                inner = polys[partner].buffer(-1.0)
                for corner, P in (((k - 1) % m, pa), (k, pb)):
                    if inner.contains(Point(P)): BURIED.add((a, corner))
                continue
            # the added piece of stroke must keep clear of the other strokes
            na, nb = seat if seat else (need, need)
            qa = (pa[0] + da[0] * na / ca, pa[1] + da[1] * na / ca)
            qb = (pb[0] - db[0] * nb / cb, pb[1] - db[1] * nb / cb)
            piece = Polygon([pa, qa, qb, pb]).buffer(0)
            ok = True
            # a piece that stays inside the stroke it lands in cannot show
            vis = piece.difference(polys[partner].buffer(-0.5))
            # the longer stroke goes into the other one: what shows is at most the gap it fills, never a wider stroke
            if vis.area > 0.35 * piece.area + 4.0: ok = False
            # and what shows lies along the old end: the gap it closes, not a tab poking past the other stroke
            gap_ = (max(0.0, -min(seat_dep)) if seat else max(3.0, 0.06 * tA)) + 2.0
            if vis.difference(endline.buffer(gap_)).area > 4.0: ok = False
            if seat and not all(polys[partner].buffer(-1.0).contains(Point(q)) for q in (qa, qb)): ok = False
            for b in solid:
                if not ok: break
                if vis.area < 4.0: break
                if b in (a, partner): continue
                dnow = polys[b].distance(polys[a])
                if polys[b].distance(vis) < min(dnow, 0.3 * tA) - 0.5: ok = False; break
            if not ok:
                # no room to carry it on: corners already well inside still merge
                deep = [(b_, i_) for (b_, i_, h_) in landed if h_ < -2.0 and i_ >= 0]
                if deep:
                    BURIED.update(deep)
                    inner = polys[partner].buffer(-1.0)
                    for corner, P in (((k - 1) % m, pa), (k, pb)):
                        if inner.contains(Point(P)): BURIED.add((a, corner))
                continue
            if out is None: out = [list(x) for x in inst]
            cc = out[a]
            ia, ib = on[k], on[(k + 1) % len(on)]
            for idx, (vx, vy) in ((ia, (qa[0] - pa[0], qa[1] - pa[1])), (ib, (qb[0] - pb[0], qb[1] - pb[1]))):
                for j in (idx - 1, idx, (idx + 1) % n):
                    if j == idx or cc[j][2] == 'o':
                        # the node, and the handle of a curved side that ends in it
                        if j != idx and not ((j == idx - 1 and sa[0] == 'C' and idx == ia) or (j == (idx + 1) % n and sb[0] == 'C' and idx == ib)):
                            continue
                        cc[j] = (cc[j][0] + vx, cc[j][1] + vy, cc[j][2])
            STATS['landed'] = STATS.get('landed', 0) + 1
            BURIED.update((b_, i_) for (b_, i_, h_) in landed if i_ >= 0)
            # the end's own corners that now lie inside the stroke it landed on merge into it
            inner = polys[partner].buffer(-1.0)
            for corner, P in (((k - 1) % m, qa), (k, qb)):
                if inner.contains(Point(P)): BURIED.add((a, corner))
            c = cc; segs = segments(c)
    return out or inst


def _analyse_master(cp, u, inst=None):
    BURIED.clear()
    if inst is None: inst = _land_ends(_flush_ends(_close_gaps(instance(cp, u))))
    fl = [flat(c, 12) for c in inst]
    ars = [area(f) for f in fl]
    polys = [_poly(f) for f in fl]
    ink = _ink(polys, ars)
    U = unary_union(list(ink.values()))
    uc = _union_corners(U)
    segsL = [segments(c) for c in inst]
    G = {'inst': inst, 'segs': segsL, 'ink': ink, 'th': {}, 'conv': {}, 'A': {}, 'smooth': {}, 'shared': [],
         'buried': set(BURIED)}
    half = {}
    for ci in ink:
        segs = segsL[ci]; n = len(segs)
        A_ = ink[ci].area; P_ = ink[ci].length
        t = G['th'][ci] = (P_ - math.sqrt(max(P_ * P_ - 16 * A_, 0.0))) / 4
        cs = []; A = []; sm = []
        for i in range(n):
            d1 = _tan_in(segs[i]); d2 = _tan_out(segs[(i + 1) % n])
            cross = d1[0] * d2[1] - d1[1] * d2[0]; dot = d1[0] * d2[0] + d1[1] * d2[1]
            cv = math.degrees(math.atan2(abs(cross), dot)) > 25 and cross > 0
            cs.append(cv); sm.append(math.degrees(math.atan2(abs(cross), dot)) < 12)
            k = None
            if cv:
                V = segs[i][-1]
                for (p, ui, uo, bwd, fwd) in uc:
                    if abs(p[0] - V[0]) < 0.75 and abs(p[1] - V[1]) < 0.75:
                        if ui[0] * d1[0] + ui[1] * d1[1] > 0.985 and uo[0] * d2[0] + uo[1] * d2[1] > 0.985:
                            k = ('join',)
                            if fwd[1] and fwd[2] and fwd[0] <= 1.6 * t and fwd[0] <= 0.9 * bwd[0]:
                                k = ('cap', 'out', fwd[0])
                            if bwd[1] and bwd[2] and bwd[0] <= 1.6 * t and bwd[0] <= 0.9 * fwd[0] and (k[0] == 'join' or bwd[0] < fwd[0]):
                                k = ('cap', 'in', bwd[0])
                            if k[0] == 'join':
                                # a stroke end that runs into another stroke: its far corner is buried, the outline
                                # turns inward before reaching it. Still a terminal, as wide as the stroke end itself.
                                a_ = segs[i]; b_ = segs[(i + 1) % n]
                                la_ = _chord(a_); lb_ = _chord(b_)
                                if (b_[0] == 'L' and not fwd[2] and fwd[1] and fwd[0] < lb_ - 1.0 and lb_ <= 1.6 * t
                                        and lb_ <= 0.9 * _seg_len(a_) and _own_convex(segs, (i + 1) % n)):
                                    k = ('cap', 'out', lb_, 'near')
                                elif (a_[0] == 'L' and not bwd[2] and bwd[1] and bwd[0] < la_ - 1.0 and la_ <= 1.6 * t
                                        and la_ <= 0.9 * _seg_len(b_) and _own_convex(segs, (i - 1) % n)):
                                    k = ('cap', 'in', la_, 'near')
                        else:
                            mi_ = ui[0] * d1[0] + ui[1] * d1[1] > 0.985; mo = uo[0] * d2[0] + uo[1] * d2[1] > 0.985
                            key = (round(p[0], 1), round(p[1], 1))
                            if mi_ or mo:
                                half.setdefault(key, {})['in' if mi_ else 'out'] = (ci, i)
                        break
            A.append(k)
        # the hidden corner of such an end is rounded like the one that shows: the stroke keeps the outline
        # of a whole rounded end where it runs into the other stroke
        Oc = None
        for i in range(n):
            k = A[i]
            if k is None or k[0] != 'cap' or len(k) < 4: continue
            j = (i + 1) % n if k[1] == 'out' else (i - 1) % n
            if A[j] is None and cs[j]:
                # not where the corner sits on another stroke's edge: there it makes an inner corner, kept sharp
                Vj = segs[j][-1]
                if Oc is None: Oc = unary_union([ink[o] for o in ink if o != ci]).boundary
                if Oc.distance(Point(Vj)) < max(3.0, 0.03 * t): continue
                A[j] = ('cap', 'in' if k[1] == 'out' else 'out', k[2], 'far')
        # a corner of this stroke that another stroke's end was drawn back to: rounded as an outer corner
        G['conv'][ci] = cs; G['A'][ci] = A; G['smooth'][ci] = sm
    # corners where a stroke end lands on another stroke stay merged: no terminal rounding on their hidden side
    for (c, k) in G['buried']:
        if c in G['A'] and k < len(G['A'][c]):
            a_ = G['A'][c][k]
            if a_ and a_[0] == 'cap' and len(a_) > 3 and a_[3] == 'far': G['A'][c][k] = None
    # a corner of the union made by two strokes that end in the same point (the shared tip of two legs, the inner
    # legs of ㅆ): one arc from the side the outline arrives along to the side it leaves along. Of the two ways to
    # pair the strokes' sides, the outline is the one that turns least (the outer envelope of the two tips).
    def turn(d1, d2):
        return math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1])
    def tans(c, k):
        sg = G['segs'][c]
        return _tan_in(sg[k]), _tan_out(sg[(k + 1) % len(sg)])
    cand = []
    for key, d in half.items():
        if 'in' in d and 'out' in d and d['in'][0] != d['out'][0]: cand.append((d['in'], d['out']))
        else: STATS['mismatch'] += 1
    ucp = [q[0] for q in uc]
    pts = [(ci, i, G['segs'][ci][i][-1]) for ci in ink for i in range(len(G['segs'][ci])) if G['conv'][ci][i]]
    for a_ in range(len(pts)):
        for b_ in range(a_ + 1, len(pts)):
            (ci, i, P), (cj, j, Q) = pts[a_], pts[b_]
            if ci == cj or math.dist(P, Q) > max(2.5, min(0.15 * min(G["th"][ci], G["th"][cj]), 8.0)): continue
            if not any(math.dist(P, q) < 1.5 or math.dist(Q, q) < 1.5 for q in ucp): continue
            cand.append(((ci, i), (cj, j)))
    seen = set()
    for (ci, i), (cj, j) in cand:
        if (ci, i) in seen or (cj, j) in seen: continue
        seen.update(((ci, i), (cj, j)))
        for c, k in ((ci, i), (cj, j)):
            old = G['A'][c][k]; n = len(G['segs'][c])
            if old and old[0] == 'cap' and len(old) > 3 and old[3] == 'near':
                f = (k + 1) % n if old[1] == 'out' else (k - 1) % n
                if G['A'][c][f] and len(G['A'][c][f]) > 3 and G['A'][c][f][3] == 'far': G['A'][c][f] = None
        (a1, a2), (b1, b2) = tans(ci, i), tans(cj, j)
        t1 = turn(a1, b2); t2 = turn(b1, a2)
        ok1 = t1 > 0; ok2 = t2 > 0
        if ok1 and (not ok2 or t1 <= t2): pin, pout = (ci, i), (cj, j)
        elif ok2: pin, pout = (cj, j), (ci, i)
        else: continue
        G['A'][pin[0]][pin[1]] = ('shared', 'in', len(G['shared']))
        G['A'][pout[0]][pout[1]] = ('shared', 'out', len(G['shared']))
        G['shared'].append((pin, pout))
    return G


def _clamp(G, ci, E):
    """two rounded corners sharing an edge may not use more than its length. A single one may use it all if the
    far end is hidden in another stroke, and may run on into the next segment through a smooth node"""
    segs = G['segs'][ci]; n = len(segs)
    sm = G['smooth'][ci]; cv = G['conv'][ci]
    for i in range(n):
        j = (i + 1) % n
        l = _seg_len(segs[j])
        eo = E[i][1] if E[i] else 0.0; ei = E[j][0] if E[j] else 0.0
        if E[i] and E[j]: lim = l
        else:
            far = j if E[i] else i                       # the node at the other end of this edge
            beyond = segs[(j + 1) % n] if E[i] else segs[i]
            if sm[far] and n > 3: lim = l + 0.5 * _seg_len(beyond)
            elif cv[far]: lim = l
            else: lim = 0.92 * l
        # two roundings that leave a sliver of straight edge between them meet in one point instead: a piece of a
        # few units comes out of the integer grid with a facet at each end
        snug = E[i] and E[j] and segs[j][0] == 'L' and 0.0 < lim - (eo + ei) < 4.0
        if (eo + ei > lim or snug) and eo + ei > 0:
            f = lim / (eo + ei)
            # the whole corner shrinks, not just its side on this edge, so it keeps its shape
            if E[i]:
                E[i][1] *= f
                if E[i][2] is not None: E[i][0] *= f
            if E[j]:
                E[j][0] *= f
                if E[j][2] is not None: E[j][1] *= f


def _extents(G, rond, given=None):
    """-> per solid contour: per corner None or [ein, eout, hin, hout]"""
    ext = {}
    for ci in G['ink']:
        segs = G['segs'][ci]; n = len(segs); t = G['th'][ci]; A = G['A'][ci]
        E = [None] * n
        if rond > 0:
            for i in range(n):
                k = A[i]
                if k is None: continue
                if given is not None and given[ci][i] is not None and k[0] != 'shared':
                    E[i] = list(given[ci][i]); continue
                la = _chord(segs[i]); lb = _chord(segs[(i + 1) % n])
                if k[0] == 'cap':
                    E[i] = _cap_at(segs, i, k[1], k[2], rond)
                else:
                    e = 0.345 * min(t, max(la, lb)) * rond / 50.0
                    E[i] = [e, e, KJ, KJ]
            _clamp(G, ci, E)
        ext[ci] = E
    # shared tips: one arc across both strokes, each stroke carries the part of it up to the other stroke
    for (ci, i), (cj, j) in (G['shared'] if rond > 0 else ()):
        sPi = G['segs'][ci][i]; sPo = G['segs'][ci][(i + 1) % len(G['segs'][ci])]
        sQi = G['segs'][cj][j]; sQo = G['segs'][cj][(j + 1) % len(G['segs'][cj])]
        e = min(ext[ci][i][0], ext[cj][j][1], 0.9 * _seg_len(sPi), 0.9 * _seg_len(sQo))
        ok = False
        if e > 0.5:
            a_, Ap = _trim_end(sPi, e); b_, Bp = _trim_start(sQo, e)
            dA = _tan_in(a_); dB = _tan_out(b_)
            arc = (Ap, (Ap[0] + dA[0] * e * KJ, Ap[1] + dA[1] * e * KJ), (Bp[0] - dB[0] * e * KJ, Bp[1] - dB[1] * e * KJ), Bp)
            x1 = _cross_params(arc, sPo); x2 = _cross_params(arc, sQi)
            if x1 and x2 and 0.02 < x1[0] < 0.98 and 0.02 < x2[0] < 0.98:
                first, _ = _split(('C',) + arc, x1[0]); _, last = _split(('C',) + arc, x2[0])
                ext[ci][i] = [e, x1[1] * _seg_len(sPo), None, (first[2], first[3])]
                ext[cj][j] = [(1 - x2[1]) * _seg_len(sQi), e, None, (last[2], last[3])]
                ok = True
        if not ok:
            # no single arc fits: both strokes get the same outer-corner rounding at the tip
            for c, k in ((ci, i), (cj, j)):
                e = 0.345 * G['th'][c] * rond / 50.0
                ext[c][k] = [e, e, KJ, KJ]
            _clamp(G, ci, ext[ci]); _clamp(G, cj, ext[cj])
    return ext


def _own_rounding(G, ci, i, rond):
    """the rounding this corner has when the stroke stands on its own: a terminal corner if one of its sides is a
    short straight end between two corners of the stroke, else an outer join. -> (extents, the end's other corner)"""
    segs = G['segs'][ci]; n = len(segs); t = G['th'][ci]; cv = G['conv'][ci]
    j = (i + 1) % n
    for s, side, other_corner, far_side in ((segs[j], 'out', j, segs[(j + 1) % n]), (segs[i], 'in', (i - 1) % n, segs[(i - 1) % n])):
        if s[0] != 'L' or not cv[other_corner]: continue
        w = _chord(s)
        near_side = segs[i] if side == 'out' else segs[j]
        if 8.0 <= w <= 1.6 * t and w <= 0.9 * min(_seg_len(near_side), _seg_len(far_side)):
            return _cap_at(segs, i, side, w, rond), (other_corner, side, w)
    la = _chord(segs[i]); lb = _chord(segs[j])
    e = 0.345 * min(t, max(la, lb)) * rond / 50.0
    return [e, e, KJ, KJ], None


def _end_points(segs, i, partner):
    """points along the end segment between corner i and its partner corner"""
    n = len(segs)
    m = (i + 1) % n if partner[1] == 'out' else i
    P0, P1 = segs[m][1], segs[m][-1]
    return [(P0[0] + (P1[0] - P0[0]) * k / 8.0, P0[1] + (P1[1] - P0[1]) * k / 8.0) for k in range(9)]


def _flush(O, V, d, inward, L):
    """does the edge leaving V in direction d run along the boundary of O with O on the same side as the ink?"""
    B = O.boundary
    for s in (3.0, 8.0, 15.0):
        if s > L - 1.0: break
        p = (V[0] + d[0] * s, V[1] + d[1] * s)
        if B.distance(Point(p)) > 1.5: return False
        if not O.contains(Point(p[0] + inward[0] * 2.0, p[1] + inward[1] * 2.0)): return False
    return True


def _chamfers(G, ext, rond):
    """corners of a stroke that lie in or against another stroke.
    Where the two strokes continue one shape (drawn flush, ink on the same side, like the bend of ㄴ), the hidden
    corner is trimmed just enough to stay under the other's rounding. Anywhere else a stroke keeps its own
    rounding wherever it would show, and an end that gets it at one corner gets it at both, so a stroke that
    runs into another keeps its whole outline."""
    ink = G['ink']
    if len(ink) < 2 or rond <= 0: return
    rp = {}
    for ci in ink:
        st = tuple('C' if e else 0 for e in ext[ci])
        rp[ci] = _poly(flat_ops(round_contour(G['inst'][ci], st, ext[ci]), 16))
    add = {}; pair = {}
    for ci in ink:
        segs = G['segs'][ci]; n = len(segs); t = G['th'][ci]
        cand = [i for i in range(n) if G['conv'][ci][i] and ext[ci][i] is None]
        if not cand: continue
        O = unary_union([ink[j] for j in ink if j != ci])
        osharp = prep(O.buffer(0.6)); onear = prep(O.buffer(3.0))
        oround_g = unary_union([rp[j] for j in ink if j != ci])
        oround = prep(oround_g.buffer(0.05))
        def _cover(i):
            """a straight cut of corner i from where each of its edges first runs under the others' rounded ink"""
            j = (i + 1) % n
            es = []
            for s_, from_end, other in ((segs[i], True, ext[ci][i - 1]), (segs[j], False, ext[ci][j])):
                l = _seg_len(s_)
                used = (other[1] if from_end else other[0]) if other else 0.0
                lim = min(l - used, 1.5 * t)
                d = 0.5; hit = False
                while d < lim:
                    if oround.contains(Point(_seg_at(s_, d, from_end))): hit = True; break
                    d += 1.0
                if not hit: return None
                es.append(max(min(d + 0.5, lim), 1.0))
            return es + [0.0, 0.0]
        for i in cand:
            V = segs[i][-1]
            if not osharp.contains(Point(V)): continue
            j = (i + 1) % n
            d1 = _tan_in(segs[i]); d2 = _tan_out(segs[j])
            back = (-d1[0], -d1[1])
            # flush: an edge of this corner runs along the other stroke's outline, or carries straight on from it
            flush = (_flush(O, V, back, (-d1[1], d1[0]), _seg_len(segs[i])) or
                     _flush(O, V, d2, (-d2[1], d2[0]), _seg_len(segs[j])) or
                     _flush(O, V, d1, (-d1[1], d1[0]), 20.0) or
                     _flush(O, V, (-d2[0], -d2[1]), (-d2[1], d2[0]), 20.0))
            exposed = oround_g.distance(Point(V)) > 1.0
            if flush:
                # flush with the other's outline: even a sliver of the corner past its rounding shows as a step
                if oround_g.distance(Point(V)) <= 0.05: continue
                es = _cover(i)
                if es:
                    add[(ci, i)] = es; STATS['chamfer'] += 1
                    continue
            if (ci, i) in G['buried'] and not exposed:
                continue                       # a corner another stroke's end was carried onto: stays hidden
            own, partner = _own_rounding(G, ci, i, rond)
            # an edge from this corner to another corner of the stroke that also rests on a stroke, running
            # through ink: the end is merged into that stroke, whatever its proportions
            merged = False
            for k_, s_ in (((i + 1) % n, segs[(i + 1) % n]), ((i - 1) % n, segs[i])):
                if not G['conv'][ci][k_]: continue
                W = segs[k_][-1]
                mid = _seg_at(s_, 0.5 * _seg_len(s_), False)
                if onear.contains(Point(W)) and osharp.contains(Point(mid)): merged = True
            if merged or (partner is not None and onear.contains(Point(segs[partner[0]][-1]))):
                # both corners of the end rest on strokes (a tick or a leg joining a stroke, a stem landing across
                # two): a merge, not an end that hangs off; keep it hidden, trimmed if the other's rounding lays it bare
                if exposed:
                    add[(ci, i)] = _cover(i) or [1.0, 1.0, 0.0, 0.0]; STATS['chamfer'] += 1
                continue
            if not exposed:
                # would the rounding show? the cut-off corner reaches out of the other strokes
                tri = Polygon([V, (V[0] - d1[0] * own[0], V[1] - d1[1] * own[0]), (V[0] + d2[0] * own[1], V[1] + d2[1] * own[1])])
                if not tri.is_valid or tri.difference(O).area < 2.0: continue
            add[(ci, i)] = own; STATS['own'] = STATS.get('own', 0) + 1
            if partner is not None: pair[(ci, partner[0])] = (partner[1], partner[2])
    # the other corner of an end that keeps its own rounding gets the same terminal rounding
    for (ci, k), (side, w) in pair.items():
        if (ci, k) in add: continue
        if ext[ci][k] is not None and ext[ci][k][2] is None: continue      # a shared tip keeps its one arc
        e = _cap_at(G['segs'][ci], k, 'in' if side == 'out' else 'out', w, rond)
        if ext[ci][k] is not None or G['conv'][ci][k]:
            add[(ci, k)] = e
    touched = set()
    for (ci, i), e in add.items():
        ext[ci][i] = e; touched.add(ci)
    for ci in touched: _clamp(G, ci, ext[ci])


def _clamp_visible(G, ext):
    """a rounded corner may not reach past the point where its edge runs into another stroke: beyond it the edge
    is hidden, and an arc reaching there lays bare the other strokes' corners. The corner shrinks as a whole."""
    ink = G['ink']
    if len(ink) < 2: return
    for ci in ink:
        E = ext[ci]
        if not any(e and e[2] is not None and e[2] > 0 for e in E): continue
        O = prep(unary_union([ink[j] for j in ink if j != ci]).buffer(-0.5))
        segs = G['segs'][ci]; n = len(segs)
        A = G['A'][ci]
        for i, e in enumerate(E):
            if not e or e[2] is None or e[2] <= 0: continue
            if A[i] and A[i][0] == 'shared': continue          # a tip shared with another stroke runs along it
            V = segs[i][-1]
            if O.contains(Point(V)): continue
            f = 1.0
            for s_, from_end, ee in ((segs[i], True, e[0]), (segs[(i + 1) % n], False, e[1])):
                L = min(ee, _seg_len(s_))
                d = 2.0
                while d < L:
                    if O.contains(Point(_seg_at(s_, d, from_end))):
                        f = min(f, max(d - 1.0, 0.0) / ee); break
                    d += 2.0
            if f < 0.999:
                e[0] *= f; e[1] *= f
                if f < 0.05: E[i] = None


KISS = []
LAST_SINKS = {}
KISS_F = 0.06
KISS_MIN = 10.0
SINK = True
KISS_MODE = 'nudge'  # where rounding leaves a pinch: nudge (auto, then the least shortening) / auto (join only what the source joins) / sink / keep / pinch
NUDGE_MAX = 0.08   # the most a grazing stem is drawn back, as a share of its width: below notice
NUDGES = []
STEPS = []
KISS_GRAZE = 0.16   # source overlap, as a share of the stroke it rests in, below which the contact reads as a graze
KISS_BOX = 1.6
KISS_ON = True     # off: no kiss pass at all, every corner-to-corner pair joined with square corners (the .join glyphs)
PARTS = []         # pairs the kiss pass parted, in this build: (c1, c2)
PARTS_OF = {}      # the same per code point, kept beside build's memo
END_SHORT = False


def _end_edges(sg, k):
    """the edge at corner k that is the stroke's end: the shorter of the two, so a squat stroke's long side
    (the short upright of ㄴ in 권) is not taken for an end"""
    n = len(sg)
    es = [((k + 1) % n, sg[(k + 1) % n]), ((k - 1) % n, sg[k])]
    la, lb = _chord(es[0][1]), _chord(es[1][1])
    if not END_SHORT or abs(la - lb) < 1.0: return es
    return [es[0]] if la < lb else [es[1]]


def _square(sg, k):
    """corner k is square and its sides upright and level: rounding a slanted kiss (the legs of ㅈ in 앉)
    in place leaves an S-shaped lobe, not a rounded step"""
    n = len(sg)
    if sg[k][0] != 'L' or sg[(k + 1) % n][0] != 'L': return False
    d1 = _tan_in(sg[k]); d2 = _tan_out(sg[(k + 1) % n])
    if abs(d1[0] * d2[0] + d1[1] * d2[1]) > 0.17: return False
    return all(min(abs(d[0]), abs(d[1])) < 0.17 * math.hypot(*d) for d in (d1, d2))


def _grazes(P, O, A, B):
    """O reaches into P across the edge A-B without coming out the far side: P rests on it. A stroke that runs
    right through P across that edge (the foot of ㄴ under its upright) is one P grows out of."""
    nx, ny = -(B[1] - A[1]), B[0] - A[0]
    L = math.hypot(nx, ny)
    if L < 1e-6: return True
    nx /= L; ny /= L
    d0 = A[0] * nx + A[1] * ny
    pr = lambda g: [(x * nx + y * ny) - d0 for x, y in g.exterior.coords]
    pc = pr(P)
    if max(pc) < -min(pc): pc = [-v for v in pc]; sgn = -1
    else: sgn = 1
    X = P.intersection(O)
    if X.is_empty: return True
    gs = getattr(X, 'geoms', [X])
    px = [sgn * v for g in gs if hasattr(g, 'exterior') for v in pr(g)]
    return bool(px) and max(px) < 0.95 * max(pc)


def _sink(G, c, k, o, dd=None):
    """stroke c, whose corner k rests in stroke o, carried on along its own length until its end sits halfway
    into o. Only a straight end (corner k and its end partner, both on straight sides) moves, and only if the
    longer stroke touches nothing new and its end stays inside o. -> (c, {point index: (x, y)}) or None"""
    sg = G['segs'][c]; n = len(sg); t = G['th'][c]
    ends = [(q, e) for q, e in _end_edges(sg, k) if e[0] == 'L' and _chord(e) <= 1.6 * t and G['conv'][c][q]]
    if not ends: return None
    # only a stroke coming down onto the one below it (a vowel's stem onto the final): carried sideways, a
    # bar would fuse a vowel into the consonant beside it. So the end is the edge whose side runs downward,
    # even where a squat stem is wider than it is tall
    pick = None
    for q, _ in sorted(ends, key=lambda qe: _chord(qe[1])):
        side = sg[k] if q == (k + 1) % n else sg[(k + 1) % n]
        if side[0] != 'L': continue
        K = sg[k][-1]
        far = side[1] if side[2] == K else side[2]
        ux, uy = K[0] - far[0], K[1] - far[1]; L = math.hypot(ux, uy)
        if L < 1e-6 or uy / L > -0.95: continue
        pick = (q, ux / L, uy / L); break
    if pick is None: return None
    q, ux, uy = pick
    Q = sg[q][-1]
    O = G['ink'][o]
    big = 4000.0
    ray = LineString([(K[0] - ux * big, K[1] - uy * big), (K[0] + ux * big, K[1] + uy * big)])
    X = ray.intersection(O)
    if X.is_empty: return None
    proj = lambda p: (p[0] - K[0]) * ux + (p[1] - K[1]) * uy
    pieces = [g for g in getattr(X, 'geoms', [X]) if g.length > 0]
    span = None
    for g in pieces:
        a, b = sorted(proj(p) for p in g.coords)
        if a - 1.0 <= 0.0 <= b + 1.0: span = (a, b)
    if span is None: return None
    # K halfway through o: through its thickness, not down its length when o is an upright
    d = span[0] + 0.5 * min(span[1] - span[0], G['th'][o])
    if dd is None and d < 1.0: return None
    side_q = sg[(q + 1) % n] if q == (k + 1) % n else sg[q]
    if side_q[0] != 'L': return None
    inst = G['inst'][c]
    on = [i for i in range(len(inst)) if inst[i][2] != 'o']
    def idx(P):
        for i in on:
            if abs(inst[i][0] - P[0]) < 1e-6 and abs(inst[i][1] - P[1]) < 1e-6: return i
        return None
    ik, iq = idx(K), idx(Q)
    if ik is None or iq is None: return None
    P0 = G['ink'][c]
    room = max(12.0, 0.12 * t)
    near = {oo: P0.distance(Po) for oo, Po in G['ink'].items() if oo not in (c, o)}

    def moved(dd):
        nw = {ik: (K[0] + ux * dd, K[1] + uy * dd), iq: (Q[0] + ux * dd, Q[1] + uy * dd)}
        pts = [nw.get(i, inst[i][:2]) for i in range(len(inst))]
        return nw, _poly(flat([(x, y, inst[i][2]) for i, (x, y) in enumerate(pts)], 12))

    def clear(P2):
        # touches nothing new, and comes no nearer to any other stroke than it was or than a clear gap
        for oo, Po in G['ink'].items():
            if oo in (c, o): continue
            if near[oo] < 0.5:
                if P2.intersection(Po).area > P0.intersection(Po).area + 1.0: return False
            elif P2.distance(Po) < min(near[oo], room): return False
        return True
    if dd is not None: return (c, moved(dd)[0], dd, -span[0] / max(1.0, min(span[1] - span[0], G['th'][o])))
    new, P2 = moved(d)
    if not clear(P2):
        # as deep as the strokes around allow; a join that is not decisive is no better than the graze
        lo, hi = 0.0, d
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            if clear(moved(mid)[1]): lo = mid
            else: hi = mid
        if lo - span[0] < 0.3 * min(span[1] - span[0], G['th'][o]): return None
        d = lo; new, P2 = moved(d)
    return (c, new, d, -span[0] / max(1.0, min(span[1] - span[0], G['th'][o])))


def _kiss(G, ext, rond):
    """two strokes that only overlap corner to corner (the stem of ㅜ resting on the corner of ㄹ): both corners
    are rounded like any free corner, in place. Where that leaves the strokes apart they part; where they still
    touch at a pinch, they join for good: one stroke is sunk into the other (_sink). -> the sinks, for build"""
    gap_f = KISS_F
    sinks = []
    ink = G['ink']
    if len(ink) < 2 or rond <= 0 or not KISS_ON: return sinks
    ids = sorted(ink)
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            ci, cj = ids[a], ids[b]
            P, Q = ink[ci], ink[cj]
            if not P.intersects(Q): continue
            X = P.intersection(Q)
            t = min(G['th'][ci], G['th'][cj])
            if X.area <= 0 or X.area > 0.35 * t * t: continue
            # a corner of each stroke inside the other, at opposite corners of the overlap
            Vs = []
            for c, o in ((ci, Q), (cj, P)):
                sg = G['segs'][c]
                hit = [k for k in range(len(sg)) if G['conv'][c][k] and o.contains(Point(sg[k][-1]))
                       and o.exterior.distance(Point(sg[k][-1])) > 1.0 and _square(sg, k)]
                if len(hit) != 1: break
                Vs.append((c, hit[0]))
            if len(Vs) != 2: continue
            # an end that rests on strokes at both corners (a stem landing across two) is a landing, not a kiss
            landed = False
            for c, k in Vs:
                sg = G['segs'][c]; n = len(sg)
                for q, edge in _end_edges(sg, k):
                    # 1.6t, as for a cap: a squat stem (ㅜ under the bar in 묽 at Black) is wider than it is tall
                    if not (edge[0] == 'L' and _chord(edge) <= 1.6 * G['th'][c] and G['conv'][c][q]): continue
                    Wq = Point(sg[q][-1])
                    for o in ink:
                        # resting on a stroke it only grazes; not the stroke it grows out of
                        if (o != c and ink[o].distance(Wq) < 1.0 and ink[c].intersection(ink[o]).area < 0.35 * t * t
                                and _grazes(ink[c], ink[o], sg[k][-1], sg[q][-1])):
                            landed = True
            if landed: continue
            (c1, k1), (c2, k2) = Vs
            # nothing else of either stroke inside the other: the whole overlap is the corner box
            V1 = G['segs'][c1][k1][-1]; V2 = G['segs'][c2][k2][-1]
            if X.area > KISS_BOX * abs((V1[0] - V2[0]) * (V1[1] - V2[1])) + 10.0: continue
            trial = {c: [list(e) if e else None for e in ext[c]] for c in (c1, c2)}
            pairs = []
            for c, k in Vs:
                trial[c][k] = _match_rounding(G, ext, c, k, rond)
                _clamp(G, c, trial[c])
            rp = {}
            for c in (c1, c2):
                st = tuple('C' if e else 0 for e in trial[c])
                rp[c] = _poly(flat_ops(round_contour(G['inst'][c], st, trial[c]), 16))
            gap = rp[c1].distance(rp[c2])
            KISS.append((round(gap, 1), round(t), rond, id(G)))
            if gap >= max(KISS_MIN, gap_f * t):
                for c in (c1, c2): ext[c] = trial[c]
                PARTS.append((c1, c2))
                continue
            # rounded, they would still touch at a pinch: join them for good instead, one stroke sunk into
            # the other. Neither corner of the join is rounded; if no stroke can sink safely, it stays as drawn.
            mode = KISS_MODE
            if mode == 'pinch':
                for c in (c1, c2): ext[c] = trial[c]
                continue
            if mode == 'keep' or not SINK: continue
            # how deep the source already sets one stroke into the other says how the pair reads: an overlap
            # that reads as a join stays as drawn; a corner graze reads as two strokes, and may be parted by
            # drawing the stem back below notice (nudge)
            sks = [sk for sk in (_sink(G, c, k, c2 if c == c1 else c1) for c, k in Vs) if sk]
            if sks:
                sk = min(sks, key=lambda sk: sk[2])
                if mode == 'sink':
                    sinks.append(sk)
                    for cc, kk in Vs: ext[cc][kk] = None
                    continue
                # already a join in the source: left exactly as drawn, its buried corners square. Carrying the
                # stroke further in would lengthen what shows of it beside the other stroke
                if sk[3] > KISS_GRAZE: continue
            if mode != 'nudge': continue
            # a graze: the stem drawn back by the least that lets its rounded end clear the other stroke
            need = max(KISS_MIN, gap_f * t)
            best = None
            for c, k in Vs:
                o = c2 if c == c1 else c1
                if not _sink(G, c, k, o, dd=0.0): continue
                st = tuple('C' if e else 0 for e in trial[c])

                def gap_at(x):
                    sk = _sink(G, c, k, o, dd=-x)
                    inst = [(sk[1][i] + tuple(pp[2:])) if i in sk[1] else pp for i, pp in enumerate(G['inst'][c])]
                    return _poly(flat_ops(round_contour(inst, st, trial[c]), 16)).distance(rp[o])
                hi = NUDGE_MAX * G['th'][c]
                if gap_at(hi) < need: continue
                lo = 0.0
                for _ in range(12):
                    mid = 0.5 * (lo + hi)
                    if gap_at(mid) >= need: hi = mid
                    else: lo = mid
                if best is None or hi < best[0]: best = (hi, c, k, o)
            if best:
                x, c, k, o = best
                sinks.append(_sink(G, c, k, o, dd=-x))
                NUDGES.append((round(x, 1), round(G['th'][c]), rond, id(G)))
                for cc in (c1, c2): ext[cc] = trial[cc]
                PARTS.append((c1, c2))
            else:
                STEPS.append((rond, id(G), V1, V2))
    return sinks


GRAZE_ON = True
GRAZE_PASS = True
GRAZE_LEFT = []    # pinches the graze pass could not part: (rond, id(G), c1, c2, gap, overlap)
GRAZES = []        # ends drawn back: (draw-back, width, rond, id(G))


def _corner_idx(inst):
    """corner m (the node between segments m and m+1) -> its index in inst"""
    on = [i for i in range(len(inst)) if inst[i][2] != 'o']
    N = len(on)
    return [on[(m + 1) % N] for m in range(N)]


def _ends(G, c):
    """the ends of stroke c: (k, q, end segment index), k and q its two corners, the end a short straight edge"""
    sg = G['segs'][c]; n = len(sg); t = G['th'][c]; out = []
    for e in range(n):
        s = sg[e]
        if s[0] != 'L' or _chord(s) > 1.6 * t or _chord(s) < 0.3 * t: continue
        k, q = (e - 1) % n, e
        if G['conv'][c][k] and G['conv'][c][q]: out.append((k, q, e))
    return out


def _draw_back(G, inst, c, k, q, e, x):
    """stroke c's end (corners k, q, end segment e) drawn back along its sides by x: the two corners and the handles
    beside them move together, so the sides keep their tangents. -> {inst index: (x, y)}"""
    sg = segments(inst); n = len(sg); ci = _corner_idx(inst)
    us = []
    moves = {}
    for m in (k, q):
        if m == k:          # the side runs into k: segment k, its last handle beside the corner
            s = sg[k]; d = _tan_in(s); u = (-d[0], -d[1]); h = ci[m] - 1 if s[0] == 'C' else None
        else:               # the side runs out of q: segment q + 1, its first handle beside the corner
            s = sg[(q + 1) % n]; u = _tan_out(s); h = (ci[m] + 1) % len(inst) if s[0] == 'C' else None
        us.append((u, h, m))
    ux = us[0][0][0] + us[1][0][0]; uy = us[0][0][1] + us[1][0][1]
    ux, uy = _unit(ux, uy)
    for u, h, m in us:
        for i in ([ci[m]] + ([h % len(inst)] if h is not None else [])):
            moves[i] = (inst[i][0] + ux * x, inst[i][1] + uy * x)
    return moves


def _graze(G, ext, rond, sinks):
    """strokes the rounding leaves touching at a point or by a sliver, or closer than a clear gap: a stroke end
    resting on the side of another (the leg of ㅅ against the stem of ㅏ in 쌓), a stem top under the point of ㅆ.
    The end is drawn back by the least that clears it, at most NUDGE_MAX of its width, as for a kiss. Where the
    source sets the end solidly into the other stroke, the pair is parted for rvrn, whose .join form (GRAZE_ON
    off) keeps the end's buried corners square instead. -> sinks, for build"""
    ink = G['ink']
    if len(ink) < 2 or rond <= 0 or not GRAZE_PASS: return sinks
    inst = dict((c, list(G['inst'][c])) for c in ink)
    for c, new, *_ in sinks:
        inst[c] = [(new[i] + tuple(p[2:])) if i in new else p for i, p in enumerate(inst[c])]

    def rpoly(c, pts=None):
        st = tuple('C' if e else 0 for e in ext[c])
        return _poly(flat_ops(round_contour(pts or inst[c], st, ext[c]), 16))
    rp = {c: rpoly(c) for c in ink}
    done = set(PARTS)
    ids = sorted(ink)
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)):
            ci, cj = ids[a], ids[b]
            if (ci, cj) in done: continue
            t = min(G['th'][ci], G['th'][cj])
            need = max(KISS_MIN, KISS_F * t)
            P, Q = rp[ci], rp[cj]
            d = P.distance(Q)
            if d >= need: continue
            ov = P.intersection(Q).area if d == 0 else 0.0
            if ov > 0.02 * t * t: continue
            pa, pb = nearest_points(P, Q) if d > 0 else (P.intersection(Q).centroid,) * 2
            if d > 0:
                rest = [rp[o] for o in ink if o not in (ci, cj)]
                gapz = LineString([pa, pb]).buffer(0.6).difference(P).difference(Q)
                if rest: gapz = gapz.difference(unary_union(rest))
                if gapz.area < 0.3: continue
            X = Point((pa.x + pb.x) / 2, (pa.y + pb.y) / 2)
            ov0 = ink[ci].intersection(ink[cj]).area
            solid = ov0 > 0.02 * t * t
            if not (GRAZE_ON and KISS_ON):
                # the .join form: an end set solidly into the other stroke keeps its buried corners square
                if solid:
                    for c, o in ((ci, cj), (cj, ci)):
                        for k in range(len(G['segs'][c])):
                            if ext[c][k] and ink[o].contains(Point(G['segs'][c][k][-1])) and G['conv'][c][k]:
                                ext[c][k] = None
                    for c in (ci, cj): rp[c] = rpoly(c)
                continue
            best = None
            for c, o in ((ci, cj), (cj, ci)):
                tc = G['th'][c]
                for k, q, e in _ends(G, c):
                    seg = LineString([G['segs'][c][k][-1], G['segs'][c][q][-1]])
                    if seg.distance(X) > 0.6 * tc: continue

                    def gap_at(x):
                        mv = _draw_back(G, inst[c], c, k, q, e, x)
                        pts = [(mv[i] + tuple(p[2:])) if i in mv else p for i, p in enumerate(inst[c])]
                        return rpoly(c, pts).distance(rp[o]), mv
                    hi = NUDGE_MAX * tc
                    g, _ = gap_at(hi)
                    if g < need: continue
                    lo = 0.0
                    for _ in range(12):
                        mid = 0.5 * (lo + hi)
                        if gap_at(mid)[0] >= need: hi = mid
                        else: lo = mid
                    if best is None or hi / tc < best[0] / G['th'][best[1]]: best = (hi, c, gap_at(hi)[1])
            if best is None:
                GRAZE_LEFT.append((rond, id(G), ci, cj, round(d, 1), round(ov)))
                continue
            x, c, mv = best
            # the end's own corners keep their places relative to each other: this master's sink for c, merged
            prev = [s for s in sinks if s[0] == c]
            if prev:
                merged = dict(prev[0][1]); merged.update(mv)
                sinks[sinks.index(prev[0])] = (c, merged, min(prev[0][2], -x), 0.0)
            else:
                sinks.append((c, mv, -x, 0.0))
            inst[c] = [(mv[i] + tuple(p[2:])) if i in mv else p for i, p in enumerate(inst[c])]
            rp[c] = rpoly(c)
            GRAZES.append((round(x, 1), round(G['th'][c]), rond, id(G)))
            if solid: PARTS.append((ci, cj))
    return sinks


def _match_rounding(G, ext, c, k, rond):
    """rounding for a corner that comes out of hiding, matched to what this master already rounds: the other
    corner of the same end, mirrored; else the stroke's own outer corners; else the plain formula"""
    segs = G['segs'][c]; n = len(segs); t = G['th'][c]
    ok = lambda e: e is not None and e[2] is not None and e[2] > 0
    for q, edge in _end_edges(segs, k):
        e = ext[c][q]
        if ok(e) and G['conv'][c][q] and edge[0] == 'L' and _chord(edge) <= 1.3 * t:
            return [e[1], e[0], e[3], e[2]]
    js = [e for q, e in enumerate(ext[c]) if ok(e) and G['A'][c][q] and G['A'][c][q][0] == 'join']
    if js:
        e = max(js, key=lambda e: e[0] + e[1]); m = 0.5 * (e[0] + e[1])
        return [m, m, 0.5 * (e[2] + e[3]), 0.5 * (e[2] + e[3])]
    return _own_rounding(G, c, k, rond)[0]


EVEN = 'A'


def _even_ends(G, ext):
    """the two corners of a stroke end that both show are rounded alike: where one of them is held back by a
    stroke joining just below it, its twin follows"""
    if EVEN == 'N': return
    ink = G['ink']
    ok = lambda e: e is not None and e[2] is not None and e[2] > 0
    for ci in ink:
        segs = G['segs'][ci]; n = len(segs); t = G['th'][ci]; E = ext[ci]
        O = unary_union([ink[o] for o in ink if o != ci]) if len(ink) > 1 else None
        def ang(k):
            d1 = _tan_in(segs[k]); d2 = _tan_out(segs[(k + 1) % n])
            return math.degrees(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1]))
        for i in range(n):
            j = (i + 1) % n; s_ = segs[j]
            if s_[0] != 'L' or not (0.5 * t <= _chord(s_) <= 1.3 * t): continue
            if not (G['conv'][ci][i] and G['conv'][ci][j] and ok(E[i]) and ok(E[j])): continue
            if abs(ang(i) - ang(j)) > 8: continue
            if O is not None and min(O.distance(Point(segs[i][-1])), O.distance(Point(segs[j][-1]))) <= 2: continue
            a, b = E[i], E[j]               # a: [side, end, ..]; b: [end, side, ..]
            Ai, Aj = G['A'][ci][i], G['A'][ci][j]
            ki = Ai[0] if Ai else None; kj = Aj[0] if Aj else None
            # an end whose one corner is a terminal and the other an outer corner: both are the terminal
            if ki == 'cap' and kj == 'join':
                E[j] = b = [a[1], a[0], a[3], a[2]]
            elif kj == 'cap' and ki == 'join':
                E[i] = a = [b[1], b[0], b[3], b[2]]
            if ki != kj and 'cap' in (ki, kj):
                _clamp(G, ci, E); a, b = E[i], E[j]
                if not (ok(a) and ok(b)): continue
            if (max(a[1], b[0]) <= 1.05 * min(a[1], b[0]) + 1 and max(a[0], b[1]) <= 1.05 * min(a[0], b[1]) + 1):
                continue
            # the corner cut less in both directions is the one held back; its twin takes the twin's own shape,
            # scaled down until it fits inside it, and the held-back corner takes the same, mirrored
            sm, bg = (a, b) if a[0] + a[1] < b[0] + b[1] else (b, a)
            if EVEN == 'A':
                ss, se = (sm[0], sm[1]) if sm is a else (sm[1], sm[0])      # side, end
                bs, be = (bg[1], bg[0]) if bg is b else (bg[0], bg[1])
                f = min(1.0, ss / max(bs, 1e-6), se / max(be, 1e-6))
                bs *= f; be *= f
                hs, he = (bg[3], bg[2]) if bg is b else (bg[2], bg[3])
                if bg is b: b[0], b[1] = be, bs; a[0], a[1], a[2], a[3] = bs, be, hs, he
                else: a[0], a[1] = bs, be; b[0], b[1], b[2], b[3] = be, bs, he, hs
            else:
                tgt = bg[0] if bg is b else bg[1]
                side = sm[0] if sm is a else sm[1]
                if EVEN == 'C': tgt = min(tgt, 1.6 * side)
                if sm is a: a[1] = tgt
                else: b[0] = tgt
        _clamp(G, ci, E)


def _mix(terms):
    """linear combination of normal corner extents [(weight, [ein, eout, hin, hout])] on lengths; None if any
    term is missing or explicit"""
    acc = [0.0] * 4
    for w, e in terms:
        if e is None or e[2] is None: return None
        acc[0] += w * e[0]; acc[1] += w * e[1]; acc[2] += w * e[0] * e[2]; acc[3] += w * e[1] * e[3]
    ein = max(acc[0], 0.0); eout = max(acc[1], 0.0)
    if ein < 0.5 or eout < 0.5: return None
    return [ein, eout, max(acc[2], 0.0) / ein, max(acc[3], 0.0) / eout]


def _combine(G, sources, fallback_rond):
    """corner extents of a master defined as a combination of other masters' extents, so that the variation
    model predicts them without an extra delta set; corners the sources do not all round use the plain formula"""
    given = {}
    for ci in G['ink']:
        row = []
        for i in range(len(G['segs'][ci])):
            row.append(_mix([(w, e[ci][i]) for w, e in sources]) if G['A'][ci][i] is not None else None)
        given[ci] = row
    return _extents(G, fallback_rond, given)


def _blend(Ga, Ea, Gb, Eb, G, wb):
    """rounding of a master between two others: every corner cut is the others' in proportion (a missing one
    counts as zero), applied to this master's own skeleton. The variation model then reproduces all three
    ROND states of this master from one delta set, and ROND 0 comes out exactly sharp."""
    wa = 1.0 - wb
    out = {}
    for ci in G['ink']:
        n = len(G['segs'][ci]); row = [None] * n
        for i in range(n):
            ea = Ea[ci][i]; eb = Eb[ci][i]
            if ea is None and eb is None: continue
            za = ea or [0.0, 0.0, 0.0, 0.0]; zb = eb or [0.0, 0.0, 0.0, 0.0]
            ein = wa * za[0] + wb * zb[0]; eout = wa * za[1] + wb * zb[1]
            if za[2] is None or zb[2] is None:
                # a shared tip: blend the control points as offsets from the corner
                offs = []
                for Gm, z in ((Ga, za), (Gb, zb)):
                    sg = Gm['segs'][ci]; V = sg[i][-1]
                    if z[2] is None:
                        offs.append(((z[3][0][0] - V[0], z[3][0][1] - V[1]), (z[3][1][0] - V[0], z[3][1][1] - V[1])))
                    else:
                        d1 = _tan_in(sg[i]); d2 = _tan_out(sg[(i + 1) % n])
                        offs.append(((-d1[0] * z[0] * (1 - z[2]), -d1[1] * z[0] * (1 - z[2])),
                                     (d2[0] * z[1] * (1 - z[3]), d2[1] * z[1] * (1 - z[3]))))
                V = G['segs'][ci][i][-1]
                c1 = (V[0] + wa * offs[0][0][0] + wb * offs[1][0][0], V[1] + wa * offs[0][0][1] + wb * offs[1][0][1])
                c2 = (V[0] + wa * offs[0][1][0] + wb * offs[1][1][0], V[1] + wa * offs[0][1][1] + wb * offs[1][1][1])
                row[i] = [ein, eout, None, (c1, c2)]
            else:
                hl1 = wa * za[0] * za[2] + wb * zb[0] * zb[2]; hl2 = wa * za[1] * za[3] + wb * zb[1] * zb[3]
                row[i] = [ein, eout, hl1 / ein if ein > 1e-6 else 0.0, hl2 / eout if eout > 1e-6 else 0.0]
        out[ci] = row
    return out


TRUE_CAPS = True
CAPLOG = []
CAP_CIRCLE = False


def _sp(s, t):
    """point and unit tangent of segment s at parameter t"""
    if s[0] == 'L':
        p = (s[1][0] + (s[2][0] - s[1][0]) * t, s[1][1] + (s[2][1] - s[1][1]) * t)
        return p, _unit(s[2][0] - s[1][0], s[2][1] - s[1][1])
    P = s[1:]; m = 1 - t
    d = (3 * m * m * (P[1][0] - P[0][0]) + 6 * m * t * (P[2][0] - P[1][0]) + 3 * t * t * (P[3][0] - P[2][0]),
         3 * m * m * (P[1][1] - P[0][1]) + 6 * m * t * (P[2][1] - P[1][1]) + 3 * t * t * (P[3][1] - P[2][1]))
    if math.hypot(*d) < 1e-9: d = (P[3][0] - P[0][0], P[3][1] - P[0][1])
    return _bez(P, t), _unit(*d)


def _line_hit(s, O, n):
    """parameter of segment s where it crosses the line through O normal to n, nearest O; None if it does not"""
    f = lambda t: (_sp(s, t)[0][0] - O[0]) * n[0] + (_sp(s, t)[0][1] - O[1]) * n[1]
    N = 64; best = None
    prev = f(0.0)
    for i in range(1, N + 1):
        t1 = i / N; cur = f(t1)
        if prev == 0 or prev * cur < 0:
            lo, hi = (i - 1) / N, t1
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                if f(lo) * f(mid) <= 0: hi = mid
                else: lo = mid
            t = 0.5 * (lo + hi); d = math.dist(_sp(s, t)[0], O)
            if best is None or d < best[1]: best = (t, d)
        prev = cur
    return None if best is None else best[0]


def _true_caps(G, ext, rond, skip=()):
    """a stroke end the rounding uses up entirely (ROND 100): one cap, round about the stroke's axis where the cap
    begins, its apex on the cut. The corners rounded each on its own, against the tangents at the very end, leave a
    club where the stroke still turns there (the tail of ㄱ, the feet of ㅅ). Ends a flat is left on keep their
    corners (Black, ROND 50)."""
    if rond <= 50 or not TRUE_CAPS: return
    for c in G['ink']:
        if c in skip: continue
        sg = G['segs'][c]; n = len(sg); A = G['A'][c]; E = ext[c]
        if n < 4: continue
        for e in range(n):
            k, q = (e - 1) % n, e
            end = sg[e]
            if end[0] != 'L': continue
            ak, aq = A[k], A[q]
            if not (ak and aq and ak[0] == 'cap' and aq[0] == 'cap' and ak[1] == 'out' and aq[1] == 'in'): continue
            ek, eq = E[k], E[q]
            if not (ek and eq and ek[2] is not None and eq[2] is not None and ek[0] > 0 and eq[1] > 0): continue
            sk = sg[k]; sq = sg[(q + 1) % n]
            # the sides as round_contour trims them at their far corners first
            ef, eb = E[(k - 1) % n], E[(q + 1) % n]
            if ef and ef[1] > 0: sk = _trim_start(sk, min(ef[1], _seg_len(sk)))[0]
            if eb and eb[0] > 0: sq = _trim_end(sq, min(eb[0], _seg_len(sq)))[0]
            Vk, Vq = end[1], end[2]
            tk = _tan_in(sk); tq = _tan_out(sq)
            if -(tk[0] * tq[0] + tk[1] * tq[1]) < math.cos(math.radians(25)): continue
            if sk[0] == 'L' and sq[0] == 'L' and abs((Vk[0] - Vq[0]) * tk[0] + (Vk[1] - Vq[1]) * tk[1]) < 0.05 * _chord(end):
                continue                      # a square end on straight sides: the corners already make the cap
            cut = _unit(Vq[0] - Vk[0], Vq[1] - Vk[1])
            ncut = (-cut[1], cut[0])

            def section(tA):
                """the cross-section starting at sk(tA): (A, tangent, tB, B, tangent, apex, width, axial extent)"""
                Ap, dA = _sp(sk, tA)
                tB = _line_hit(sq, Ap, dA)
                if tB is None: return None
                Bp, dB = _sp(sq, tB)
                w = math.dist(Ap, Bp)
                fwd = _unit(dA[0] - dB[0], dA[1] - dB[1])
                C0 = ((Ap[0] + Bp[0]) / 2, (Ap[1] + Bp[1]) / 2)
                den = fwd[0] * ncut[0] + fwd[1] * ncut[1]
                if abs(den) < 1e-6: return None
                x = ((Vk[0] - C0[0]) * ncut[0] + (Vk[1] - C0[1]) * ncut[1]) / den
                M = (C0[0] + fwd[0] * x, C0[1] + fwd[1] * x)
                return Ap, dA, tB, Bp, dB, M, w, x, fwd
            # the station: where the axial extent of the cap is what a square end of that width gets
            lo, hi = 1.0, 0.0
            ok = None
            for _ in range(28):
                mid = 0.5 * (lo + hi)
                S = section(mid)
                if S is None: lo = mid; continue
                al, ac, ha, hc = _cap_params(S[6], rond)
                if S[7] < al: lo = mid
                else: hi = mid; ok = S
            S = ok
            if S is None: continue
            Ap, dA, tB, Bp, dB, M, w, X, fwd = S
            al, ac, ha, hc = _cap_params(w, rond)
            if ac < 0.48 * w: continue
            u = (M[0] - Vk[0]) * cut[0] + (M[1] - Vk[1]) * cut[1]
            L = _chord(end)
            if not (0.15 * L < u < 0.85 * L): continue
            ein_k = math.dist(Ap, Vk) if sk[0] == 'L' else (1.0 - hi) * _arc(sk)
            eout_q = math.dist(Bp, Vq) if sq[0] == 'L' else tB * _arc(sq)
            if ein_k > 0.95 * _seg_len(sk) or eout_q > 0.95 * _seg_len(sq): continue
            perp = (-fwd[1], fwd[0])
            sgn = 1.0 if (Vk[0] - M[0]) * perp[0] + (Vk[1] - M[1]) * perp[1] > 0 else -1.0
            pk = (perp[0] * sgn, perp[1] * sgn)
            hl = hc * w / 2; hx = ha * X
            CAPLOG.append((id(G), c, Ap, Bp, M))
            E[k] = [ein_k, u, None, ('cap', hx, None, None, (pk[0] * hl, pk[1] * hl))]
            E[q] = [L - u, eout_q, None, ('cap', None, (-pk[0] * hl, -pk[1] * hl), hx, None)]


@functools.lru_cache(2048)
def build(cp):
    """-> {(master index, rond index): contours as ops}; one point structure for all of them.
    Thin, Regular and Black carry Allo's rounding in full at ROND 0 and 50, Thin and Regular also at 100.
    Black at ROND 100 adds to its ROND 50 rounding what Regular adds, so it stays less round than the Latin.
    Bold has its own skeleton and takes its rounding from Regular and Black in proportion."""
    Gs = [_analyse_master(cp, u) for _, u in MASTERS]
    E = {}
    SK = {}
    PARTS.clear()
    for mi in (0, 1, 3):
        for ri in (1, 2):
            if (mi, ri) == (3, 2): continue
            E[(mi, ri)] = _extents(Gs[mi], RONDS[ri])
    E[(3, 2)] = _combine(Gs[3], [(1.0, E[(3, 1)]), (1.0, E[(1, 2)]), (-1.0, E[(1, 1)])], 79.0)
    for mi in (0, 1, 3):
        for ri in (1, 2):
            _clamp_visible(Gs[mi], E[(mi, ri)])
            _chamfers(Gs[mi], E[(mi, ri)], RONDS[ri])
            SK[(mi, ri)] = _kiss(Gs[mi], E[(mi, ri)], RONDS[ri])
            _even_ends(Gs[mi], E[(mi, ri)])
            _graze(Gs[mi], E[(mi, ri)], RONDS[ri], SK[(mi, ri)])
    for ri in (1, 2):
        Eb = _blend(Gs[1], E[(1, ri)], Gs[3], E[(3, ri)], Gs[2], W700)
        # Bold's own geometry decides which corners are merged, hidden or trimmed; the blend only sets how round
        # the ones that show are
        Eo = _extents(Gs[2], RONDS[ri])
        _chamfers(Gs[2], Eo, RONDS[ri])
        for ci in Gs[2]['ink']:
            for i, eo in enumerate(Eo[ci]):
                eb = Eb[ci][i]
                if eo is None:
                    Eb[ci][i] = None
                elif eo[2] is None:
                    Eb[ci][i] = list(eo)               # a shared tip: the arc fitted to Bold's own strokes
                elif eo[2] == 0.0:
                    Eb[ci][i] = None                   # a hidden corner: trimmed below, against the blended rounding
                elif eb is None:
                    Eb[ci][i] = list(eo)
            _clamp(Gs[2], ci, Eb[ci])
        # corners still sharp that the blended rounding of a neighbour lays bare
        _clamp_visible(Gs[2], Eb)
        _chamfers(Gs[2], Eb, RONDS[ri])
        SK[(2, ri)] = _kiss(Gs[2], Eb, RONDS[ri])
        _even_ends(Gs[2], Eb)
        _graze(Gs[2], Eb, RONDS[ri], SK[(2, ri)])
        E[(2, ri)] = Eb
    for mi in (0, 1, 2):
        _true_caps(Gs[mi], E[(mi, 2)], RONDS[2], skip={sk[0] for sk in SK.get((mi, 2)) or []})
    LAST_E.clear(); LAST_E[cp] = (Gs, E)
    res = {}
    for mi in range(len(MASTERS)):
        res[(mi, 0)] = (Gs[mi], {ci: [None] * len(Gs[mi]['segs'][ci]) for ci in Gs[mi]['ink']})
        for ri in (1, 2):
            res[(mi, ri)] = (Gs[mi], E[(mi, ri)])
    G0 = Gs[0]
    nC = len(G0['inst'])
    struct = []
    for ci in range(nC):
        if ci not in G0['ink']:
            struct.append(None); continue
        n = len(G0['segs'][ci]); st = [0] * n
        for (G, ext) in res.values():
            for i, e in enumerate(ext.get(ci, [])):
                if e is None: continue
                if e[2] is None or e[2] > 0: st[i] = 'C'
                elif st[i] == 0: st[i] = 'L'
        struct.append(tuple(st))
    # a join made for good at ROND 50 is made at ROND 0 too, so the stroke does not grow along the axis. A stem
    # drawn back is not: square, the graze is the source's own drawing, and drawn back by a rounded end's worth
    # the two square corners would meet at a point
    for mi in range(len(MASTERS)): SK[(mi, 0)] = [sk for sk in SK.get((mi, 1)) or [] if sk[2] > 0]
    LAST_SINKS.clear(); LAST_SINKS.update({k: v for k, v in SK.items() if v})
    if KISS_ON: PARTS_OF[cp] = sorted(set(PARTS))
    out = {}
    for key, (G, ext) in res.items():
        inst = list(G['inst'])
        for c, new, *_ in SK.get(key) or []:
            inst[c] = [(new[i] + tuple(p[2:])) if i in new else p for i, p in enumerate(inst[c])]
        out[key] = [round_contour(inst[ci], struct[ci], ext.get(ci)) for ci in range(nC)]
    return out


def glyph(cp, mi, rond):
    return build(cp)[(mi, RONDS.index(float(rond)))]
