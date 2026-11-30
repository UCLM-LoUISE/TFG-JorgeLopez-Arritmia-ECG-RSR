#!/usr/bin/env bash
set -euo pipefail

FORCE=false
case "${1:-}" in
  "") ;;
  --force) FORCE=true; shift ;;
  --help|-h)
    echo "Uso: $0 [--force]"
    echo "Reutiliza el certificado vigente si cubre la IP y los nombres actuales."
    echo "--force regenera el certificado y obliga a actualizar la huella del firmware."
    exit 0
    ;;
  *) echo "Opción desconocida: $1" >&2; exit 1 ;;
esac
[[ $# -eq 0 ]] || { echo "Demasiados argumentos." >&2; exit 1; }

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/../.." && pwd)"

CERT_DIR="$HOME/mqtt-certs"
MOSQ_CERT_DIR="/etc/mosquitto/certs/tfg-ecg"
SECRETS_FILE="$REPO_ROOT/firmware/ecg-device/include/secrets.h"
BACKEND_ENV_FILE="$REPO_ROOT/backend/.env"
BACKEND_ENV_EXAMPLE="$REPO_ROOT/backend/.env.example"

if [ ! -d "$CERT_DIR" ]; then
  echo "No existe la carpeta de certificados: $CERT_DIR"
  exit 1
fi

if [ ! -f "$CERT_DIR/ca.crt" ] || [ ! -f "$CERT_DIR/ca.key" ] || [ ! -f "$CERT_DIR/server.key" ]; then
  echo "Faltan archivos necesarios en $CERT_DIR"
  echo "Se necesitan ca.crt, ca.key y server.key"
  exit 1
fi

if [ ! -f "$SECRETS_FILE" ]; then
  echo "No se encuentra $SECRETS_FILE"
  exit 1
fi

if [ ! -f "$BACKEND_ENV_FILE" ]; then
  if [ ! -f "$BACKEND_ENV_EXAMPLE" ]; then
    echo "No se encuentra $BACKEND_ENV_FILE ni $BACKEND_ENV_EXAMPLE"
    echo "No se puede preparar la configuración MQTT del backend."
    exit 1
  fi

  cp "$BACKEND_ENV_EXAMPLE" "$BACKEND_ENV_FILE"
  echo "Creado $BACKEND_ENV_FILE a partir de $BACKEND_ENV_EXAMPLE"
  echo
fi

# La posición de src varía entre redes, rutas y versiones de iproute2.
CURRENT_IP=$(ip -4 route get 1.1.1.1 | awk '{for (i=1; i<NF; i++) if ($i=="src") {print $(i+1); exit}}')

if [ -z "$CURRENT_IP" ]; then
  echo "No se ha podido detectar la IP local actual."
  exit 1
fi

HOSTNAME_VALUE=$(hostname)
python3 - "$CURRENT_IP" "$HOSTNAME_VALUE" <<'PYVALIDATE'
import ipaddress
import re
import sys

address = ipaddress.IPv4Address(sys.argv[1])
if address.is_loopback or address.is_unspecified or address.is_multicast:
    raise SystemExit("La ruta no proporciona una IP válida para el dispositivo.")
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]{0,252}", sys.argv[2]):
    raise SystemExit("El hostname no se puede incluir como nombre DNS en el certificado.")
PYVALIDATE

echo "IP detectada para el broker MQTT: $CURRENT_IP"
echo "Hostname detectado: $HOSTNAME_VALUE"
echo

cd "$CERT_DIR"

# Comparar claves públicas nunca imprime material privado.
CA_PUBLIC_KEY=$(openssl x509 -in ca.crt -pubkey -noout)
CA_SIGNING_KEY=$(openssl pkey -in ca.key -pubout)
if [[ "$CA_PUBLIC_KEY" != "$CA_SIGNING_KEY" ]]; then
  echo "ca.key no corresponde a ca.crt. No se modificaron los certificados." >&2
  exit 1
fi
SERVER_PUBLIC_KEY=$(openssl pkey -in server.key -pubout)

certificate_usable() {
  local certificate="$1" public_key san_text
  [[ -f "$certificate" ]] || return 1
  # Renovar antes de que quede menos de un día de vigencia.
  openssl x509 -in "$certificate" -checkend 86400 -noout >/dev/null 2>&1 || return 1
  openssl verify -CAfile ca.crt -purpose sslserver "$certificate" >/dev/null 2>&1 || return 1
  public_key=$(openssl x509 -in "$certificate" -pubkey -noout 2>/dev/null) || return 1
  [[ "$public_key" == "$SERVER_PUBLIC_KEY" ]] || return 1
  san_text=$(openssl x509 -in "$certificate" -noout -ext subjectAltName 2>/dev/null) || return 1
  python3 - "$CURRENT_IP" "$HOSTNAME_VALUE" "$san_text" <<'PYSAN'
import re
import sys

ips = set(re.findall(r"IP Address:([^,\s]+)", sys.argv[3]))
names = {name.lower() for name in re.findall(r"DNS:([^,\s]+)", sys.argv[3])}
valid = {sys.argv[1], "127.0.0.1"} <= ips and {"localhost", sys.argv[2].lower()} <= names
raise SystemExit(0 if valid else 1)
PYSAN
}

if [[ "$FORCE" == false ]] && certificate_usable server.crt; then
  echo "Certificado vigente reutilizado: conserva la misma huella TLS."
else
  BACKUP_DIR=$(mktemp -d "$CERT_DIR/backup_tls_$(date +%Y%m%d_%H%M%S)_XXXXXX")
  for file in ca.crt ca.key ca.srl server.cnf server.crt server.csr server.key; do
    [[ ! -f "$file" ]] || cp -- "$file" "$BACKUP_DIR/"
  done
  echo "Copia de seguridad creada en $BACKUP_DIR"

  # Generar y validar en un directorio temporal antes de sustituir el certificado.
  TLS_WORK_DIR=$(mktemp -d "$CERT_DIR/.tls-renovacion-XXXXXX")
  trap 'rm -rf -- "${TLS_WORK_DIR:-}"' EXIT
  cat > "$TLS_WORK_DIR/server.cnf" <<EOF
[req]
default_bits = 2048
prompt = no
default_md = sha256
distinguished_name = dn
req_extensions = req_ext

[dn]
C = ES
ST = Castilla-La Mancha
L = Talavera de la Reina
O = TFG ECG
CN = $CURRENT_IP

[req_ext]
subjectAltName = @alt_names

[alt_names]
IP.1 = $CURRENT_IP
IP.2 = 127.0.0.1
DNS.1 = localhost
DNS.2 = $HOSTNAME_VALUE
EOF

  openssl req -new \
    -key server.key \
    -out "$TLS_WORK_DIR/server.csr" \
    -config "$TLS_WORK_DIR/server.cnf"

  openssl x509 -req \
    -in "$TLS_WORK_DIR/server.csr" \
    -CA ca.crt \
    -CAkey ca.key \
    -CAcreateserial \
    -out "$TLS_WORK_DIR/server.crt" \
    -days 365 \
    -sha256 \
    -extensions req_ext \
    -extfile "$TLS_WORK_DIR/server.cnf"

  if ! certificate_usable "$TLS_WORK_DIR/server.crt"; then
    echo "El certificado generado no supera la validación. Se conserva el anterior." >&2
    exit 1
  fi
  for file in server.cnf server.csr server.crt; do
    mv -- "$TLS_WORK_DIR/$file" "$CERT_DIR/$file"
  done
  echo "Certificado regenerado para la IP $CURRENT_IP: cambia la huella TLS del dispositivo."
fi

echo
openssl x509 -in server.crt -noout -subject
openssl x509 -in server.crt -noout -ext subjectAltName

echo
echo "Copiando certificados a Mosquitto..."
echo

sudo mkdir -p "$MOSQ_CERT_DIR"

sudo cp ca.crt "$MOSQ_CERT_DIR/ca.crt"
sudo cp server.crt "$MOSQ_CERT_DIR/server.crt"
sudo cp server.key "$MOSQ_CERT_DIR/server.key"

sudo chown root:mosquitto "$MOSQ_CERT_DIR/server.key"
sudo chmod 640 "$MOSQ_CERT_DIR/server.key"
sudo chmod 644 "$MOSQ_CERT_DIR/ca.crt"
sudo chmod 644 "$MOSQ_CERT_DIR/server.crt"

echo "Reiniciando Mosquitto..."
sudo systemctl restart mosquitto

echo
echo "Comprobando puerto 8883..."
sudo ss -tlnp | grep 8883 || {
  echo "Mosquitto no parece estar escuchando en 8883."
  exit 1
}

FINGERPRINT=$(openssl x509 -in server.crt -noout -fingerprint -sha1 | sed 's/.*=//')

CPP_FP=$(echo "$FINGERPRINT" | awk -F: '{
  for(i=1;i<=NF;i++) {
    printf "0x%s%s", $i, (i<NF ? ", " : "")
  }
}')

python3 - "$SECRETS_FILE" "$CURRENT_IP" "$CPP_FP" <<'PY'
from pathlib import Path
import re
import sys

secrets_path = Path(sys.argv[1])
text = secrets_path.read_text()

current_ip = sys.argv[2]
cpp_fp = sys.argv[3]

text, replaced = re.subn(
    r'#define MQTT_SERVER\s+".*?"',
    f'#define MQTT_SERVER "{current_ip}"',
    text
)
if replaced != 1:
    raise SystemExit("Se esperaba una única definición MQTT_SERVER en secrets.h.")

values = [v.strip() for v in cpp_fp.split(",")]
lines = []
for i in range(0, len(values), 5):
    line = "  " + ", ".join(values[i:i+5])
    if i + 5 < len(values):
        line += ","
    lines.append(line)

fingerprint_block = (
    "static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {\n"
    + "\n".join(lines)
    + "\n};"
)

if "MQTT_SERVER_FINGERPRINT" in text:
    text, replaced = re.subn(
        r'static const uint8_t MQTT_SERVER_FINGERPRINT\[20\]\s*=\s*\{.*?\};',
        fingerprint_block,
        text,
        flags=re.S
    )
    if replaced != 1:
        raise SystemExit("Formato de MQTT_SERVER_FINGERPRINT no reconocido en secrets.h.")
else:
    text = text.rstrip() + "\n\n" + fingerprint_block + "\n"

secrets_path.write_text(text)
PY

python3 - "$BACKEND_ENV_FILE" "$CERT_DIR/ca.crt" <<'PY'
from pathlib import Path
import re
import sys

env_path = Path(sys.argv[1])
text = env_path.read_text()

values = {
    "MQTT_PROTOCOL": "mqtts",
    "MQTT_HOST": "127.0.0.1",
    "MQTT_PORT": "8883",
    "MQTT_CA_PATH": sys.argv[2],
    "MQTT_REJECT_UNAUTHORIZED": "true",
}

for key, value in values.items():
    line = f"{key}={value}"
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.M)

    if pattern.search(text):
        text = pattern.sub(lambda _: line, text)
    else:
        if text and not text.endswith("\n"):
            text += "\n"
        text += line + "\n"

env_path.write_text(text)
PY

echo
echo "Fingerprint SHA1 actual:"
echo "$FINGERPRINT"
echo
echo "Actualizado $SECRETS_FILE con:"
echo "- MQTT_SERVER = $CURRENT_IP"
echo "- MQTT_SERVER_FINGERPRINT actualizado"
echo
echo "Actualizado $BACKEND_ENV_FILE con:"
echo "- MQTT_HOST = 127.0.0.1"
echo "- MQTT_PROTOCOL = mqtts"
echo "- MQTT_PORT = 8883"
echo "- MQTT_CA_PATH = $CERT_DIR/ca.crt"
echo
echo "Nota: el backend usa 127.0.0.1 porque se ejecuta en el mismo portátil que Mosquitto."
echo "La IP dinámica $CURRENT_IP solo se usa en secrets.h para que el ESP8266 alcance el broker."
echo
echo "Comando de prueba sin --insecure:"
echo
echo "mosquitto_sub \\"
echo "  -h $CURRENT_IP \\"
echo "  -p 8883 \\"
echo "  --cafile ~/mqtt-certs/ca.crt \\"
echo "  -u ecg_device \\"
echo "  -P \"<PASSWORD_MQTT>\" \\"
echo "  -t \"ecg/devices/ecg_001/samples\" \\"
echo "  -v \\"
echo "  -V mqttv311"
echo
echo "Si el backend estaba arrancado con una configuración antigua, reinícialo una vez:"
echo
echo "cd backend && npm start"
echo
echo "En ejecuciones futuras, el backend seguirá usando 127.0.0.1 y no dependerá de la IP del hotspot."
echo
echo "Este script actualiza los archivos locales. No compila ni carga el firmware."
echo "Si cambió la IP o la huella respecto al dispositivo, hay que cargar el firmware actualizado."
