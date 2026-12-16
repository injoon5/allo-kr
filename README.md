# Allo KR

[Allo](https://github.com/joshpuckett/allo) with Hangul: all 11,172 syllables, the 51 compatibility jamo and Korean punctuation, in one variable font with Allo's axes.

| Axis | Range | Hangul |
| --- | --- | --- |
| `wght` | 100–900 | Close to the Latin stem through 700; 900 is Pretendard Black, lighter than Latin Black so dense syllables stay open |
| `ROND` | 0–100 | Allo's terminal and corner rounding on every stroke; inner corners stay sharp. Strokes that only graze part where rounding leaves a clear gap; where they would pinch on the way, `rvrn` shows them joined |
| `opsz` | 9–32 | Spacing only |

## Fonts

`fonts/variable/`

- `AlloKRVariable.ttf`, `.otf`, `.woff2`: full set
- `AlloKRVariable-KSX1001.ttf`, `.otf`, `.woff2`: Latin plus the 2,350 KS X 1001 syllables

The `.otf` files are CFF2 with the Hangul kept as cubic curves; the `.ttf` files are TrueType.

```css
@font-face {
  font-family: "Allo KR";
  src: url("AlloKRVariable.woff2") format("woff2");
  font-weight: 100 900;
}
```

## Build

The Hangul is generated from Pretendard's stroke sources and fitted to Allo's metrics, weights and rounding by `tools/`.

```sh
git clone --depth 1 https://github.com/joshpuckett/allo refs/allo
git clone --depth 1 https://github.com/orioncactus/pretendard refs/pretendard
pip install -r requirements.txt
./build.sh
```

`tools/cubic.py` and `tools/otf.py` build the CFF2 font: Hangul from the cubic masters, the Latin converted from the TrueType outlines. `tools/snap.py` measures, per glyph, the axis range in which parted strokes would pinch; `tools/assemble.py` turns it into the `rvrn` feature variations. `tools/audit.py` checks the rounded outlines of every syllable for sharp corners, notches and near-gaps; `tools/verify.py` checks outlines per master; `tools/checkvf.py` compares the built font against the generator; `tools/proof.py` renders proofs; `tools/figs.py` renders the figures of the write-up.

`review/` is a small site for reviewing glyphs in slides and flagging problems for an agent; see its README. Known problems are in [ISSUES.md](ISSUES.md), and what we learned is in [docs/LEARNINGS.md](docs/LEARNINGS.md).

## License

SIL Open Font License 1.1, see `OFL.txt`. Latin from Allo and Inter; Hangul derived from Pretendard, which is based on Source Han Sans.
