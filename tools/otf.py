"""Convert the variable TTF (glyf + gvar) into a variable OTF (CFF2).

Each quadratic contour becomes a cubic contour by exact degree elevation; every gvar tuple
becomes a CFF2 region with the same support, and its deltas go through the same linear map.
Composites are decomposed with their offset deltas. Contours are reversed to the CFF direction.

usage: otf.py in.ttf out.otf [cubic.pkl,...]   (glyphs in the cubic pickles are taken from their cubic masters)
"""
import sys, pickle, functools
from multiprocessing import Pool

import numpy as np
from fontTools.ttLib import TTFont, newTable
from fontTools.varLib.iup import iup_delta
from fontTools.cffLib.specializer import specializeCommands, commandsToProgram
from fontTools.misc.psCharStrings import T2CharString
from fontTools.fontBuilder import FontBuilder
from fontTools.varLib.builder import buildVarRegionList, buildVarData, buildVarStore
from fontTools.cffLib import VarStoreData, maxStackLimit

FONT = None
CUBIC = {}    # glyph name -> cubic.py encoding


def _region_key(axes):
    return tuple(sorted(axes.items()))


def _simple(name):
    """contours of a simple glyph: list of (on flags, default N x 2, {region: N x 2 deltas})"""
    glyf = FONT['glyf']
    g = glyf[name]
    coords, ends, flags = g.getCoordinates(glyf)
    P = np.array(coords, dtype=float).reshape(-1, 2)
    n = len(P)
    D = {}
    for v in FONT['gvar'].variations.get(name, []):
        d = v.coordinates[:n]
        if any(c is None for c in d):
            full = list(v.coordinates[:n]) + [(0, 0)] * 4
            d = iup_delta(full, list(map(tuple, P)) + [(0, 0)] * 4, list(ends))[:n]
        arr = np.array(d, dtype=float).reshape(-1, 2)
        if np.any(arr):
            r = _region_key(v.axes)
            D[r] = D.get(r, 0) + arr
    out, s = [], 0
    for e in ends:
        on = [bool(f & 1) for f in flags[s:e + 1]]
        out.append((on, P[s:e + 1], {r: a[s:e + 1] for r, a in D.items()}))
        s = e + 1
    return out


def _contours(name):
    g = FONT['glyf'][name]
    if g.numberOfContours == 0:
        return []
    if not g.isComposite():
        return _simple(name)
    offs = {}
    for v in FONT['gvar'].variations.get(name, []):
        r = _region_key(v.axes)
        for i, c in enumerate(v.coordinates[:len(g.components)]):
            if c is not None and c != (0, 0):
                offs.setdefault(i, {})
                offs[i][r] = offs[i].get(r, 0) + np.array(c, dtype=float)
    out = []
    for i, comp in enumerate(g.components):
        if hasattr(comp, 'transform'):
            T = np.array(comp.transform, dtype=float)
        else:
            T = np.eye(2)
        o = np.array([comp.x, comp.y], dtype=float)
        for on, P, D in _contours(comp.glyphName):
            P2 = P @ T + o
            D2 = {r: a @ T for r, a in D.items()}
            for r, od in offs.get(i, {}).items():
                D2[r] = D2.get(r, np.zeros_like(P2)) + od
            out.append((on, P2, D2))
    return out


def _blossom(p, u):
    """blossom of a cubic with control values p at parameters u (3 values)"""
    p = list(p)
    for t in u:
        p = [a + (b - a) * t for a, b in zip(p, p[1:])]
    return p[0]


@functools.lru_cache(None)
def _cu2qu_matrix(n):
    """A (n x 4): the off-curve points cu2qu makes from a cubic for a spline of n quadratics
    (fontTools.cu2qu.cubic_approx_spline), as a linear map of the cubic's control points"""
    A = np.zeros((n, 4))
    for j in range(4):
        p = [0.0] * 4; p[j] = 1.0
        for i in range(n):
            a, b = i / n, (i + 1) / n
            c0, c1, c2, c3 = (_blossom(p, u) for u in ((a, a, a), (a, a, b), (a, b, b), (b, b, b)))
            _p1 = c0 + (c1 - c0) * 1.5
            _p2 = c3 + (c2 - c3) * 1.5
            t = i / (n - 1)
            A[i, j] = _p1 + (_p2 - _p1) * t
    return A


def _cubic_map(on, P, D):
    """weights W (K x N) and segment kinds for one closed quadratic contour, already reversed
    for CFF. Row 0 is the start point; each segment adds 1 (line) or 3 (curve) rows.
    A run of off-curve points between two on-curve points is one cubic that cu2qu split: it is
    recovered (least squares through cu2qu's own linear map) when that reproduces the run in every
    master within 2.5 units (rounding and IUP noise); otherwise each quadratic piece is raised to a cubic."""
    n = len(on)
    if not any(on):
        return None, None
    k = on.index(True)
    idx = list(range(k, n)) + list(range(k))
    segs = []   # (kind, start weights, [weights...]) going forward
    i = 0
    unit = np.eye(n)
    while i < n:
        a = unit[idx[i]]
        offs = []
        j = i + 1
        while not on[idx[j % n]]:
            offs.append(idx[j % n]); j += 1
        b = unit[idx[j % n]]
        if not offs:
            segs.append(('l', a, [b]))
        else:
            fit = None
            m = len(offs)
            if m >= 2:
                A = _cu2qu_matrix(m)
                G = np.linalg.pinv(A[:, 1:3])                     # 2 x m
                Q = np.array([unit[o] for o in offs])            # m x n
                c1 = G[0] @ Q - (G[0] @ A[:, 0]) * a - (G[0] @ A[:, 3]) * b
                c2 = G[1] @ Q - (G[1] @ A[:, 0]) * a - (G[1] @ A[:, 3]) * b
                C = np.array([a, c1, c2, b])                     # 4 x n
                R = A @ C - Q                                    # residual map, m x n
                worst = max([np.abs(R @ P).max()] + [np.abs(R @ d).max() for d in D.values()])
                if worst <= 2.5:
                    fit = (c1, c2)
            if fit:
                segs.append(('c', a, [fit[0], fit[1], b]))
            else:
                pts = [a] + [unit[o] for o in offs] + [b]
                start = a
                for t in range(1, len(pts) - 1):
                    q = pts[t]
                    end = pts[t + 1] if t == len(pts) - 2 else (pts[t] + pts[t + 1]) / 2
                    segs.append(('c', start, [start / 3 + 2 * q / 3, 2 * q / 3 + end / 3, end]))
                    start = end
        i = j
    # reverse direction: same start point, segments in reverse order with reversed controls
    rev = []
    for kind, a, pts in reversed(segs):
        if kind == 'l':
            rev.append(('l', [a]))
        else:
            rev.append(('c', [pts[1], pts[0], a]))
    if rev and rev[-1][0] == 'l':
        rev.pop()                              # closepath draws the last line
    rows = [segs[0][1]]
    kinds = []
    for kind, pts in rev:
        kinds.append(kind)
        rows.extend(pts)
    return np.array(rows), kinds


def _charstring(name):
    cs = _contours(name)
    regions = sorted({r for _, _, D in cs for r in D})
    cmds = []
    cur_d = np.zeros(2)
    cur_r = np.zeros((len(regions), 2))
    for on, P, D in cs:
        W, kinds = _cubic_map(on, P, D)
        if W is None:
            continue
        A = np.rint(W @ P)                                     # K x 2 default
        R = np.zeros((len(regions), len(W), 2))
        for j, r in enumerate(regions):
            if r in D:
                R[j] = np.rint(W @ D[r])

        def arg(row, cur_d, cur_r):
            out = []
            for ax in (0, 1):
                d0 = int(A[row, ax] - cur_d[ax])
                if regions:
                    ds = [int(x) for x in (R[:, row, ax] - cur_r[:, ax])]
                    out.append([d0] + ds + [1] if any(ds) else d0)
                else:
                    out.append(d0)
            return out

        cmds.append(('rmoveto', arg(0, cur_d, cur_r)))
        cur_d, cur_r = A[0], R[:, 0]
        row = 1
        for kind in kinds:
            if kind == 'l':
                cmds.append(('rlineto', arg(row, cur_d, cur_r)))
                cur_d, cur_r = A[row], R[:, row]
                row += 1
            else:
                a = []
                for t in range(3):
                    a += arg(row + t, cur_d, cur_r)
                    cur_d, cur_r = A[row + t], R[:, row + t]
                cmds.append(('rrcurveto', a))
                row += 3
    # every blend list must have one delta per region of the glyph's VarData
    k = len(regions)
    for _, args in cmds:
        for i, a in enumerate(args):
            if isinstance(a, list):
                assert len(a) == k + 2
    cmds = specializeCommands(cmds, generalizeFirst=False, maxstack=maxStackLimit)
    return name, tuple(regions), commandsToProgram(cmds)


def _f2(v):
    return round(v * 16384) / 16384


def _region_of(sup):
    return tuple(sorted((a, tuple(_f2(x) for x in t)) for a, t in sup.items()))


def _charstring_cubic(name, d):
    """charstring from cubic.py's encoding: kinds per contour, base points, (support, deltas) tuples"""
    base = d['base']
    regs = [(_region_of(sup), dl) for sup, dl in d['tuples']]
    # optical size moves the whole outline (spacing only): take each opsz shift from the TrueType glyph
    g = FONT['glyf'][name]
    if g.numberOfContours > 0:
        for v in FONT['gvar'].variations.get(name, []):
            if set(v.axes) == {'opsz'}:
                dx = next(c for c in v.coordinates[:g.endPtsOfContours[-1] + 1] if c is not None)
                regs.append((_region_key(v.axes), np.tile(np.array(dx, dtype=float), (len(base), 1))))
    regions = sorted({r for r, _ in regs})
    R = np.zeros((len(regions), len(base), 2))
    for r, dl in regs:
        R[regions.index(r)] += dl
    cmds = []
    cur, i = -1, 0

    def arg(row, cur):
        out = []
        for ax in (0, 1):
            d0 = int(base[row, ax] - (base[cur, ax] if cur >= 0 else 0))
            ds = [int(x) for x in (R[:, row, ax] - (R[:, cur, ax] if cur >= 0 else 0))] if regions else []
            out.append([d0] + ds + [1] if any(ds) else d0)
        return out

    for ks in d['kinds']:
        for k in ks:
            if k == 'M':
                cmds.append(('rmoveto', arg(i, cur))); cur = i; i += 1
            elif k == 'L':
                cmds.append(('rlineto', arg(i, cur))); cur = i; i += 1
            else:
                a = arg(i, cur) + arg(i + 1, i) + arg(i + 2, i + 1)
                cmds.append(('rrcurveto', a)); cur = i + 2; i += 3
    assert i == len(base)
    cmds = specializeCommands(cmds, generalizeFirst=False, maxstack=maxStackLimit)
    return name, tuple(regions), commandsToProgram(cmds)


def _init(path, cubic=None):
    global FONT, CUBIC
    FONT = TTFont(path)
    CUBIC = {}
    if cubic:
        for p in cubic.split(','):
            for r in pickle.load(open(p, 'rb')):
                if 'error' in r:
                    continue
                CUBIC['uni%04X' % r['cp']] = r['main']
                if 'join' in r:
                    CUBIC['uni%04X.join' % r['cp']] = r['join']


def _glyph(name):
    if name in CUBIC:
        return _charstring_cubic(name, CUBIC[name])
    return _charstring(name)


def main(src, dst, cubic=None):
    order = TTFont(src).getGlyphOrder()
    with Pool(initializer=_init, initargs=(src, cubic)) as pool:
        res = pool.map(_glyph, order, chunksize=64)
    keys = sorted({k for _, rs, _ in res for k in rs})
    index = {k: i for i, k in enumerate(keys)}

    font = TTFont(src)
    tags = [a.axisTag for a in font['fvar'].axes]
    regions = [dict(k) for k in keys]
    sets = {(): 0}
    for _, rs, _ in res:
        if rs and rs not in sets:
            sets[rs] = len(sets)
    for t in ('glyf', 'loca', 'gvar', 'gasp', 'fpgm', 'prep', 'cvt '):
        if t in font:
            del font[t]
    maxp = newTable('maxp')
    maxp.tableVersion = 0x00005000
    maxp.numGlyphs = len(order)
    font['maxp'] = maxp

    fb = FontBuilder(font=font)
    charstrings = {}
    for name, rs, prog in res:
        if sets.get(rs, 0):
            prog = [sets[rs], 'vsindex'] + prog
        charstrings[name] = T2CharString(program=prog)
    fb.setupCFF2(charstrings)

    varData = [buildVarData([index[k] for k in rs], None, optimize=False) for rs in sets]
    store = VarStoreData(otVarStore=buildVarStore(buildVarRegionList(regions, tags), varData))
    top = font['CFF2'].cff.topDictIndex[0]
    top.VarStore = store
    for fd in top.FDArray:
        fd.Private.vstore = store
    font['post'].formatType = 2.0   # keep glyph names: CFF2 has none
    font.save(dst)
    print(dst, len(order), 'glyphs', len(regions), 'regions', len(sets), 'region sets')


if __name__ == '__main__':
    main(*sys.argv[1:4])
