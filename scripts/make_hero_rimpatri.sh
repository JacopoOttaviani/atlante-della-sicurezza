#!/bin/bash
# Il film in apertura di «Approfondimenti» (approfondimenti/, en/approfondimenti/): cinque inquadrature di un rimpatrio in
# aeroporto, tagliate dal servizio LaPresse «Contrasto all'immigrazione irregolare, rimpatriati 18 stranieri» che Jacopo
# ha passato il 14 dicembre 2026 (854×480, 25 fotogrammi al secondo, 69 s). Il servizio non dice in quale aeroporto:
# sulla scritta della telecamera c'è solo «Aeroporto». Il video è di LaPresse, e la pagina lo dice sotto il sommario.
# Come i film di Roma e di Berlino: a colori, 24 fotogrammi al secondo, rallentate al 75%, 1280×592 e 640×296, senza
# audio; bianco e nero, verde, righe e grana li mette vc.css. Il servizio è a 480 righe: il 1280 è ingrandito, e la
# grana e la sfocatura del filtro lo coprono.
# Solo riprese da dietro, senza volti riconoscibili (le persone rimpatriate hanno già il volto coperto nel servizio):
# fuori le inquadrature con gli agenti di fronte alla telecamera. Ogni inquadratura sta dentro uno stacco del servizio.
# Il ritaglio parte da y=64 e lascia fuori la scritta LaPresse in alto a destra; il credito è nel testo della pagina.
#
#   bash scripts/make_hero_rimpatri.sh "/percorso/del/video.mp4"
set -euo pipefail
SRC="${1:?il video di partenza}"
OUT="$(cd "$(dirname "$0")/.." && pwd)/video"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# inizio (s) · durata (s) · y del ritaglio 852×394 dentro l'854×480
SHOTS=(
  "15.4 2.6 64"   # il varco D17: la scritta POLIZIA sulla schiena di un agente, accanto una persona col cappuccio
  "18.9 2.6 64"   # un corridoio bianco: due agenti e una persona tra loro, di spalle, verso la porta
  "31.0 2.6 64"   # sulla pista: una pettorina gialla «ESCORT» e un agente vanno verso il bus 110
  "36.2 2.6 64"   # il bus sulla pista, gli agenti in fila, il gruppo che sale
  "47.9 2.6 64"   # la scaletta dell'aereo: pettorina gialla, camicia a quadri e POLIZIA salgono insieme
)

i=0
for s in "${SHOTS[@]}"; do
  read -r ss t y <<<"$s"
  ffmpeg -v error -y -ss "$ss" -t "$t" -i "$SRC" -an \
    -vf "crop=852:394:1:$y,setpts=(PTS-STARTPTS)/0.75,fps=24,format=yuv420p" \
    -c:v libx264 -preset slow -crf 14 "$TMP/s$i.mp4"
  echo "file 's$i.mp4'" >>"$TMP/list.txt"
  i=$((i + 1))
done
ffmpeg -v error -y -f concat -safe 0 -i "$TMP/list.txt" -c copy "$TMP/all.mp4"

enc() {  # larghezza, altezza, crf
  ffmpeg -v error -y -i "$TMP/all.mp4" -an -vf "scale=$1:$2:flags=lanczos" \
    -c:v libx264 -profile:v high -preset slow -crf "$3" -pix_fmt yuv420p -g 48 -movflags +faststart \
    "$OUT/hero-rimpatri-$1.mp4"
}
enc 1280 592 26
enc 640 296 28
# la locandina: il varco D17, la scritta POLIZIA (si vede finché il film non parte, e con il movimento ridotto)
ffmpeg -v error -y -ss 1.0 -i "$OUT/hero-rimpatri-1280.mp4" -frames:v 1 -q:v 4 "$OUT/hero-rimpatri-poster.jpg"
ls -la "$OUT"/hero-rimpatri-*
