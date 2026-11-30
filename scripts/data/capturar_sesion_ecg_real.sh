#!/usr/bin/env bash
set -euo pipefail

if [ ! -f "ml/src/data/capture_mqtt_session.py" ]; then
  echo "Error: ejecuta este script desde la raíz del repositorio."
  exit 1
fi

if [ -f ".env" ]; then
  set -a
  source .env
  set +a
fi

SUBJECT_ID="${1:-}"
DURATION="${2:-30}"

if [ -z "$SUBJECT_ID" ]; then
  read -rp "Subject ID anonimizado, por ejemplo subject_001: " SUBJECT_ID
fi

if [ -z "${MQTT_HOST:-}" ]; then
  read -rp "IP/hostname del broker MQTT: " MQTT_HOST
fi

MQTT_USER="${MQTT_USER:-ecg_device}"
MQTT_TOPIC="${MQTT_TOPIC:-ecg/devices/ecg_001/samples}"
MQTT_CAFILE="${MQTT_CAFILE:-$HOME/mqtt-certs/ca.crt}"

if [ -z "${MQTT_PASSWORD:-}" ]; then
  read -srp "Contraseña MQTT: " MQTT_PASSWORD
  echo
  export MQTT_PASSWORD
fi

if [ -d ".venv" ]; then
  source .venv/bin/activate
fi

python ml/src/data/capture_mqtt_session.py \
  --subject-id "$SUBJECT_ID" \
  --duration "$DURATION" \
  --host "$MQTT_HOST" \
  --username "$MQTT_USER" \
  --topic "$MQTT_TOPIC" \
  --cafile "$MQTT_CAFILE"
