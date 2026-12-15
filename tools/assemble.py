"""Patch a copy of AlloVariable.ttf with the generated Hangul glyphs."""
import sys, pickle, time
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import paths
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.ttLib.tables._g_l_y_f import Glyph
import buildvf

FAMILY = 'Allo KR'
CREDIT = ('. Hangul glyphs and Korean punctuation derived from Pretendard, Copyright (c) 2021 Kil Hyung-jin '
          '(https://github.com/orioncactus/pretendard), which is based on Source Han Sans, '
          'Copyright 2014-2021 Adobe (http://www.adobe.com/)')


def assemble(pkl, out, extra_empty=()):
    res = [r for p_ in pkl.split(',') for r in pickle.load(open(p_, 'rb')) if 'error' not in r]
    res = list({r['cp']: r for r in res}.values())
    font = TTFont(buildvf.ALLO)
    for tag in ('glyf', 'gvar', 'hmtx', 'HVAR', 'cmap', 'post', 'GDEF', 'GSUB', 'GPOS'):
        if tag in font: font[tag]                       # decompile with the original glyph order
    glyf = font['glyf']; gvar = font['gvar']; hmtx = font['hmtx']
    order = list(font.getGlyphOrder())
    have = set(order)
    cmap_add = {}
    names = []; advd = {}
    for r in sorted(res, key=lambda r: r['cp']):
        name = 'uni%04X' % r['cp']
        assert name not in have
        g = buildvf.glyph_from(r)
        g.recalcBounds(glyf)
        glyf[name] = g
        hmtx.metrics[name] = (r.get('adv', buildvf.ADV), g.xMin if g.numberOfContours else 0)
        advd[name] = r.get('advd') or [(dict(sup), d) for sup, d in buildvf.OPSZ]
        gvar.variations[name] = [TupleVariation(sup, d) for sup, d in r['tuples']]
        cmap_add[r['cp']] = name; names.append(name)
    for cp, adv in extra_empty:
        name = 'uni%04X' % cp
        if name in have or cp in cmap_add: continue
        g = Glyph(); g.numberOfContours = 0
        glyf[name] = g; hmtx.metrics[name] = (adv, 0)
        opsz = [(dict(sup), int(round(d * adv / buildvf.ADV))) for sup, d in buildvf.OPSZ]
        gvar.variations[name] = [TupleVariation(sup, [(0, 0), (d, 0), (0, 0), (0, 0)]) for sup, d in opsz]
        advd[name] = opsz
        cmap_add[cp] = name; names.append(name)
    font.setGlyphOrder(order + names)
    glyf.glyphOrder = order + names
    # advances: Hangul varies with optical size only, punctuation also with weight. Shared rows in HVAR.
    from fontTools.varLib import builder
    hv = font['HVAR'].table
    vs = hv.VarStore
    axes = [a.axisTag for a in font['fvar'].axes]
    def region(sup):
        sup = {k: tuple(v) for k, v in sup.items()}
        for k, r in enumerate(vs.VarRegionList.Region):
            got = {axes[i]: (a.StartCoord, a.PeakCoord, a.EndCoord) for i, a in enumerate(r.VarRegionAxis) if a.PeakCoord != 0}
            if got == sup: return k
        vs.VarRegionList.Region.append(builder.buildVarRegion(sup, axes))
        vs.VarRegionList.RegionCount = len(vs.VarRegionList.Region)
        return len(vs.VarRegionList.Region) - 1
    sig = {n: tuple(sorted((region(sup), d) for sup, d in advd[n])) for n in names}
    regs = sorted({k for s_ in sig.values() for k, _ in s_})
    rows = sorted(set(sig.values()))
    items = [[dict(s_).get(k, 0) for k in regs] for s_ in rows]
    vs.VarData.append(builder.buildVarData(regs, items, optimize=False))
    vs.VarDataCount = len(vs.VarData)
    outer = len(vs.VarData) - 1
    for n in names:
        hv.AdvWidthMap.mapping[n] = (outer << 16) | rows.index(sig[n])
    for t in font['cmap'].tables:
        if t.isUnicode():
            for cp, n in cmap_add.items():
                if cp <= 0xFFFF or t.format == 12: t.cmap[cp] = n
    os2 = font['OS/2']
    cps = set(cmap_add)
    if any(0xAC00 <= c <= 0xD7A3 for c in cps): os2.ulUnicodeRange2 |= 1 << (56 - 32)
    if any(0x3130 <= c <= 0x318F for c in cps): os2.ulUnicodeRange2 |= 1 << (52 - 32)
    if any(0x3000 <= c <= 0x303F for c in cps): os2.ulUnicodeRange2 |= 1 << (48 - 32)
    os2.ulCodePageRange1 |= 1 << 19
    adv = [a for a, _ in hmtx.metrics.values() if a > 0]
    os2.xAvgCharWidth = round(sum(adv) / len(adv))
    name = font['name']
    for rec in name.names:
        s = rec.toUnicode()
        if rec.nameID in (1, 3, 4, 16, 18, 21):
            s2 = s.replace('Allo', FAMILY)
        elif rec.nameID in (6, 20, 25):
            s2 = s.replace('Allo', FAMILY.replace(' ', ''))
        elif rec.nameID == 0:
            s2 = s + CREDIT
        else:
            continue
        if s2 != s: rec.string = s2
    font.save(out)
    return len(names)


if __name__ == '__main__':
    t = time.time()
    extra = [(0x3000, 1920), (0x3164, buildvf.ADV)] if len(sys.argv) > 3 else []
    n = assemble(sys.argv[1], sys.argv[2], extra)
    import os
    print('glyphs added', n, 'size', os.path.getsize(sys.argv[2]), 'in', round(time.time() - t), 's')
