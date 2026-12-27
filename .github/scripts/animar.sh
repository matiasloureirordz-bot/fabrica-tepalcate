#!/usr/bin/env bash
# Corre el motor de IA en Modal. Uso: animar.sh ia/pedido.json
# Este repositorio es público y Modal imprime el nombre de la cuenta: solo se enseñan los renglones de la fábrica.
set -o pipefail
pegado="${MODAL_TOKEN_ID:-} ${MODAL_TOKEN_SECRET:-}"
# saca cada llave por su forma, aunque se haya pegado el comando completo de Modal en un solo secreto
sacar() { grep -oP "(?<![A-Za-z0-9_-])$1[A-Za-z0-9_-]{17,}" <<<"$pegado" | head -1 || true; }
MODAL_TOKEN_ID=$(sacar 'ak-')
MODAL_TOKEN_SECRET=$(sacar 'as-')
export MODAL_TOKEN_ID MODAL_TOKEN_SECRET
if [ -z "$MODAL_TOKEN_ID" ] || [ -z "$MODAL_TOKEN_SECRET" ]; then
  echo "[IA] falta la llave de Modal: todo lo dibuja Blender"
  exit 0
fi
echo "::add-mask::$MODAL_TOKEN_ID"
echo "::add-mask::$MODAL_TOKEN_SECRET"
PYTHONUNBUFFERED=1 modal run -q fabrica/ltx_modal.py --pedido "$1" 2>&1 | grep --line-buffered -E '^(\[IA\]|  \[modelo\])'
codigo=${PIPESTATUS[0]}
if [ "$codigo" -ne 0 ]; then echo "[IA] Modal terminó con error $codigo: lo que falte lo dibuja Blender"; fi
exit 0
