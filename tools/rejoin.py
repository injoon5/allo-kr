"""Rebuild the .join forms in a vf pickle (each glyph with 'join'), keeping everything else."""
import sys, pickle
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import kr, buildvf
from multiprocessing import Pool


def one(cp):
    kr.KISS_ON = False
    try:
        Bj = kr.build.__wrapped__(cp)
    finally:
        kr.KISS_ON = True
    return cp, buildvf.encode(cp, Bj)


if __name__ == '__main__':
    res = pickle.load(open(sys.argv[1], 'rb'))
    cps = [r['cp'] for r in res if 'join' in r]
    with Pool(4) as p: new = dict(p.map(one, cps, chunksize=4))
    bad = [chr(c) for c, j in new.items() if 'error' in j]
    for r in res:
        if r.get('cp') in new: r['join'] = new[r['cp']]
    pickle.dump(res, open(sys.argv[1], 'wb'), protocol=4)
    print('rejoined', len(new), 'errors', bad)
