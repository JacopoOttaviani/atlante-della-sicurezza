#!/bin/bash
# Il film in apertura di «L'Italia in Europa» (europa/, en/europa/): cinque inquadrature della S-Bahn di Berlino,
# tagliate dal video «[4K] Berlin S-Bahn | All the Lines» che Jacopo ha passato il 13 dicembre 2026 (un video di
# YouTube di un altro autore: prima di pubblicare servono il permesso o la licenza, e forse un credito).
# Come il film di Roma della home: a colori, 24 fotogrammi al
# secondo, rallentate al 75%, 1280×592 e 640×296, senza audio. Bianco e nero, verde, righe e grana li mette vc.css.
# Gli stacchi sono netti, come una regia che passa da una telecamera all'altra; il film ricomincia da solo (loop).
# Ogni inquadratura è scelta fuori dai cartelli colorati delle linee (S1, S3…) che il video sovrappone in basso a
# sinistra; il ritaglio verticale (y) tiene la parte che conta.
#
#   bash scripts/make_hero_berlino.sh "/percorso/del/video.mp4"
set -euo pipefail
SRC="${1:?il video di partenza}"
OUT="$(cd "$(dirname "$0")/.." && pwd)/video"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# inizio (s) · durata (s) · y del ritaglio 1280×592 dentro il 1280×720
SHOTS=(
  "262.5 2.6 128"   # Alexanderplatz: la folla in strada, il treno sul viadotto
  "42.5  2.6 64"    # una stazione sotterranea, piastrelle verdi: il treno arriva dal tunnel
  "598.5 2.6 0"     # Hauptbahnhof: la volta di vetro, la folla sul binario, il treno che entra
  "858.5 2.6 64"    # una stazione sotto una volta di vetro: la S-Bahn esce piano, accanto un ICE
  "270.0 2.6 0"     # Alexanderplatz: il treno sul viadotto sotto la torre della televisione
)

i=0
for s in "${SHOTS[@]}"; do
  read -r ss t y <<<"$s"
  ffmpeg -v error -y -ss "$ss" -t "$t" -i "$SRC" -an \
    -vf "crop=1280:592:0:$y,setpts=(PTS-STARTPTS)/0.75,fps=24,format=yuv420p" \
    -c:v libx264 -preset slow -crf 14 "$TMP/s$i.mp4"
  echo "file 's$i.mp4'" >>"$TMP/list.txt"
  i=$((i + 1))
done
ffmpeg -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$TMP/all.mp4"

enc() {  # larghezza, crf
  ffmpeg -v error -y -i "$TMP/all.mp4" -an -vf "scale=$1:-2:flags=lanczos" \
    -c:v libx264 -profile:v high -preset slow -crf "$2" -pix_fmt yuv420p -g 48 -movflags +faststart \
    "$OUT/hero-berlino-$1.mp4"
}
enc 1280 27
enc 640 28
# la locandina: il primo fotogramma utile di Alexanderplatz (si vede finché il film non parte, e con il movimento ridotto)
ffmpeg -v error -y -ss 1.2 -i "$OUT/hero-berlino-1280.mp4" -frames:v 1 -q:v 4 "$OUT/hero-berlino-poster.jpg"
ls -la "$OUT"/hero-berlino-*
