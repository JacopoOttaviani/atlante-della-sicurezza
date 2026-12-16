#!/bin/bash
# Il film in apertura della home (index.html, en/index.html): il Colosseo, poi le scale mobili della metro.
# Il film di ottobre (3790c04) aveva cinque inquadrature: Colosseo, banchina della metro, corridoio, un primo piano di
# un uomo con il cappellino (sei fotogrammi) e scale mobili. Il 16 dicembre 2026 Jacopo ha chiesto «i want to see the
# colosseum, but not that man that runs»: fuori la banchina e il corridoio, dove l'uomo con la maglietta nera cammina
# svelto davanti alla telecamera, e il primo piano. Il video di partenza non c'è più: si taglia il film di ottobre,
# preso dalla storia di git, ai suoi stacchi (fotogrammi 0–79 il Colosseo, 240–310 le scale mobili).
# Come prima: 24 fotogrammi al secondo, 1280×592 e 640×296, senza audio; bianco e nero, righe e grana li mette vc.css.
# La locandina (hero-roma-poster.jpg) è già un fotogramma del Colosseo e resta.
#
#   bash scripts/make_hero_roma.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/video"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

git -C "$ROOT" show 3790c04:video/hero-roma-1280.mp4 >"$TMP/ottobre.mp4"

enc() {  # larghezza, crf (più bassi del 27/28 di ottobre: si ricomprime un film già compresso)
  ffmpeg -v error -y -i "$TMP/ottobre.mp4" -an \
    -vf "select='lt(n,80)+between(n,240,310)',setpts=N/24/TB,scale=$1:-2:flags=lanczos,format=yuv420p" \
    -r 24 -c:v libx264 -profile:v high -preset slow -crf "$2" -g 48 -movflags +faststart \
    "$OUT/hero-roma-$1.mp4"
}
enc 1280 23
enc 640 25
ls -la "$OUT"/hero-roma-*
