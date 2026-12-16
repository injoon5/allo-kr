# Open issues

Locations are `wght, ROND` unless noted.

## Font

### Stroke points on a flat side
- 쏙 at 550, 0 and 700, 50: the ㅆ point touches the ㅗ stem.
- 쐷 has the same contact.
- Separating them needs a draw-back over the 8% limit.
- Options: allow more for this pair, or join with rvrn.

### Pinch between weight masters
- 원 at 550, 50: the ㅜ stem and ㄴ pinch between masters.
- Both masters are clean, so the pinch comes from interpolation.
- It is inherent to the source geometry and isn't fixed.

### Side-by-side tangents at full roundness
- 잿 and 죲 at 100 ROND: two stroke sides run side by side and touch.
- The draw-back pass handles only stroke ends.

### Near-touch without a join
- 자 at 900, 25: the ㅈ and ㅏ almost touch.
- The source overlap is under the solid threshold (0.02t²), so there is no rvrn join band.
- Options: lower the threshold for this case, or add a band.

### Remaining pinch flags
- 2714 syllables are still flagged at rounded masters (3173 before the draw-back pass).
- Some are false positives where a third stroke covers the contact; those runs came before the scan skipped covered contacts.
- Rescan to get the real count.

### Black at full roundness
- Curved ends at Black 100 ROND keep the separate corner rounding, because the cap would make the left side flat.

## Review tool (`review/`)
- Outline view draws implied on-curve points as on-curve.
- Pins can't be dragged.
- No dark theme.
- After a digit flag, the note field has focus: press Enter before →.
