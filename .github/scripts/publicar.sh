#!/usr/bin/env bash
# Sube el video a Entregas (Releases) y guarda el informe en historial/.
set -e
nombre=$(basename "$1")
etiqueta="video-$nombre-$GITHUB_RUN_NUMBER"
archivos=$(ls salida/$nombre/{video.mp4,portada.jpg,publicacion.txt,guion.json,voz.flac,tiempos.json} 2>/dev/null || true)
if ls ia/*.mp4 >/dev/null 2>&1; then              # los clips de IA, para poder rehacer el video sin volver a pagarlos
  (cd ia && zip -q0 ../clips-ia.zip ia.json *.mp4) && archivos="$archivos clips-ia.zip"
fi
gh release create "$etiqueta" $archivos --title "$nombre" --notes-file "salida/$nombre/informe.md"
git config user.name "fabrica"
git config user.email "fabrica@users.noreply.github.com"
git add historial
git commit -q -m "Historial: $nombre" && git pull -q --rebase && git push -q || true
