"""Add the generated Hangul to a copy of AlloVariable.ttf as variable TrueType glyphs."""
import sys, os, math, pickle, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths
import numpy as np
import kr, snap
from fontTools.cu2qu import curves_to_quadratic
from fontTools.cu2qu.errors import ApproxNotFoundError
from fontTools.varLib.models import VariationModel
from fontTools.varLib.iup import iup_delta_optimize

ALLO = paths.ALLO
W700 = 0.53997802734375                     # user wght 700 after avar
WN = (-1.0, 0.0, W700, 1.0)
RN = (-1.0, 0.0, 1.0)
ALLKEYS = [(mi, ri) for mi in range(4) for ri in range(3)]
# Bold normally needs one master (see kr.build); glyphs where the model would not reproduce Bold at ROND 0 / 100
# closely enough get all three
KEYS = [k for k in ALLKEYS if k[0] != 2 or k[1] == 1]


def _loc(k):
    return {a: v for a, v in (('wght', WN[k[0]]), ('ROND', RN[k[1]])) if v != 0}


import functools


@functools.lru_cache(None)
def _model(keys):
    return VariationModel([_loc(k) for k in keys], axisOrder=['opsz', 'wght', 'ROND'])


MODEL = _model(tuple(KEYS))
TOL0, TOL2 = 2.5, 2.5        # allowed error of Bold at ROND 0 and 100: its own trims and tips must come out as built
DEFAULT = KEYS.index((1, 1))
# optical size: spacing only. advance deltas at opsz 9 and at opsz 32
OPSZ = (({'opsz': (-1.0, -1.0, 0.0)}, 34), ({'opsz': (0.0, 1.0, 1.0)}, -52))
# masters whose rounding is defined so that the model predicts it: only real differences are stored
ADV = kr.ADV


def tt_masters(masters):
    """masters: list (per master) of contours as ops -> (flags, endPts, [coords array per master]) in TrueType
    direction, same structure everywhere"""
    nM = len(masters); nC = len(masters[0])
    flags = []; ends = []; pts = [[] for _ in range(nM)]
    for c in range(nC):
        ops = [m[c] for m in masters]
        n = len(ops[0])
        assert all(len(o) == n and [x[0] for x in o] == [x[0] for x in ops[0]] for o in ops), 'structure'
        cf = []; cp = [[] for _ in range(nM)]
        for k in range(1, n):
            if ops[0][k][0] == 'L':
                cf.append(1)
                for m in range(nM): cp[m].append(ops[m][k][1])
            else:
                curves = [[ops[m][k - 1][-1], ops[m][k][1], ops[m][k][2], ops[m][k][3]] for m in range(nM)]
                q = None
                for tol in (1.0, 2.0, 4.0, 8.0):
                    try:
                        q = curves_to_quadratic(curves, [tol] * nM); break
                    except ApproxNotFoundError:
                        continue
                if q is None: raise ValueError('cu2qu')
                nq = len(q[0])
                cf.extend([0] * (nq - 2) + [1])
                for m in range(nM): cp[m].extend(q[m][1:])
        cf.reverse()
        for m in range(nM): cp[m].reverse(); pts[m].extend(cp[m])
        flags.extend(cf); ends.append(len(flags) - 1)
    return flags, ends, [np.array(p, dtype=float).reshape(-1, 2) for p in pts]


def make(cp):
    """-> dict with the default outline and its variation tuples, or {'error': ...}. A glyph whose parted strokes
    would pinch somewhere between the masters also carries its .join form ('join') and the axis boxes it is shown
    in ('boxes'); see snap.py"""
    try:
        B = kr.build(cp)
        pairs = kr.PARTS_OF.get(cp, [])
        Gs = kr.LAST_E[cp][0]
        d = encode(cp, B)
        if 'error' in d or not pairs: return d
        th = [[min(G['th'][c1], G['th'][c2]) for G in Gs] for c1, c2 in pairs]
        bx = snap.boxes(snap.band(B, pairs, th))
        if not bx: return d
        kr.KISS_ON = False
        try:
            Bj = kr.build.__wrapped__(cp)          # not the memoised default
        finally:
            kr.KISS_ON = True
        j = encode(cp, Bj)
        if 'error' in j: return {'cp': cp, 'error': 'join: ' + j['error']}
        d['join'] = j; d['boxes'] = bx
        return d
    except Exception as e:
        return {'cp': cp, 'error': repr(e)[:200]}


def encode(cp, B):
    """masters -> the default outline and its variation tuples"""
    try:
        flags, ends, co = tt_masters([B[k] for k in ALLKEYS])
    except Exception as e:
        return {'cp': cp, 'error': repr(e)[:200]}
    N = len(flags)
    advs = [int(round(kr.adv(cp, u))) for _, u in kr.MASTERS]
    adv = advs[1]
    full = {k: np.vstack([c, np.array([[0, 0], [advs[k[0]], 0], [0, 0], [0, 0]], dtype=float)]) for k, c in zip(ALLKEYS, co)}
    full[(1, 1)] = np.rint(full[(1, 1)])
    keys = KEYS; model = MODEL
    deltas = model.getDeltas([full[k].copy() for k in keys], round=np.rint)
    devs = [float(np.abs(model.interpolateFromDeltas(_loc(k), [x.copy() for x in deltas]) - full[k]).max()) for k in ((2, 0), (2, 2))]
    extra = [k for k, d, t in (((2, 0), devs[0], TOL0), ((2, 2), devs[1], TOL2)) if d > t]
    if extra:
        keys = [k for k in ALLKEYS if k in KEYS or k in extra]
        model = _model(tuple(keys))
        deltas = model.getDeltas([full[k].copy() for k in keys], round=np.rint)
    dev = devs
    soft = {i for i in range(len(keys)) if keys[model.reverseMapping[i]] == (3, 2)}
    base = deltas[0]
    coords = [tuple(p) for p in base.tolist()]
    tuples = []; advd = []
    for k, (sup, d) in enumerate(zip(model.supports[1:], deltas[1:]), 1):
        if k in soft:
            d = d.copy(); d[np.abs(d).max(axis=1) <= 1.0] = 0
        if not d.any(): continue
        if d[N + 1][0]: advd.append((dict(sup), int(d[N + 1][0])))
        dl = [tuple(p) for p in d.astype(int).tolist()]
        opt = iup_delta_optimize(dl, coords, ends, 0.5)
        if sum(1 for x in opt if x is not None) > 0.8 * len(dl): opt = dl
        tuples.append((sup, opt))
    opsz = [(sup, int(round(d * adv / ADV))) for sup, d in OPSZ]
    for sup, dadv in opsz:
        dx = dadv // 2
        dl = [None] * (N + 4)
        for e in ends: dl[e] = (dx, 0)
        dl[N] = (0, 0); dl[N + 1] = (dadv, 0)
        tuples.append((sup, dl))
    return {'cp': cp, 'flags': bytes(flags), 'ends': ends, 'coords': base[:N].astype(np.int16), 'tuples': tuples,
            'bold_dev': dev, 'adv': adv, 'advd': advd + [(dict(sup), d) for sup, d in opsz]}


def glyph_from(d):
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates, flagOnCurve, flagOverlapSimple
    from array import array
    g = Glyph()
    g.numberOfContours = len(d['ends'])
    g.endPtsOfContours = list(d['ends'])
    g.coordinates = GlyphCoordinates([tuple(int(v) for v in p) for p in d['coords'].tolist()])
    fl = array('B', [flagOnCurve if f else 0 for f in d['flags']])
    if len(d['ends']) > 1 and len(fl): fl[0] |= flagOverlapSimple
    g.flags = fl
    g.program = __import__('fontTools.ttLib.tables.ttProgram', fromlist=['Program']).Program()
    g.program.fromBytecode(b'')
    return g


def run(cps, out, workers=4):
    from multiprocessing import Pool
    t = time.time()
    with Pool(workers) as pool:
        res = pool.map(make, cps, chunksize=16)
    print('generated', len(res), 'in', round(time.time() - t), 's', flush=True)
    pickle.dump(res, open(out, 'wb'), protocol=4)
    print('join forms', sum(1 for r in res if 'join' in r), ''.join(chr(r['cp']) for r in res if 'join' in r)[:200])
    bad = [r for r in res if 'error' in r]
    print('errors', len(bad), [(chr(r['cp']), r['error']) for r in bad[:10]])
    ok = [r for r in res if 'error' not in r]
    print('avg points', sum(len(r['flags']) for r in ok) / max(len(ok), 1), 'extra bold masters: R0', sum(1 for r in ok if r['bold_dev'][0] > TOL0), 'R100', sum(1 for r in ok if r['bold_dev'][1] > TOL2))
    import collections
    print('bold dev histogram R0', sorted(collections.Counter(min(int(r['bold_dev'][0]), 20) for r in ok).items()))


if __name__ == '__main__':
    import random
    what = sys.argv[1]
    if what == 'sample':
        random.seed(5)
        cps = sorted(set(random.sample(range(0xAC00, 0xD7A4), int(sys.argv[2]))) | set(ord(c) for c in '나를됐싫값뷁쓴쩼한글다람쥐헌쳇바퀴에타고파동해물과백두산이마르닳도록'))
        run(cps, paths.build('vf_sample.pkl'))
    elif what == 'punct':
        import punct
        run([c for c in punct.CPS if c in kr.ref()], paths.build('vf_punct.pkl'))
    else:
        cps = list(range(0xAC00, 0xD7A4)) + [c for c in range(0x3131, 0x3164) if c in kr.ref()]
        run(cps, paths.build('vf_all.pkl'))
