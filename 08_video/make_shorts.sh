#!/usr/bin/env bash
# make_shorts.sh — recorta el video final en shorts verticales 9:16 (1080x1920)
# con fondo desenfocado (NO recorta el contenido: ideal para animaciones y demo).
# Sin IA, sin Docker, sin API keys. Solo FFmpeg.
#
#   Uso:   bash make_shorts.sh VIDEO_FINAL.mp4
#   Salida: ./shorts_out/01_*.mp4, 02_*.mp4, 03_*.mp4
#
# Edita el array SEGMENTS con TUS momentos: "inicio|duracion|nombre"
# (inicio en HH:MM:SS o segundos; duracion en segundos).

set -euo pipefail

IN="${1:-}"
[ -z "$IN" ] && { echo "Uso: bash make_shorts.sh <video_final.mp4>"; exit 1; }
[ -f "$IN" ] || { echo "No existe el archivo: $IN"; exit 1; }

OUTDIR="shorts_out"
mkdir -p "$OUTDIR"

# ── TUS MOMENTOS VIRALES (ajusta los timestamps al video final montado) ──────
SEGMENTS=(
  "00:05:52|40|01_speedrace_14000x"   # el golpe "14,104× más rápido"
  "00:07:40|45|02_demo_n2048"         # demo N=2048 resuelto en el navegador
  "00:00:00|30|03_hook"               # el hook inicial del tablero
)

# Fondo 9:16 desenfocado + video original centrado a ancho completo.
VF='[0:v]split=2[bg][fg];[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=20[bgb];[fg]scale=1080:-2[fgs];[bgb][fgs]overlay=(W-w)/2:(H-h)/2,setsar=1'

for seg in "${SEGMENTS[@]}"; do
  IFS='|' read -r start dur name <<< "$seg"
  out="$OUTDIR/${name}.mp4"
  echo ">> $out   (desde $start, ${dur}s)"
  ffmpeg -y -ss "$start" -t "$dur" -i "$IN" \
    -filter_complex "$VF" \
    -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p \
    -c:a aac -b:a 160k -movflags +faststart \
    "$out" </dev/null
done

echo ""
echo "Listo. Shorts 9:16 en: $OUTDIR/"
echo "Siguiente: subtítulos (auto-caption en CapCut) y subir a TikTok/Reels/X."
