#!/usr/bin/env bash
set -e

REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"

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
  echo "Ejecuta este script desde la raíz del repositorio."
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

CURRENT_IP=$(ip -4 route get 1.1.1.1 | awk '{print $7; exit}')

if [ -z "$CURRENT_IP" ]; then
  echo "No se ha podido detectar la IP local actual."
  exit 1
fi

HOSTNAME_VALUE=$(hostname)

echo "IP detectada para el broker MQTT: $CURRENT_IP"
echo "Hostname detectado: $HOSTNAME_VALUE"
echo

cd "$CERT_DIR"

BACKUP_DIR="backup_tls_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$BACKUP_DIR"

cp ca.crt "$BACKUP_DIR/" 2>/dev/null || true
cp ca.key "$BACKUP_DIR/" 2>/dev/null || true
cp ca.srl "$BACKUP_DIR/" 2>/dev/null || true
cp server.cnf "$BACKUP_DIR/" 2>/dev/null || true
cp server.crt "$BACKUP_DIR/" 2>/dev/null || true
cp server.csr "$BACKUP_DIR/" 2>/dev/null || true
cp server.key "$BACKUP_DIR/" 2>/dev/null || true

echo "Copia de seguridad creada en $CERT_DIR/$BACKUP_DIR"
echo

cat > server.cnf <<EOF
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
  -out server.csr \
  -config server.cnf

openssl x509 -req \
  -in server.csr \
  -CA ca.crt \
  -CAkey ca.key \
  -CAcreateserial \
  -out server.crt \
  -days 365 \
  -sha256 \
  -extensions req_ext \
  -extfile server.cnf

echo
echo "Certificado regenerado para la IP $CURRENT_IP"
echo

openssl x509 -in server.crt -noout -subject
openssl x509 -in server.crt -noout -text | grep -A3 "Subject Alternative Name"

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

python3 - <<PY
from pathlib import Path
import re

secrets_path = Path("$SECRETS_FILE")
text = secrets_path.read_text()

current_ip = "$CURRENT_IP"
cpp_fp = "$CPP_FP"

text = re.sub(
    r'#define MQTT_SERVER\s+".*?"',
    f'#define MQTT_SERVER "{current_ip}"',
    text
)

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
    text = re.sub(
        r'static const uint8_t MQTT_SERVER_FINGERPRINT\[20\]\s*=\s*\{.*?\};',
        fingerprint_block,
        text,
        flags=re.S
    )
else:
    text = text.rstrip() + "\n\n" + fingerprint_block + "\n"

secrets_path.write_text(text)
PY

python3 - <<PY
from pathlib import Path
import re

env_path = Path("$BACKEND_ENV_FILE")
text = env_path.read_text()

values = {
    "MQTT_PROTOCOL": "mqtts",
    "MQTT_HOST": "127.0.0.1",
    "MQTT_PORT": "8883",
    "MQTT_CA_PATH": "$CERT_DIR/ca.crt",
    "MQTT_REJECT_UNAUTHORIZED": "true",
}

for key, value in values.items():
    line = f"{key}={value}"
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.M)

    if pattern.search(text):
        text = pattern.sub(line, text)
    else:
        if text and not text.endswith("\n"):
            text += "\n"
        text += line + "\n"

env_path.write_text(text)
PY

echo
echo "Fingerprint SHA1 nuevo:"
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
