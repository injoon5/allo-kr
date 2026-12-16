"""Encode the Hangul and punctuation masters as cubic outlines for the OTF (no cu2qu).

Same masters, model and master choice as buildvf.encode; only the outline stays cubic.

usage: cubic.py vf_all.pkl,vf_punct.pkl out.pkl     (the TrueType pickles say which glyphs have a .join form)
"""
import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kr, buildvf
from buildvf import ALLKEYS, KEYS, MODEL, TOL0, TOL2, _loc, _model


def cff_masters(masters):
    """masters: per master, contours as ops -> (kinds per contour, coords per master). Kinds are 'M', 'L', 'C';
    a closing line back to the start is left out (closepath draws it)."""
    nM = len(masters)
    kinds = []; pts = [[] for _ in range(nM)]
    for c in range(len(masters[0])):
        ops = [m[c] for m in masters]
        n = len(ops[0])
        assert all(len(o) == n and [x[0] for x in o] == [x[0] for x in ops[0]] for o in ops), 'structure'
        ks = ['M']
        for m in range(nM): pts[m].append(ops[m][0][1])
        last = n - 1 if ops[0][-1][0] == 'L' else n
        for k in range(1, last):
            if ops[0][k][0] == 'L':
                ks.append('L')
                for m in range(nM): pts[m].append(ops[m][k][1])
            else:
                ks.append('C')
                for m in range(nM): pts[m].extend(ops[m][k][1:4])
        kinds.append(ks)
    return kinds, [np.array(p, dtype=float).reshape(-1, 2) for p in pts]


def encode(B):
    kinds, co = cff_masters([B[k] for k in ALLKEYS])
    full = dict(zip(ALLKEYS, co))
    full[(1, 1)] = np.rint(full[(1, 1)])
    keys = KEYS; model = MODEL
    deltas = model.getDeltas([full[k].copy() for k in keys], round=np.rint)
    devs = [float(np.abs(model.interpolateFromDeltas(_loc(k), [x.copy() for x in deltas]) - full[k]).max())
            for k in ((2, 0), (2, 2))]
    extra = [k for k, d, t in (((2, 0), devs[0], TOL0), ((2, 2), devs[1], TOL2)) if d > t]
    if extra:
        keys = [k for k in ALLKEYS if k in KEYS or k in extra]
        model = _model(tuple(keys))
        deltas = model.getDeltas([full[k].copy() for k in keys], round=np.rint)
    soft = {i for i in range(len(keys)) if keys[model.reverseMapping[i]] == (3, 2)}
    tuples = []
    for k, (sup, d) in enumerate(zip(model.supports[1:], deltas[1:]), 1):
        if k in soft:
            d = d.copy(); d[np.abs(d).max(axis=1) <= 1.0] = 0
        if d.any():
            tuples.append((dict(sup), d.astype(np.int32)))
    return {'kinds': kinds, 'base': deltas[0].astype(np.int32), 'tuples': tuples}


def make(job):
    cp, join = job
    try:
        out = {'cp': cp, 'main': encode(kr.build(cp))}
        if join:
            kr.KISS_ON = False
            try:
                out['join'] = encode(kr.build.__wrapped__(cp))
            finally:
                kr.KISS_ON = True
        return out
    except Exception as e:
        return {'cp': cp, 'error': repr(e)[:200]}


if __name__ == '__main__':
    from multiprocessing import Pool
    jobs = []
    for p in sys.argv[1].split(','):
        for r in pickle.load(open(p, 'rb')):
            if 'error' not in r:
                jobs.append((r['cp'], 'join' in r))
    t = time.time()
    with Pool(4) as pool:
        res = pool.map(make, jobs, chunksize=16)
    bad = [r for r in res if 'error' in r]
    print(len(res), 'glyphs in', round(time.time() - t), 's; errors', len(bad), bad[:5])
    pickle.dump(res, open(sys.argv[2], 'wb'), protocol=4)
