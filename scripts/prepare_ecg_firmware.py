#!/usr/bin/env python3
"""Prepare an attached ECG device without making it a dependency of the web app.

Device discovery only enumerates serial devices. Upload is allowed only after an
unambiguous USB selection and an interactive confirmation. No serial monitor is
started. Use --check to inspect the selection without compiling or uploading.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys


SUPPORTED_USB_IDS = {"1A86:7523", "1A86:5523", "10C4:EA60"}
DISCOVERY_TIMEOUT = 20


def warn(message):
    print(f"Aviso de firmware: {message}", flush=True)
    print("El arranque web puede continuar para consultar capturas y Replay.", flush=True)


def find_platformio():
    for name in ("pio", "platformio"):
        executable = shutil.which(name)
        if executable:
            return executable
    for name in ("pio", "platformio"):
        executable = Path.home() / ".platformio" / "penv" / "bin" / name
        if executable.is_file() and os.access(executable, os.X_OK):
            return str(executable)
    return None


def canonical_serial_port(value):
    """Accept Linux USB serial devices, including stable /dev/serial aliases."""
    if not isinstance(value, str) or not value.startswith("/dev/"):
        return None
    path = os.path.realpath(value)
    if not re.fullmatch(r"/dev/tty(?:USB|ACM)\d+", path):
        return None
    try:
        if not stat.S_ISCHR(os.stat(path).st_mode):
            return None
    except OSError:
        return None
    return path


def discover_devices(platformio):
    result = subprocess.run(
        [platformio, "device", "list", "--json-output"],
        capture_output=True, text=True, timeout=DISCOVERY_TIMEOUT, check=True,
        env={**os.environ, "PLATFORMIO_SETTING_ENABLE_TELEMETRY": "no"},
    )
    devices = json.loads(result.stdout)
    if not isinstance(devices, list):
        raise ValueError("La lista de dispositivos no es una lista JSON.")
    candidates = {}
    for device in devices:
        if not isinstance(device, dict):
            continue
        hwid = device.get("hwid", "")
        if not isinstance(hwid, str):
            continue
        match = re.search(r"\bVID:PID=([0-9A-F]{4}:[0-9A-F]{4})\b", hwid.upper())
        if not match or match.group(1) not in SUPPORTED_USB_IDS:
            continue
        port = canonical_serial_port(device.get("port"))
        if port:
            description = device.get("description", "Adaptador USB serie")
            if not isinstance(description, str):
                description = "Adaptador USB serie"
            description = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", description)[:160]
            candidates[port] = {"port": port, "hwid": hwid, "usb_id": match.group(1),
                                "description": description}
    return list(candidates.values())


def select_device(devices, requested_port):
    if requested_port:
        port = canonical_serial_port(requested_port)
        for device in devices:
            if port and device["port"] == port:
                return device
        warn("El puerto solicitado no corresponde a un adaptador USB compatible detectado. "
             "No se subirá firmware.")
        return None
    if not devices:
        warn("No se detecta un puerto USB compatible con puente CH340/CH341 o CP210x. "
             "No se subirá firmware. Un dispositivo conectado solo por Wi-Fi no puede actualizarse por USB.")
        return None
    if len(devices) > 1:
        ports = ", ".join(device["port"] for device in devices)
        warn(f"Hay varios adaptadores compatibles ({ports}). Selecciona el del ECG con --puerto en iniciar_ecg.sh. "
             "No se subirá firmware automáticamente.")
        return None
    return devices[0]


def open_private_log(path):
    """Never overwrite an existing file or follow a supplied log symlink."""
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    return os.fdopen(descriptor, "w", encoding="utf-8")


def preferred_upload_port(port, requested_port):
    if requested_port and requested_port.startswith("/dev/serial/by-id/"):
        return requested_port
    try:
        for alias in sorted(Path("/dev/serial/by-id").glob("*")):
            if canonical_serial_port(str(alias)) == port:
                return str(alias)
    except OSError:
        pass
    return port


def run_platformio_stage(command, log, log_path, stage):
    # The launcher owns the process group and cancels it as a whole. A timeout
    # here would kill only PlatformIO and could leave SCons/esptool running.
    try:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        log.write(f"\nNo se completó PlatformIO ({stage}): {type(error).__name__}\n")
        warn(f"No se ha completado la {stage}. Revisa {log_path}. "
             "No se ha confirmado que la placa tenga la configuración actual.")
        return False
    if result.returncode:
        warn(f"PlatformIO terminó la {stage} con código {result.returncode}. Revisa {log_path}. "
             "Comprueba también que ningún monitor serie esté ocupando el puerto. "
             "No se ha confirmado la actualización de la placa.")
        return False
    return True


def run(args):
    project = Path(args.project_dir).expanduser().resolve()
    if not (project / "platformio.ini").is_file():
        warn("No se encuentra platformio.ini en el proyecto de firmware. No se subirá firmware.")
        return 0
    platformio = find_platformio()
    if not platformio:
        warn("PlatformIO no está instalado o no es ejecutable. "
             "Instálalo o utiliza PlatformIO en VS Code para compilar y subir el firmware actualizado.")
        return 0
    try:
        device = select_device(discover_devices(platformio), args.port)
    except (OSError, subprocess.SubprocessError, ValueError):
        warn("No se ha podido enumerar los dispositivos con PlatformIO. No se subirá firmware.")
        return 0
    if device is None:
        return 0

    print(f"Puerto USB candidato: {device['port']} — {device['description']} "
          f"(VID:PID {device['usb_id']}).", flush=True)
    print("El adaptador USB no identifica por sí solo que la placa sea ecg-device.", flush=True)
    if args.check:
        print("Comprobación terminada. No se ha compilado, subido firmware ni abierto el puerto serie.")
        return 0
    if not sys.stdin.isatty():
        warn("No hay terminal interactiva para confirmar la placa y desconectar los electrodos. "
             "No se subirá firmware.")
        return 0
    if not args.log_file:
        warn("Falta --log-file para guardar la salida de PlatformIO. No se subirá firmware.")
        return 0
    print("Antes de continuar, confirma que esta placa es ecg-device y que los electrodos "
          "están DESCONECTADOS del sistema y del cuerpo.", flush=True)
    try:
        answer = input(f"¿Compilar y subir firmware a {device['port']}? Escribe SI para continuar: ")
    except EOFError:
        answer = ""
    if answer.strip().casefold() not in {"si", "sí"}:
        warn("Subida de firmware omitida. La placa conserva su configuración anterior.")
        return 0

    # Check again after the confirmation, because USB devices may be unplugged or
    # renumbered while the user disconnects the electrodes.
    try:
        current_devices = discover_devices(platformio)
    except (OSError, subprocess.SubprocessError, ValueError):
        current_devices = []
    if not any(current == device for current in current_devices):
        warn("La placa seleccionada ha desaparecido o cambiado desde la detección. No se subirá firmware.")
        return 0

    command = [platformio, "run", "-d", str(project), "-e", "d1_mini", "-j", "2"]
    upload_port = preferred_upload_port(device["port"], args.port)
    log_path = Path(args.log_file).expanduser().absolute()
    try:
        log = open_private_log(log_path)
    except OSError:
        warn("No se puede crear el log privado de firmware (debe ser un archivo nuevo). "
             "No se subirá firmware.")
        return 0
    print(f"Compilando el firmware actualizado. Log privado: {log_path}", flush=True)
    with log:
        if not run_platformio_stage(command, log, log_path, "compilación"):
            return 0
        # Compilation can take minutes. Refuse upload if the selected adapter
        # disappeared or another device now occupies its port.
        try:
            current_devices = discover_devices(platformio)
        except (OSError, subprocess.SubprocessError, ValueError):
            current_devices = []
        if (not any(current == device for current in current_devices)
                or canonical_serial_port(upload_port) != device["port"]):
            warn("La placa seleccionada ha desaparecido o cambiado durante la compilación. "
                 "No se subirá firmware.")
            return 0
        print(f"Compilación completada. Subiendo firmware a {upload_port}…", flush=True)
        if not run_platformio_stage(command + ["-t", "upload", "--upload-port", upload_port],
                                   log, log_path, "subida"):
            return 0
    print("Firmware compilado y subido. La conexión Wi-Fi/MQTT y la llegada de muestras "
          "se comprueban después en la aplicación.", flush=True)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True, help="Proyecto PlatformIO de ecg-device")
    parser.add_argument("--log-file", help="Archivo nuevo para el log privado de compilación/subida")
    parser.add_argument("--port", help="Puerto USB explícito o alias /dev/serial/by-id/...")
    parser.add_argument("--check", action="store_true", help="Solo enumerar y seleccionar, sin subir firmware")
    args = parser.parse_args(argv)
    try:
        return run(args)
    except KeyboardInterrupt:
        print("\nPreparación del firmware interrumpida.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
