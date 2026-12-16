"""Figures for the Allo KR article: HTML pages with the generator's own outlines (or the built font), shot at 2x.

python tools/figs.py OUTDIR [name ...]
Needs the built fonts in fonts/variable/, Playwright with Chromium, and for the audit figure build/audit.pkl
(python tools/audit.py 쌓).
"""
import sys, os, subprocess, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kr, paths

OUT = sys.argv[1]
ONLY = set(sys.argv[2:])
WORK = paths.build('figs')
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
VF = os.path.join(paths.ROOT, 'fonts', 'variable', 'AlloKRVariable')
FONT = 'file://' + VF + '.woff2'
INK = '#111'
CSS = f'''
@font-face {{ font-family: AlloKR; src: url({FONT}); font-weight: 100 900; }}
* {{ margin: 0; box-sizing: border-box; }}
body {{ background: #fff; color: {INK}; font: 400 15px/1.4 Inter, sans-serif; }}
#fig {{ display: inline-block; padding: 36px 40px; background: #fff; }}
.m {{ font: 500 13px/1 'JetBrains Mono', monospace; color: #8a8a8a; }}
svg {{ display: block; }}
'''


def shot(name, body, css=''):
    html = f'<!doctype html><html lang="ko"><meta charset="utf-8"><style>{CSS}{css}</style><body><div id="fig">{body}</div></body></html>'
    p = os.path.join(WORK, name + '.html')
    open(p, 'w').write(html)
    js = f'''const {{ chromium }} = require('playwright');
(async () => {{ const b = await chromium.launch(); const pg = await b.newPage({{ viewport: {{ width: 1400, height: 900 }}, deviceScaleFactor: 2 }});
await pg.goto('file://{p}'); await pg.evaluate(() => document.fonts.ready); await pg.waitForTimeout(200);
await (await pg.$('#fig')).screenshot({{ path: '{os.path.join(OUT, name + '.png')}' }}); await b.close(); }})();'''
    subprocess.run(['node', '-e', js], check=True)
    print('wrote', name)


def d_of(contours, step=24):
    """contours (ops) -> SVG path data, y up"""
    out = []
    for c in contours:
        if not c: continue
        pts = kr.flat_ops(c, step)
        out.append('M' + 'L'.join(f'{x:.1f} {-y:.1f}' for x, y in pts) + 'Z')
    return ''.join(out)


def ink(contours, step=24):
    """what the contours fill under the nonzero rule: a contour wound against the one around it is its counter"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    from shapely.geometry.polygon import LinearRing
    rings = [kr.flat_ops(c, step) for c in contours if c]
    P = [Polygon(r).buffer(0) for r in rings]
    ccw = [LinearRing(r).is_ccw for r in rings]
    parent = {}
    for j in range(len(rings)):
        outs = [i for i in range(len(rings)) if i != j and ccw[i] != ccw[j] and P[i].area > P[j].area and P[i].contains(P[j])]
        if outs: parent[j] = min(outs, key=lambda i: P[i].area)
    shapes = []
    for i in range(len(rings)):
        if i in parent: continue
        g = P[i]
        for j, o in parent.items():
            if o == i: g = g.difference(P[j])
        shapes.append(g)
    return unary_union(shapes)


def union_d(contours):
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    U = ink(contours)
    out = []
    for g in getattr(U, 'geoms', [U]):
        for ring in [g.exterior] + list(g.interiors):
            out.append('M' + 'L'.join(f'{x:.1f} {-y:.1f}' for x, y in list(ring.coords)[:-1]) + 'Z')
    return ''.join(out)


VB = '-140 -1720 2052 2052'        # the em box around a syllable (advance 1772, centred on x 886)


def glyph_svg(inner, size, vb=VB):
    return f'<svg width="{size}" height="{size}" viewBox="{vb}">{inner}</svg>'


def want(n):
    return not ONLY or n in ONLY


# 1. weights, set in the built font
if want('specimen'):
    rows = ''.join(f'<div class="row"><span class="m">{w}</span><p style="font-variation-settings: \'wght\' {w}, \'ROND\' 100">Allo KR 둥근 한글 가변 폰트</p></div>'
                   for w in (100, 400, 700, 900))
    shot('specimen', rows, '.row { display: flex; align-items: baseline; gap: 28px; } .row + .row { margin-top: 10px; } .m { width: 30px; } p { font: 76px/1.15 AlloKR; letter-spacing: -0.01em; white-space: nowrap; }')

# 2. stroke contours of one syllable
if want('strokes'):
    B = kr.build(ord('흙'))[(1, 0)]
    cols = ['#e5484d', '#3e63dd', '#30a46c', '#f76b15', '#8e4ec6', '#12a594', '#d6409f', '#ffc53d', '#0090ff', '#ab4aba', '#e54666', '#46a758']
    from shapely.geometry import Polygon
    cs = [c for c in B if c]
    P = [Polygon(kr.flat_ops(c, 24)).buffer(0) for c in cs]
    holes = {j: i for j in range(len(cs)) for i in range(len(cs)) if i != j and P[i].area > P[j].area and P[i].contains(P[j])}
    inner = ''
    for i, c in enumerate([c for j, c in enumerate(cs) if j not in holes]):
        k = cs.index(c); grp = [c] + [cs[j] for j, o in holes.items() if o == k]
        inner += f'<path d="{d_of(grp)}" fill="{cols[i % len(cols)]}" fill-opacity=".28" fill-rule="evenodd" stroke="{cols[i % len(cols)]}" stroke-width="5"/>'
    inner += f'<path d="{union_d(B)}" fill="none" stroke="{INK}" stroke-width="7"/>'
    shot('strokes', glyph_svg(inner, 560))

# 3. corner kinds
if want('corners'):
    ch = '갔'
    out = kr.build(ord(ch)); Gs, E = kr.LAST_E[ord(ch)]
    G = Gs[1]
    col = {'cap': '#e5484d', 'join': '#3e63dd', 'shared': '#30a46c'}
    inner = ''.join(f'<path d="{d_of([c])}" fill="none" stroke="#c8c8c8" stroke-width="4"/>' for c in out[(1, 0)] if c)
    inner += f'<path d="{union_d(out[(1, 0)])}" fill="none" stroke="{INK}" stroke-width="6"/>'
    for c in G['ink']:
        for k, a in enumerate(G['A'][c]):
            x, y = G['segs'][c][k][-1]
            if a and a[0] in col:
                inner += f'<circle cx="{x:.0f}" cy="{-y:.0f}" r="26" fill="{col[a[0]]}"/>'
            elif G['conv'][c][k] is False or a is None:
                inner += f'<circle cx="{x:.0f}" cy="{-y:.0f}" r="16" fill="#9a9a9a"/>'
    right = f'<path d="{union_d(out[(1, 2)])}" fill="{INK}" fill-rule="evenodd"/>'
    body = (f'<div style="display:flex;gap:40px;align-items:flex-end">{glyph_svg(inner, 520)}'
            f'<div>{glyph_svg(right, 520)}</div></div>'
            f'<div style="display:flex;gap:40px"><span class="m" style="width:520px;text-align:center">ROND 0</span><span class="m" style="width:520px;text-align:center">ROND 100</span></div>')
    shot('corners', body, '.m { margin-top: 12px; }')

# 4. weight x roundness grid, set in the built font
if want('rond-grid'):
    head = '<div></div>' + ''.join(f'<span class="m">ROND {r}</span>' for r in (0, 50, 100))
    cells = ''.join(f'<span class="m">wght {w}</span>' + ''.join(f'<p style="font-variation-settings: \'wght\' {w}, \'ROND\' {r}">흙</p>' for r in (0, 50, 100)) for w in (100, 400, 700, 900))
    shot('rond-grid', f'<div class="g">{head}{cells}</div>',
         '.g { display: grid; grid-template-columns: 96px repeat(3, 210px); align-items: center; justify-items: center; row-gap: 4px; } .g .m:nth-child(-n+4) { margin-bottom: 8px; } p { font: 170px/1.1 AlloKR; }')


def pair(ch, key, label_l, label_r, build_l, name, h=260, dx=0, dy=0):
    """the two versions side by side, full and zoomed on where they differ most"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    right = kr.build(ord(ch))[key]
    left = build_l()[key]
    U = ink
    D = U(left).symmetric_difference(U(right))
    big = max(getattr(D, 'geoms', [D]), key=lambda g: g.area)
    cx, cy = big.centroid.x + dx, big.centroid.y + dy
    zvb = f'{cx - h:.0f} {-cy - h:.0f} {2 * h} {2 * h}'
    cols = ''
    for g, t in ((left, label_l), (right, label_r)):
        d = union_d(g)
        full = glyph_svg(f'<path d="{d}" fill="{INK}" fill-rule="evenodd"/><rect x="{cx - h:.0f}" y="{-cy - h:.0f}" width="{2 * h}" height="{2 * h}" fill="none" stroke="#e5484d" stroke-width="12"/>', 340)
        zoom = glyph_svg(f'<path d="{d}" fill="{INK}" fill-rule="evenodd"/>', 340, zvb)
        cols += f'<div class="p">{full}<div class="z">{zoom}</div><span class="m">{t}</span></div>'
    shot(name, f'<div style="display:flex;gap:48px">{cols}</div>',
         '.p { display: flex; flex-direction: column; align-items: center; gap: 14px; } .z { background: #f2f2f2; border-radius: 8px; overflow: hidden; }')


# 5. a grazing pair parted
if want('kiss'):
    def joined():
        kr.KISS_ON = False
        try: return kr.build.__wrapped__(ord('뚫'))
        finally: kr.KISS_ON = True
    pair('뚫', (1, 2), 'joined', 'parted', joined, 'kiss')

# 6. both corners of one end matched
if want('even-ends'):
    def uneven():
        kr.EVEN = 'N'
        try: return kr.build.__wrapped__(ord('봅'))
        finally: kr.EVEN = 'A'
    pair('봅', (3, 2), 'before', 'after', uneven, 'even-ends', h=280, dx=-150, dy=-40)

# 6b. a stroke end resting on the side of another, drawn back
if want('graze'):
    def touching():
        kr.GRAZE_PASS = False
        try: return kr.build.__wrapped__(ord('쌓'))
        finally: kr.GRAZE_PASS = True
    pair('쌓', (3, 1), 'before', 'after', touching, 'graze', h=200)

# 6c. one cap about the stroke's axis on a curved end
if want('caps'):
    def corners():
        kr.TRUE_CAPS = False
        try: return kr.build.__wrapped__(ord('갔'))
        finally: kr.TRUE_CAPS = True
    pair('갔', (1, 2), 'before', 'after', corners, 'caps', h=200)

# 7. one audit flag, zoomed
if want('audit'):
    import pickle
    ch, key = '쌓', (3, 1)
    res = pickle.load(open(paths.build('audit.pkl'), 'rb'))[ord(ch)][key]
    fx, fy, _ = res[0][0]
    out = kr.build(ord(ch))[key]
    h = 200
    inner = ''.join(f'<path d="{d_of([c], 8)}" fill="none" stroke="#bdbdbd" stroke-width="3"/>' for c in out if c)
    inner += f'<path d="{union_d(out)}" fill="none" stroke="{INK}" stroke-width="4"/>'
    inner += f'<circle cx="{fx}" cy="{-fy}" r="34" fill="none" stroke="#e5484d" stroke-width="5"/>'
    full = glyph_svg(f'<path d="{union_d(out)}" fill="{INK}" fill-rule="evenodd"/><rect x="{fx - h}" y="{-fy - h}" width="{2 * h}" height="{2 * h}" fill="none" stroke="#e5484d" stroke-width="14"/>', 420, "-140 -1880 2052 2052")
    zoom = glyph_svg(inner, 560, f'{fx - h} {-fy - h} {2 * h} {2 * h}')
    shot('audit', f'<div style="display:flex;gap:48px;align-items:center">{full}<div class="z">{zoom}</div></div>',
         '.z { background: #f2f2f2; border-radius: 8px; overflow: hidden; }')

# 8. the rvrn switch across ROND, zoomed on the joint, from the built font
if want('rond-switch'):
    import uharfbuzz as hb
    import snap
    from fontTools.pens.svgPathPen import SVGPathPen
    from shapely.ops import nearest_points
    font = hb.Font(hb.Face(hb.Blob.from_file_path(VF + '.ttf')))
    WN = {400: 0.0, 700: 0.53997802734375, 900: 1.0}
    RS = [0, 10, 20, 30, 40, 50, 100]; H = 150; C = 100

    def centre(ch, w):
        B = kr.build(ord(ch)); c1, c2 = kr.PARTS_OF[ord(ch)][0]
        P, Q = snap._poly(snap._interp(B, c1, WN[w], 0)), snap._poly(snap._interp(B, c2, WN[w], 0))
        X = P.intersection(Q)
        if not X.is_empty: return X.centroid.x, X.centroid.y
        a, b = nearest_points(P, Q); return (a.x + b.x) / 2, (a.y + b.y) / 2

    def cell(ch, w, r, on, cx, cy):
        font.set_variations({'wght': w, 'ROND': r})
        buf = hb.Buffer(); buf.add_str(ch); buf.guess_segment_properties(); hb.shape(font, buf, {'rvrn': on})
        pen = SVGPathPen(None); font.draw_glyph_with_pen(buf.glyph_infos[0].codepoint, pen)
        return f'<svg width="{C}" height="{C}" viewBox="{cx - H:.0f} {-cy - H:.0f} {2 * H} {2 * H}" class="c"><path transform="scale(1 -1)" d="{pen.getCommands()}" fill="{INK}"/></svg>'
    blocks = ''
    for ch, w in (('권', 700), ('뚫', 400)):
        cx, cy = centre(ch, w)
        blocks += f'<div class="h"><span class="m">wght {w}</span><span class="m k">{ch}</span></div>'
        for on in (False, True):
            blocks += f'<div class="r"><span class="m">rvrn {"on" if on else "off"}</span>' + ''.join(cell(ch, w, r, on, cx, cy) for r in RS) + '</div>'
    axis = '<div class="r"><span class="m"></span>' + ''.join(f'<span class="m a">{r}</span>' for r in RS) + '</div>'
    shot('rond-switch', axis + blocks,
         f'.r {{ display: flex; gap: 6px; align-items: center; }} .r + .r {{ margin-top: 6px; }} .r > .m:first-child {{ width: 84px; }} .m {{ font-size: 16px; }} '
         f'.a {{ width: {C}px; text-align: center; margin-bottom: 4px; }} .c {{ background: #f2f2f2; border-radius: 6px; }} '
         f'.h {{ display: flex; gap: 10px; margin: 22px 0 10px; }} .h:first-of-type {{ margin-top: 10px; }} .k {{ font-family: AlloKR, sans-serif; color: {INK}; }}')
