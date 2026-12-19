#!/bin/sh
# Rebuild the README graphics. Downloads the three OFL fonts once, makes fixed-weight copies, draws the SVGs.
set -e
cd "$(dirname "$0")"
pip install --quiet fonttools uharfbuzz
mkdir -p fonts && cd fonts
base=https://raw.githubusercontent.com/google/fonts/main/ofl
[ -f IT900.ttf ] || {
  curl -sfL "$base/intertight/InterTight%5Bwght%5D.ttf" -o InterTight.ttf
  curl -sfL "$base/caveat/Caveat%5Bwght%5D.ttf" -o Caveat.ttf
  curl -sfL "$base/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf" -o JetBrainsMono.ttf
  python3 -c "
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
for k,f,w in [('IT900','InterTight',900),('IT800','InterTight',800),('IT600','InterTight',600),('IT500','InterTight',500),('CAV700','Caveat',700),('JBM600','JetBrainsMono',600)]:
    instancer.instantiateVariableFont(TTFont(f+'.ttf'),{'wght':w}).save(k+'.ttf')
"
}
cd .. && python3 make_assets.py
