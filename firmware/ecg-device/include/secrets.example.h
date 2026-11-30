#ifndef SECRETS_EXAMPLE_H
#define SECRETS_EXAMPLE_H

#include <stdint.h>

// Copiar este archivo como secrets.h y completar con valores reales.
// El archivo secrets.h no debe subirse al repositorio.

#define WIFI_SSID "nombre_de_la_red_wifi"
#define WIFI_PASSWORD "contrasena_de_la_red_wifi"

#define MQTT_SERVER "ip_o_hostname_del_broker_mqtt"
#define MQTT_PORT 8883

#define MQTT_USER "usuario_mqtt"
#define MQTT_PASSWORD "contrasena_mqtt"

// Fingerprint SHA1 del certificado TLS del broker MQTT.
// Debe actualizarse si se regenera server.crt.
static const uint8_t MQTT_SERVER_FINGERPRINT[20] = {
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00,
  0x00, 0x00, 0x00, 0x00, 0x00
};

#endif