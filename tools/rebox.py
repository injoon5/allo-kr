"""Recompute the rvrn boxes of the glyphs in a vf pickle that carry a .join form (after a change to snap.py)."""
import sys, pickle
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import kr, snap
from multiprocessing import Pool


def one(cp):
    B = kr.build(cp)
    pairs = kr.PARTS_OF.get(cp, [])
    Gs = kr.LAST_E[cp][0]
    th = [[min(G['th'][c1], G['th'][c2]) for G in Gs] for c1, c2 in pairs]
    return cp, snap.boxes(snap.band(B, pairs, th))


if __name__ == '__main__':
    res = pickle.load(open(sys.argv[1], 'rb'))
    cps = [r['cp'] for r in res if 'join' in r]
    with Pool(4) as p: new = dict(p.map(one, cps, chunksize=4))
    for r in res:
        if r.get('cp') not in new: continue
        if new[r['cp']]: r['boxes'] = new[r['cp']]
        else: r.pop('boxes', None); r.pop('join', None)
    pickle.dump(res, open(sys.argv[1], 'wb'), protocol=4)
    print('reboxed', len(new), 'empty now', sum(1 for v in new.values() if not v))
