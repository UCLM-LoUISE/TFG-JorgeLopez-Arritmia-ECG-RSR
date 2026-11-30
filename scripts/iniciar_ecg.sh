#!/usr/bin/env bash
# Arranque local: TLS, firmware USB opcional, backend listo y frontend.
set -Eeuo pipefail

REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

usage() {
  cat <<'EOF'
Uso: ./scripts/iniciar_ecg.sh [--sin-tls] [--sin-firmware] [--sin-ajuste-wifi] [--puerto DISPOSITIVO] [--check]

  Sin opciones  Actualiza TLS/IP, ofrece cargar firmware por USB y arranca la web.
  --sin-tls     Conserva los certificados y arranca los dos servicios.
  --sin-firmware No busca ni carga un dispositivo USB. Permite usar Replay.
  --sin-ajuste-wifi Conserva el ahorro energético de la interfaz Wi-Fi.
  --puerto      Selecciona el puerto USB para cargar el firmware, p. ej. /dev/ttyUSB0.
  --check       Sólo comprueba requisitos y puertos; no arranca ni actualiza TLS.
  -h, --help    Muestra esta ayuda.

Ctrl+C cierra únicamente los procesos creados por este lanzador.
Para Replay sin MQTT: ECG_MQTT_DISABLED=true ./scripts/iniciar_ecg.sh --sin-tls --sin-firmware
La carga requiere USB y confirmar que los electrodos están desconectados.
Sin dispositivo o si se omite/falla la carga, la web sigue disponible para Replay.
Con MQTT se intenta desactivar temporalmente el ahorro Wi-Fi para evitar retrasos.
EOF
}

die() { printf 'Error: %s\n' "$*" >&2; exit 1; }
skip_tls=false
check_only=false
skip_firmware=false
skip_wifi=false
upload_port=''
while (( $# )); do
  case "$1" in
    --sin-tls) skip_tls=true ;;
    --sin-firmware) skip_firmware=true ;;
    --sin-ajuste-wifi) skip_wifi=true ;;
    --puerto)
      [[ $# -ge 2 && -n "$2" && "$2" != --* ]] || die "--puerto requiere una ruta, por ejemplo /dev/ttyUSB0."
      upload_port=$2
      shift
      ;;
    --check) check_only=true ;;
    -h|--help) usage; exit 0 ;;
    *) die "Opción desconocida: $1. Consulta --help." ;;
  esac
  shift
done
if "$skip_firmware" && [[ -n "$upload_port" ]]; then
  die "--puerto no se puede combinar con --sin-firmware."
fi

for tool in node npm python3 curl setsid flock; do
  command -v "$tool" >/dev/null || die "Falta $tool en PATH."
done

# Sólo se resuelven dependencias y configuración HTTP. No se importa el servidor
# ni se carga ningún modelo. dotenv conserva la precedencia del entorno existente.
server_config=$(node <<'NODE'
const path = require('node:path');
const { createRequire } = require('node:module');
try {
  const [major, minor] = process.versions.node.split('.').map(Number);
  if (!((major === 20 && minor >= 19) || (major === 22 && minor >= 12) || major > 22)) {
    throw new Error('Vite requiere Node ^20.19.0 || >=22.12.0. Actualiza Node antes de iniciar.');
  }
  for (const dir of ['backend', 'frontend']) {
    const req = createRequire(path.resolve(dir, 'package.json'));
    const pkg = req('./package.json');
    for (const dependency of Object.keys({ ...pkg.dependencies, ...(dir === 'frontend' ? pkg.devDependencies : {}) })) {
      // Los paquetes @types sólo declaran tipos: no tienen entrada JavaScript.
      try { req.resolve(dependency.startsWith('@types/') ? `${dependency}/package.json` : dependency); }
      catch { throw new Error(`Falta ${dependency}. Ejecuta npm --prefix ${dir} ci.`); }
    }
  }
  const { config } = require('./backend/src/config/env');
  const { port, wsPath } = config.server;
  if (!Number.isSafeInteger(port) || port < 1 || port > 65535 || port === 5173) {
    throw new Error('PORT del backend debe ser un puerto válido y distinto de 5173.');
  }
  if (!/^\/[A-Za-z0-9/_~.-]*$/.test(wsPath)) throw new Error('WS_PATH debe ser una ruta local válida.');
  console.log(port);
  console.log(wsPath);
} catch (error) { console.error(error.message); process.exit(1); }
NODE
) || die "No se cumplen los requisitos de Node o de configuración."
BACKEND_PORT="${server_config%%$'\n'*}"
WS_PATH="${server_config#*$'\n'}"
BACKEND_URL="http://127.0.0.1:$BACKEND_PORT"
FRONTEND_URL="http://127.0.0.1:5173"

if ! "$skip_tls"; then
  for tool in sudo openssl ip hostname awk sed grep ss systemctl; do
    command -v "$tool" >/dev/null || die "La actualización TLS requiere $tool."
  done
  for file in "$HOME/mqtt-certs/ca.crt" "$HOME/mqtt-certs/ca.key" "$HOME/mqtt-certs/server.key" \
    "$REPO_ROOT/firmware/ecg-device/include/secrets.h"; do
    [[ -f "$file" ]] || die "Falta el archivo local necesario para TLS: $file"
  done
fi

check_ports() {
  python3 - "$BACKEND_PORT" 5173 <<'PY'
import socket
import sys

for port in map(int, sys.argv[1:]):
    try:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('127.0.0.1', port))
    except OSError as error:
        sys.exit(f'No se puede usar el puerto {port}: {error.strerror}. Si está ocupado, detén su servicio antes de iniciar ECG; no se cerrará automáticamente.')
PY
}

if "$check_only"; then
  check_ports || exit 1
  printf 'Requisitos y puertos comprobados. Backend: %s · Frontend: %s\n' "$BACKEND_URL" "$FRONTEND_URL"
  printf 'No se han arrancado servicios ni modificado certificados.\n'
  exit 0
fi

# Permisos privados para logs y bloqueo. Los hijos no heredan el descriptor del
# bloqueo, para que una terminación del lanzador no lo deje retenido por npm.
umask 077
mkdir -p private/arranque
exec 9>private/arranque/launcher.lock
flock -n 9 || die "Ya hay un lanzador ECG activo en este repositorio."
check_ports || exit 1
LOG_DIR="$REPO_ROOT/private/arranque/$(date +%Y%m%d-%H%M%S)-$$"
mkdir "$LOG_DIR"
backend_pid=''
frontend_pid=''
firmware_pid=''

cleanup() {
  local status=$? pid remaining deadline
  trap - EXIT INT TERM
  # setsid asigna un grupo exclusivo a cada npm y sus descendientes.
  for pid in "$frontend_pid" "$backend_pid" "$firmware_pid"; do
    [[ -z "$pid" ]] || kill -TERM -- "-$pid" 2>/dev/null || true
  done
  deadline=$((SECONDS + 5))
  while (( SECONDS < deadline )); do
    remaining=false
    for pid in "$frontend_pid" "$backend_pid" "$firmware_pid"; do
      if [[ -n "$pid" ]] && kill -0 -- "-$pid" 2>/dev/null; then remaining=true; fi
    done
    "$remaining" || break
    sleep 0.1
  done
  for pid in "$frontend_pid" "$backend_pid" "$firmware_pid"; do
    if [[ -n "$pid" ]]; then
      kill -KILL -- "-$pid" 2>/dev/null || true
      wait "$pid" 2>/dev/null || true
    fi
  done
  printf '\nServicios del lanzador detenidos. Logs: %s\n' "$LOG_DIR"
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if ! "$skip_tls"; then
  printf '[1/4] Comprobando TLS e IP del broker (sudo puede pedir tu contraseña)…\n'
  bash scripts/mqtt/actualizar_tls_broker_ip_actual.sh || die "Falló la actualización TLS. No se han arrancado los servicios web."
else
  printf '[1/4] Se conservan los certificados actuales (--sin-tls).\n'
fi

if ! "$skip_wifi" && [[ "${ECG_MQTT_DISABLED:-}" != true ]]; then
  # TLS ya solicita sudo en el arranque normal. El ajuste Wi-Fi usa sólo la
  # autorización disponible: no bloquea Replay esperando otra contraseña.
  if ! bash "$REPO_ROOT/scripts/mqtt/preparar_wifi_directo.sh"; then
    printf 'Aviso: no se pudo comprobar el ahorro Wi-Fi. Se continúa con el arranque.\n' >&2
  fi
fi

if "$skip_firmware" || [[ "${ECG_MQTT_DISABLED:-}" == true ]]; then
  printf '[2/4] Carga de firmware omitida. La aplicación puede utilizarse sin dispositivo.\n'
else
  printf '[2/4] Comprobando dispositivo USB para compilar y cargar el firmware…\n'
  firmware_args=(--project-dir "$REPO_ROOT/firmware/ecg-device" --log-file "$LOG_DIR/firmware.log")
  [[ -z "$upload_port" ]] || firmware_args+=(--port "$upload_port")
  # Grupo propio también para la compilación/carga. Conserva stdin para la
  # confirmación física, pero no hereda el bloqueo del lanzador.
  setsid python3 "$REPO_ROOT/scripts/prepare_ecg_firmware.py" "${firmware_args[@]}" <&0 9>&- &
  firmware_pid=$!
  if ! wait "$firmware_pid"; then
    printf 'Aviso: no se completó la preparación del firmware. Se continúa con la web; Directo requiere el dispositivo actualizado.\n' >&2
  fi
  # Si el helper terminó inesperadamente, no perder la propiedad de los posibles
  # compiladores o cargadores que sigan vivos dentro de su grupo.
  if kill -0 -- "-$firmware_pid" 2>/dev/null; then
    printf 'Cerrando procesos pendientes de la preparación del firmware…\n'
    kill -TERM -- "-$firmware_pid" 2>/dev/null || true
    firmware_deadline=$((SECONDS + 5))
    while kill -0 -- "-$firmware_pid" 2>/dev/null && (( SECONDS < firmware_deadline )); do sleep 0.1; done
    kill -KILL -- "-$firmware_pid" 2>/dev/null || true
  fi
  firmware_pid=''
fi

wait_ready() {
  local pid=$1 url=$2 label=$3 logfile=$4 deadline=$((SECONDS + 30))
  until curl --noproxy '*' -fsS --max-time 1 "$url" -o /dev/null 2>/dev/null; do
    kill -0 "$pid" 2>/dev/null || die "$label terminó durante el arranque. Consulta $logfile"
    (( SECONDS < deadline )) || die "$label no responde tras 30 s. Consulta $logfile"
    sleep 0.2
  done
  kill -0 "$pid" 2>/dev/null || die "$label terminó durante el arranque. Consulta $logfile"
}

printf '[3/4] Iniciando backend…\n'
setsid bash -c 'cd -- "$1"; shift; exec "$@"' _ "$REPO_ROOT/backend" \
  env HOST=127.0.0.1 PORT="$BACKEND_PORT" WS_PATH="$WS_PATH" npm start \
  >"$LOG_DIR/backend.log" 2>&1 9>&- &
backend_pid=$!
wait_ready "$backend_pid" "$BACKEND_URL/health" 'El backend' "$LOG_DIR/backend.log"

printf '[4/4] Iniciando frontend…\n'
setsid bash -c 'cd -- "$1"; shift; exec "$@"' _ "$REPO_ROOT/frontend" \
  env VITE_ECG_API_URL="$BACKEND_URL" VITE_ECG_WS_URL="ws://127.0.0.1:$BACKEND_PORT$WS_PATH" \
  npm run dev -- --host 127.0.0.1 --port 5173 --strictPort \
  >"$LOG_DIR/frontend.log" 2>&1 9>&- &
frontend_pid=$!
wait_ready "$frontend_pid" "$FRONTEND_URL" 'El frontend' "$LOG_DIR/frontend.log"

printf '\nECG Research Monitor: %s\nBackend: %s\nLogs: %s\n' "$FRONTEND_URL" "$BACKEND_URL" "$LOG_DIR"
printf 'Abre esa URL local; también puedes usar http://localhost:5173. La API mantiene el mismo hostname que la pestaña.\n'
printf 'HTTP disponible. El estado de MQTT, la señal y los modelos se consulta en la aplicación.\n'
printf 'Mantén esta terminal abierta. Pulsa Ctrl+C para detener ambos servicios.\n'

# Ante una caída, detiene también el otro servicio y conserva ambos logs.
while kill -0 "$backend_pid" 2>/dev/null && kill -0 "$frontend_pid" 2>/dev/null; do sleep 1; done
die "Uno de los servicios ha terminado. Consulta los logs de $LOG_DIR"
