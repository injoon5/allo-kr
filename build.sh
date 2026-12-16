#!/usr/bin/env bash
# Builds fonts/variable/ from the references in refs/ (see README).
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
mkdir -p build fonts/variable
$PY tools/ref_load.py
$PY tools/punct.py refs/pretendard/packages/pretendard/dist/public/variable/PretendardVariable.ttf build/ref_punct.pkl
$PY tools/buildvf.py all
$PY tools/buildvf.py punct
$PY tools/assemble.py build/vf_all.pkl,build/vf_punct.pkl fonts/variable/AlloKRVariable.ttf extra
$PY tools/subset.py fonts/variable/AlloKRVariable.ttf build/ks.txt
$PY tools/cubic.py build/vf_all.pkl,build/vf_punct.pkl build/cubic.pkl
$PY tools/otf.py fonts/variable/AlloKRVariable.ttf fonts/variable/AlloKRVariable.otf build/cubic.pkl
pyftsubset fonts/variable/AlloKRVariable.ttf --unicodes-file=build/ks.txt --layout-features='*' --glyph-names \
  --notdef-outline --name-IDs='*' --name-languages='*' --no-prune-unicode-ranges \
  --output-file=fonts/variable/AlloKRVariable-KSX1001.ttf
pyftsubset fonts/variable/AlloKRVariable.otf --unicodes-file=build/ks.txt --layout-features='*' --glyph-names \
  --notdef-outline --name-IDs='*' --name-languages='*' --no-prune-unicode-ranges \
  --output-file=fonts/variable/AlloKRVariable-KSX1001.otf
for f in fonts/variable/AlloKRVariable fonts/variable/AlloKRVariable-KSX1001; do
  fonttools ttLib.woff2 compress -o "$f.woff2" "$f.ttf"
done
