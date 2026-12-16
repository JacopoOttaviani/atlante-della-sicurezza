#!/bin/bash
# Il film in apertura della home (index.html, en/index.html): il Colosseo, la stazione Termini, le scale mobili della metro.
#
# Il film di ottobre (3790c04) aveva cinque inquadrature: Colosseo, banchina della metro, corridoio, un primo piano di un
# uomo con il cappellino (sei fotogrammi) e scale mobili. Il 16 dicembre 2026 Jacopo ha chiesto «i want to see the
# colosseum, but not that man that runs»: fuori la banchina e il corridoio, dove un uomo con la maglietta nera cammina
# svelto davanti alla telecamera, e il primo piano. Il video di partenza di quel film non c'è più: Colosseo e scale
# mobili si tagliano dal film di ottobre, preso dalla storia di git, ai suoi stacchi (fotogrammi 0–79 e 240–310).
#
# Lo stesso giorno Jacopo ha chiesto un film più lungo e ha passato il servizio di Porta a Porta (Rai 1) «Stazione
# Termini: notte criminale» del 13 settembre 2024 (640×360, 25 fotogrammi al secondo, 183 s): «add some parts from this
# showing the station». Tre inquadrature dei titoli di testa, solo la stazione: l'insegna «Roma Termini» al tramonto,
# la galleria con la folla, una telecamera di sorveglianza su un palo. Fuori le inquadrature con persone in primo piano
# e quelle con l'uomo vestito di nero che parla con i soldati; l'insegna si ferma quando il ragazzo in canottiera è ancora lontano, prima che
# venga verso la telecamera; la galleria prima che una testa entri da destra. Il ritaglio 467×216 da y=46 lascia fuori il logo Rai 1 HD
# in alto a sinistra (finisce a y=43) e i titoli di coda in basso al centro (cominciano a y=263); x cambia per tenere
# l'insegna, la telecamera e il centro della folla. Il servizio è a 360 righe: il 1280 è ingrandito, e la grana e la
# sfocatura di vc.css lo coprono. Il video è della Rai.
#
# Come gli altri film: 24 fotogrammi al secondo, il servizio rallentato al 75% come il film di ottobre, 1280×592 e
# 640×296, senza audio; bianco e nero, righe e grana li mette vc.css. La locandina (hero-roma-poster.jpg) è un
# fotogramma del Colosseo e resta.
#
#   bash scripts/make_hero_roma.sh "/percorso/del/servizio di Porta a Porta.mp4"
set -euo pipefail
TERMINI="${1:?il servizio di Porta a Porta}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/video"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

git -C "$ROOT" show 3790c04:video/hero-roma-1280.mp4 >"$TMP/ottobre.mp4"

# un'inquadratura di Termini: inizio (s), fine (s), x del ritaglio
shot() {
  echo "[1:v]trim=start=$1:end=$2,setpts=PTS-STARTPTS,crop=467:216:$3:46,scale=1280:592:flags=lanczos,setsar=1,setpts=PTS/0.75,fps=24"
}
GRAPH="[0:v]split=2[o1][o2];
[o1]trim=start_frame=0:end_frame=80,setpts=PTS-STARTPTS,setsar=1[colosseo];
$(shot 2.25 3.45 0)[insegna];
$(shot 8.36 9.56 86)[galleria];
$(shot 4.85 6.4 100)[telecamera];
[o2]trim=start_frame=240:end_frame=311,setpts=PTS-STARTPTS,setsar=1[scale];
[colosseo][insegna][galleria][telecamera][scale]concat=n=5:v=1:a=0,format=yuv420p,split=2[a][b];
[b]scale=640:296:flags=lanczos[b640]"

# crf più bassi del 27/28 di ottobre: Colosseo e scale mobili sono già compressi una volta
ffmpeg -v error -y -i "$TMP/ottobre.mp4" -i "$TERMINI" -filter_complex "$GRAPH" \
  -map "[a]" -an -r 24 -c:v libx264 -profile:v high -preset slow -crf 23 -g 48 -movflags +faststart "$OUT/hero-roma-1280.mp4" \
  -map "[b640]" -an -r 24 -c:v libx264 -profile:v high -preset slow -crf 25 -g 48 -movflags +faststart "$OUT/hero-roma-640.mp4"
ls -la "$OUT"/hero-roma-*
