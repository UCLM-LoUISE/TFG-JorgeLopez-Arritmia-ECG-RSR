#!/usr/bin/env bash
set -euo pipefail

DATA_ROOT="ml/data/real"

SUBJECT_ID="${1:-}"
SESSION_ID="${2:-}"

if [ ! -d "$DATA_ROOT" ]; then
  echo "Error: no existe $DATA_ROOT"
  echo "Ejecuta este script desde la raíz del repositorio."
  exit 1
fi

if [ -z "$SUBJECT_ID" ]; then
  echo "Uso:"
  echo "  $0 subject_001 session_001"
  echo "  $0 subject_001 --all"
  exit 1
fi

if [[ ! "$SUBJECT_ID" =~ ^[a-zA-Z0-9_-]+$ ]]; then
  echo "Error: subject_id no válido: $SUBJECT_ID"
  exit 1
fi

if [ -z "$SESSION_ID" ]; then
  echo "Error: debes indicar una sesión o --all"
  echo "Ejemplo:"
  echo "  $0 subject_001 session_001"
  echo "  $0 subject_001 --all"
  exit 1
fi

if [ "$SESSION_ID" = "--all" ]; then
  echo "Se eliminarán TODOS los datos del sujeto: $SUBJECT_ID"
  echo
  echo "Rutas afectadas:"
  echo "  $DATA_ROOT/raw/$SUBJECT_ID"
  echo "  $DATA_ROOT/processed/$SUBJECT_ID"
  echo "  $DATA_ROOT/metadata/$SUBJECT_ID"
  echo

  read -rp "Escribe ELIMINAR para confirmar: " CONFIRMATION

  if [ "$CONFIRMATION" != "ELIMINAR" ]; then
    echo "Operación cancelada."
    exit 0
  fi

  rm -rf "$DATA_ROOT/raw/$SUBJECT_ID"
  rm -rf "$DATA_ROOT/processed/$SUBJECT_ID"
  rm -rf "$DATA_ROOT/metadata/$SUBJECT_ID"

  echo "Datos del sujeto $SUBJECT_ID eliminados correctamente."
  exit 0
fi

if [[ ! "$SESSION_ID" =~ ^[a-zA-Z0-9_-]+$ ]]; then
  echo "Error: session_id no válido: $SESSION_ID"
  exit 1
fi

RAW_PATH="$DATA_ROOT/raw/$SUBJECT_ID/$SESSION_ID"
PROCESSED_PATH="$DATA_ROOT/processed/$SUBJECT_ID/$SESSION_ID"
METADATA_PATH="$DATA_ROOT/metadata/$SUBJECT_ID/$SESSION_ID.json"

echo "Se eliminará la sesión:"
echo "  subject_id: $SUBJECT_ID"
echo "  session_id: $SESSION_ID"
echo
echo "Rutas afectadas:"
echo "  $RAW_PATH"
echo "  $PROCESSED_PATH"
echo "  $METADATA_PATH"
echo

read -rp "Escribe ELIMINAR para confirmar: " CONFIRMATION

if [ "$CONFIRMATION" != "ELIMINAR" ]; then
  echo "Operación cancelada."
  exit 0
fi

rm -rf "$RAW_PATH"
rm -rf "$PROCESSED_PATH"
rm -f "$METADATA_PATH"

# Limpieza de carpetas vacías del sujeto, si ya no quedan sesiones.
rmdir "$DATA_ROOT/raw/$SUBJECT_ID" 2>/dev/null || true
rmdir "$DATA_ROOT/processed/$SUBJECT_ID" 2>/dev/null || true
rmdir "$DATA_ROOT/metadata/$SUBJECT_ID" 2>/dev/null || true

echo "Sesión $SUBJECT_ID/$SESSION_ID eliminada correctamente."
