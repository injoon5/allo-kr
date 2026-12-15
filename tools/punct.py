"""Korean punctuation and symbols from the Pretendard variable font (reference data, OFL), stored in the same
form as the Hangul reference: {cp: {'name', 'w', 'adv', 'layers': {thin|regular|black: [contour]}}}, source units."""
import sys, pickle
from fontTools.ttLib import TTFont
from fontTools.pens.basePen import BasePen
from fontTools.varLib.instancer import instantiateVariableFont

K = 2896 / 2048
CPS = [0x203B, 0x318D, 0x321C, 0x3001, 0x3002, 0x3003, 0x3008, 0x3009, 0x300A, 0x300B, 0x300C, 0x300D, 0x300E,
       0x300F, 0x3010, 0x3011, 0x3014, 0x3015, 0x301C, 0xFF5E]


class Rec(BasePen):
    def __init__(self, gs):
        super().__init__(gs); self.cs = []
    def _moveTo(self, p): self.cs.append({'start': p, 'segs': []}); self.cur = p
    def _lineTo(self, p): self.cs[-1]['segs'].append(('L', self.cur, p)); self.cur = p
    def _qCurveToOne(self, q, p):
        a = self.cur
        c1 = (a[0] + 2 / 3 * (q[0] - a[0]), a[1] + 2 / 3 * (q[1] - a[1]))
        c2 = (p[0] + 2 / 3 * (q[0] - p[0]), p[1] + 2 / 3 * (q[1] - p[1]))
        self.cs[-1]['segs'].append(('C', a, c1, c2, p)); self.cur = p
    def _closePath(self):
        c = self.cs[-1]
        if not c['segs'] or c['segs'][-1][0] == 'L':
            c['segs'].append(('L', self.cur, c['start']))


def nodes(segs):
    """segments (TrueType direction) -> reversed node list [(x, y, type)]"""
    out = []
    for s in reversed(segs):
        if s[0] == 'L':
            out.append((s[1][0] * K, s[1][1] * K, 'l'))
        else:
            out.append((s[3][0] * K, s[3][1] * K, 'o')); out.append((s[2][0] * K, s[2][1] * K, 'o'))
            out.append((s[1][0] * K, s[1][1] * K, 'c'))
    return out


def main(src, out):
    d = {}
    for m, w in (('thin', 100), ('regular', 400), ('black', 900)):
        f = instantiateVariableFont(TTFont(src), {'wght': w})
        cm = f.getBestCmap(); gs = f.getGlyphSet()
        for cp in CPS:
            if cp not in cm: continue
            p = Rec(gs); gs[cm[cp]].draw(p)
            e = d.setdefault(cp, {'name': cm[cp], 'layers': {}})
            e['layers'][m] = [nodes(c['segs']) for c in p.cs]
            e.setdefault('advs', {})[m] = f['hmtx'][cm[cp]][0]
            if m == 'regular':
                e['adv'] = f['hmtx'][cm[cp]][0]; e['w'] = e['adv'] * K
    for cp, e in d.items():
        L = e['layers']
        assert [[n[2] for n in c] for c in L['thin']] == [[n[2] for n in c] for c in L['regular']] == [[n[2] for n in c] for c in L['black']], hex(cp)
        print(hex(cp), e['name'], e['advs'], [len(c) for c in L['regular']])
    pickle.dump(d, open(out, 'wb'))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
