# Learnings

This file records what we learned while we made the Hangul for Allo KR. The text follows ASD-STE100 Simplified Technical English.

## 1. Sources

1. Use the Pretendard stroke sources. Each stroke is a separate contour that overlaps the other strokes. Thus, you can round each stroke on its own.
2. Do not use Interop as the outline source. It has good shapes, but it has no variable masters.
3. Use Pretendard Black as the 900 master. Pretendard Black is lighter than Allo Black. This keeps dense syllables open.
4. Match the Hangul stem to the Latin stem from 100 to 700. The Pretendard weights do not match the Latin weights directly.

## 2. Rounding rules

1. Round the terminal corners and the outer corners of each stroke.
2. Do not round the inner corners. Allo does not round them. Rounded inner corners also make the counters (for example, in ㅁ) look soft.
3. Do not add fillets or blends where two strokes meet. The border between two strokes must stay visible.
4. Limit the rounding radius at heavy weights. A large radius on a thick stroke changes the shape of the jamo.
5. Give the two corners of one stroke end the same visible radius. A slanted end has two different angles, so calculate the radius from the width across the stroke.
6. Round a stroke end on a curved stroke as one cap. Calculate the cap from a true cross-section of the stroke. Do not calculate the cap from the tangent at the tip. The tip tangent is not the visible direction of the stroke.
7. Calculate the Bezier handles of a cap from the actual trimmed points and tangents. A calculated point can be 1 to 2 units away from the trimmed point. If you use the calculated point, the curve gets a small kink.

## 3. Strokes that touch

1. Round both strokes first. Then measure the gap between them. The gap before rounding is not the gap that the reader sees.
2. Keep two strokes separate if the gap after rounding is clear. The current limit is the larger of 10 units and 0.06 of the stem width.
3. Join two strokes only if they look wrong when they are separate. A join changes the impression of the syllable.
4. Do not change the shape of a stroke to join it. Each joined stroke must keep its rounding.
5. Use the `rvrn` feature for a join. Apply the joined glyph only in the axis range where the separate strokes pinch.
6. Do not shorten a stroke by more than 8% of its width. The reader does not see a change of this size. Do not shorten ㄴ in 원 or similar syllables.
7. If a stroke end touches the side of another stroke at a point, move the end back. Move both corners of the end by the same distance.

## 4. Interpolation

1. Examine the font between the masters, not only at the masters. Two clean masters can make a pinch between them. (Example: 원 at wght 550, ROND 50.)
2. Make sure that all masters of a glyph have the same contours, points and start points. If not, the variable font will not compile, or the outline will twist.
3. Calculate the `rvrn` ranges with the `avar` mapping. In this font, wght 700 is 0.53997802734375 in normalized coordinates.

## 5. Checks

1. Look at the outlines, not only at the filled glyphs. A filled glyph hides overlaps, small notches and near-gaps.
2. Look at the glyph near the problem, at a large size. Small proofs do not show a 2-unit gap.
3. Render the built font with HarfBuzz and apply `rvrn`. The generator outlines and the built font can be different.
4. Compare the built font with the generator at many axis positions. Record the maximum and the 95th percentile of the difference.
5. Run the automatic scans on all 11,172 syllables. Then examine the flagged syllables yourself. Some flags are false: a third stroke can cover the contact.
6. When you fix one class of problem, scan all syllables again. A fix for one problem can cause a different problem.

## 6. Tools and build

1. `build()` in `tools/kr.py` keeps a cache. If you change a global setting, use `build.__wrapped__` to get a new result.
2. A full build takes approximately 16 minutes. Test a change on a small set of syllables first.
3. Run Python with `-I` if it reads files from a downloaded repository. Keep your scripts in a different folder.
4. The `harfbuzzjs` package cannot read WOFF2. Give the review site the TTF files.
5. Rebuild all pickles after a change to the generator. The punctuation pickle was old once, and the TTF had old punctuation.

## 6a. OTF (CFF2)

1. Build the Hangul for the OTF from the cubic masters. Do not convert it from the TTF. cu2qu splits each cubic into many quadratic curves. A conversion back keeps all those curves, and the CFF2 table becomes more than twice as large (110 MB, not 48 MB).
2. A CFF2 blend has one delta for each region of the glyph, also when the delta is zero. Thus, a glyph with many regions is large.
3. Get the Latin from the Allo TTF. Each run of off-curve points between two on-curve points is one cubic that cu2qu split. cu2qu is linear, so you can calculate the cubic again with least squares. If the result is more than 2.5 units from a run, keep the quadratic pieces of that run.
4. Reverse the contour direction for CFF. TrueType uses clockwise outer contours. CFF uses counter-clockwise outer contours.
5. Give the opsz spacing shift to the cubic glyphs too. Without it, the outlines do not move with optical size.
6. Compare the OTF with the TTF in FreeType at many axis positions. Then compare the two fonts with the generator. Use fine flattening: coarse flattening adds more error than the font has.

## 7. Review site

1. Show a small number of glyphs on each slide. Four glyphs give a good balance between speed and detail.
2. Select more glyphs at heavy weights and at the ends of the axes. Most problems occur there.
3. Record each flag with the character, the axis values and the point in font units. An agent can then find the problem again.
4. Export the flags as a Markdown table. An agent can read it, and a person can read it.
5. The artifact host does not accept file paths that start with `_`. Set the SvelteKit `appDir` to `app`.
6. `vite preview` keeps a list of files. Stop it and start it again after each build.

## 8. Errors that we must not make again

1. Do not round the inner corners.
2. Do not join strokes only because they are near each other.
3. Do not shorten strokes to make a gap.
4. Do not make one side of a stroke end round and the other side sharp.
5. Do not publish a figure before you examine it at full size. Make sure that the counters are not filled.
