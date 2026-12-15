"""Load Hangul glyphs from the Pretendard source into a pickle: {codepoint: {'w': width, 'layers': {master: [contour,...]}}}
contour = list of (x, y, type) in source units (UPM 2896). Reference data only."""
import os, pickle, sys
import openstep_plist
import paths
from concurrent.futures import ProcessPoolExecutor
PKG = paths.PRET_SRC
M = {'B1F27B51-9973-4381-9301-4FE46FE1CA59': 'thin', 'CD0E3B44-F66A-4791-B84C-A1128DC61275': 'regular', '5C20EF92-B63D-42A8-8878-93C2863E0093': 'black'}

def one(fn):
    with open(os.path.join(PKG, 'glyphs', fn)) as f:
        g = openstep_plist.load(f, use_numbers=True)
    u = g.get('unicode')
    if u is None: return None
    if isinstance(u, list): u = u[0]
    if not (0xAC00 <= u <= 0xD7A3 or 0x3131 <= u <= 0x318E or 0x1100 <= u <= 0x11FF): return None
    out = {'name': g['glyphname'], 'layers': {}}
    for L in g['layers']:
        m = M.get(L.get('layerId'))
        if m is None or L.get('associatedMasterId'): continue
        cs = []
        comps = []
        for s in L.get('shapes', []):
            if 'nodes' in s:
                cs.append([(n[0], n[1], n[2]) for n in s['nodes']])
            else:
                comps.append((s.get('ref'), s.get('pos'), s.get('scale')))
        out['layers'][m] = cs
        out['w'] = L.get('width')
        if comps: out.setdefault('comps', {})[m] = comps
    return u, out

if __name__ == '__main__':
    fns = [f for f in os.listdir(os.path.join(PKG, 'glyphs')) if f.endswith('.glyph')]
    with ProcessPoolExecutor(4) as ex:
        res = [r for r in ex.map(one, fns, chunksize=200) if r]
    d = dict(res)
    print(len(d), sum(1 for u in d if 0xAC00 <= u <= 0xD7A3))
    pickle.dump(d, open(paths.build('ref_hangul.pkl'), 'wb'))
