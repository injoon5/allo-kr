"""Write the unicodes of the KS X 1001 subset: everything in the font except the Hangul syllables outside KS X 1001."""
import sys
from fontTools.ttLib import TTFont

ks = set()
for a in range(0xB0, 0xC9):
    for b in range(0xA1, 0xFF):
        try: ks.add(ord(bytes([a, b]).decode('euc_kr')))
        except UnicodeDecodeError: pass
cm = TTFont(sys.argv[1]).getBestCmap()
keep = sorted(c for c in cm if not (0xAC00 <= c <= 0xD7A3) or c in ks)
open(sys.argv[2], 'w').write(','.join('%04X' % c for c in keep))
