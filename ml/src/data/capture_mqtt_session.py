#!/usr/bin/env python3
"""
Captura una sesión ECG real desde MQTT y genera automáticamente:

- Captura bruta en TXT.
- CSV estructurado para análisis posterior.
- Metadatos de sesión en JSON.

Estructura generada:

ml/data/real/
├── raw/<subject_id>/<session_id>/captura_mqtt_original.txt
├── processed/<subject_id>/<session_id>/samples.csv
└── metadata/<subject_id>/<session_id>.json

El firmware del dispositivo se limita a adquirir la señal y publicarla por MQTT.
Este script recibe los mensajes en el portátil y organiza la captura real.
"""

from __future__ import annotations

import argparse
import csv
import getpass
import json
import os
import re
import select
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


CSV_COLUMNS = [
    "device_id",
    "session_id",
    "subject_id",
    "protocol",
    "source",
    "lead",
    "sample_index",
    "time_ms",
    "time_s",
    "acquisition_sampling_rate_hz",
    "publish_interval_ms",
    "value",
    "topic",
]


ID_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Captura una sesión ECG real desde MQTT y genera automáticamente "
            "la captura bruta, el CSV estructurado y los metadatos."
        )
    )

    parser.add_argument(
        "--subject-id",
        required=True,
        help="Identificador anonimizado del sujeto. Ejemplo: subject_001.",
    )

    parser.add_argument(
        "--session-id",
        default=None,
        help=(
            "Identificador de sesión. Si no se indica, se genera automáticamente "
            "como session_001, session_002, etc. para el sujeto indicado."
        ),
    )

    parser.add_argument(
        "--duration",
        type=int,
        default=30,
        help="Duración de la captura en segundos.",
    )

    parser.add_argument(
        "--host",
        default=os.environ.get("MQTT_HOST"),
        help="IP o hostname del broker MQTT. También puede definirse con MQTT_HOST.",
    )

    parser.add_argument(
        "--port",
        type=int,
        default=8883,
        help="Puerto del broker MQTT.",
    )

    parser.add_argument(
        "--cafile",
        default="~/mqtt-certs/ca.crt",
        help="Ruta al certificado CA usado por Mosquitto.",
    )

    parser.add_argument(
        "--username",
        default=os.environ.get("MQTT_USER", "ecg_device"),
        help="Usuario MQTT. También puede definirse con MQTT_USER.",
    )

    parser.add_argument(
        "--password-env",
        default="MQTT_PASSWORD",
        help="Variable de entorno desde la que leer la contraseña MQTT.",
    )

    parser.add_argument(
        "--topic",
        default="ecg/devices/ecg_001/samples",
        help="Topic MQTT de muestras ECG.",
    )

    parser.add_argument(
        "--output-root",
        default="ml/data/real",
        help="Directorio base para guardar raw, processed y metadata.",
    )

    return parser.parse_args()


def validate_identifier(value: str, field_name: str) -> None:
    if not value or not ID_PATTERN.match(value):
        raise ValueError(
            f"{field_name} no válido: {value!r}. "
            "Usa solo letras, números, guiones y guiones bajos."
        )


def get_mqtt_password(env_name: str) -> str:
    password = os.environ.get(env_name)

    if password:
        return password

    return getpass.getpass("Contraseña MQTT: ")


def get_next_session_id(output_root: Path, subject_id: str) -> str:
    subject_raw_dir = output_root / "raw" / subject_id

    if not subject_raw_dir.exists():
        return "session_001"

    max_session_number = 0

    for path in subject_raw_dir.iterdir():
        if not path.is_dir():
            continue

        match = re.fullmatch(r"session_(\d{3})", path.name)
        if match:
            max_session_number = max(max_session_number, int(match.group(1)))

    return f"session_{max_session_number + 1:03d}"


def build_output_paths(output_root: Path, subject_id: str, session_id: str) -> dict[str, Path]:
    raw_dir = output_root / "raw" / subject_id / session_id
    processed_dir = output_root / "processed" / subject_id / session_id
    metadata_dir = output_root / "metadata" / subject_id

    if raw_dir.exists() or processed_dir.exists():
        raise FileExistsError(
            f"La sesión {subject_id}/{session_id} ya existe. "
            "Usa otro session-id o elimina la sesión local si quieres repetirla."
        )

    raw_dir.mkdir(parents=True, exist_ok=False)
    processed_dir.mkdir(parents=True, exist_ok=False)
    metadata_dir.mkdir(parents=True, exist_ok=True)

    return {
        "raw_txt": raw_dir / "captura_mqtt_original.txt",
        "csv": processed_dir / "samples.csv",
        "metadata": metadata_dir / f"{session_id}.json",
    }


def extract_json_from_line(line: str) -> dict[str, Any]:
    """
    El script ejecuta mosquitto_sub sin -v, por lo que espera líneas JSON limpias.

    Aun así, si una línea incluyera texto antes del JSON, se recupera desde el
    primer carácter '{'.
    """
    clean_line = line.strip()

    if not clean_line:
        raise ValueError("Línea vacía.")

    json_start = clean_line.find("{")

    if json_start == -1:
        raise ValueError("No se ha encontrado contenido JSON en la línea.")

    json_text = clean_line[json_start:]
    return json.loads(json_text)


def extract_samples(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Expand object batches in arrival order, inheriting shared metadata."""
    if not isinstance(payload, dict):
        raise ValueError("Se esperaba un objeto JSON.")

    if "samples" not in payload:
        if payload.get("type") == "ecg_batch":
            raise ValueError("El lote no contiene samples.")
        return [payload]

    samples = payload["samples"]
    if not isinstance(samples, list) or any(not isinstance(sample, dict) for sample in samples):
        raise ValueError("samples debe ser una lista de objetos de muestra.")

    inherited = {key: value for key, value in payload.items() if key not in {"samples", "type"}}
    return [{**inherited, **sample} for sample in samples]


def normalize_message(payload: dict[str, Any], topic: str) -> dict[str, Any]:
    time_ms = payload.get("time_ms", "")

    try:
        time_s = round(float(time_ms) / 1000.0, 3)
    except (TypeError, ValueError):
        time_s = ""

    return {
        "device_id": payload.get("device_id", ""),
        "session_id": payload.get("session_id", ""),
        "subject_id": payload.get("subject_id", ""),
        "protocol": payload.get("protocol", ""),
        "source": payload.get("source", ""),
        "lead": payload.get("lead", ""),
        "sample_index": payload.get("sample_index", ""),
        "time_ms": time_ms,
        "time_s": time_s,
        "acquisition_sampling_rate_hz": payload.get("acquisition_sampling_rate_hz", ""),
        "publish_interval_ms": payload.get("publish_interval_ms", ""),
        "value": payload.get("value", ""),
        "topic": topic,
    }


def validate_csv_with_pandas(csv_path: Path) -> dict[str, Any]:
    try:
        import pandas as pd
    except ImportError:
        return {
            "pandas_validation": "not_available",
            "pandas_rows": None,
            "pandas_columns": None,
        }

    df = pd.read_csv(csv_path)

    return {
        "pandas_validation": "ok",
        "pandas_rows": int(len(df)),
        "pandas_columns": list(df.columns),
    }


def build_mosquitto_command(args: argparse.Namespace, mqtt_password: str) -> list[str]:
    return [
        "mosquitto_sub",
        "-h",
        args.host,
        "-p",
        str(args.port),
        "--cafile",
        os.path.expanduser(args.cafile),
        "-u",
        args.username,
        "-P",
        mqtt_password,
        "-t",
        args.topic,
        "-V",
        "mqttv311",
    ]


def main() -> int:
    args = parse_args()

    if not args.host:
        print(
            "Error: debes indicar --host o definir la variable de entorno MQTT_HOST.",
            file=sys.stderr,
        )
        return 2

    if args.duration <= 0:
        print("Error: --duration debe ser mayor que 0.", file=sys.stderr)
        return 2

    validate_identifier(args.subject_id, "subject-id")

    output_root = Path(args.output_root)

    if args.session_id is None:
        args.session_id = get_next_session_id(output_root, args.subject_id)
    else:
        validate_identifier(args.session_id, "session-id")

    if not shutil.which("mosquitto_sub"):
        print(
            "Error: no se encuentra mosquitto_sub. Instálalo con: sudo apt install mosquitto-clients",
            file=sys.stderr,
        )
        return 2

    mqtt_password = get_mqtt_password(args.password_env)
    paths = build_output_paths(output_root, args.subject_id, args.session_id)
    command = build_mosquitto_command(args, mqtt_password)

    print("Iniciando captura MQTT de señal ECG real...")
    print(f"  subject_id: {args.subject_id}")
    print(f"  session_id: {args.session_id}")
    print(f"  topic: {args.topic}")
    print(f"  duración: {args.duration} s")
    print(f"  raw: {paths['raw_txt']}")
    print(f"  csv: {paths['csv']}")
    print(f"  metadata: {paths['metadata']}")
    print()

    started_at = datetime.now(timezone.utc)
    start_monotonic = time.monotonic()

    total_lines = 0
    valid_messages = 0
    invalid_lines = 0
    first_payload: dict[str, Any] | None = None
    last_payload: dict[str, Any] | None = None
    stderr_output = ""

    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    try:
        assert process.stdout is not None

        with paths["raw_txt"].open("w", encoding="utf-8") as raw_file, paths["csv"].open(
            "w", encoding="utf-8", newline=""
        ) as csv_file:
            writer = csv.DictWriter(csv_file, fieldnames=CSV_COLUMNS)
            writer.writeheader()

            while True:
                elapsed = time.monotonic() - start_monotonic

                if elapsed >= args.duration:
                    break

                readable, _, _ = select.select([process.stdout], [], [], 0.2)

                if not readable:
                    continue

                line = process.stdout.readline()

                if not line:
                    break

                total_lines += 1
                raw_file.write(line)
                raw_file.flush()

                try:
                    payload = extract_json_from_line(line)
                    samples = extract_samples(payload)
                    for sample in samples:
                        row = normalize_message(sample, args.topic)
                        writer.writerow(row)
                        valid_messages += 1

                        if first_payload is None:
                            first_payload = sample

                        last_payload = sample

                except Exception as exc:
                    invalid_lines += 1
                    print(f"Aviso: línea ignorada ({exc})", file=sys.stderr)

    except KeyboardInterrupt:
        print("\nCaptura interrumpida por el usuario.")
    finally:
        process.terminate()

        try:
            _, stderr_output = process.communicate(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()
            _, stderr_output = process.communicate()

    finished_at = datetime.now(timezone.utc)
    actual_duration_s = round(time.monotonic() - start_monotonic, 3)

    pandas_check = validate_csv_with_pandas(paths["csv"])

    metadata = {
        "subject_id": args.subject_id,
        "session_id": args.session_id,
        "topic": args.topic,
        "broker": {
            "host": args.host,
            "port": args.port,
            "tls": True,
            "cafile": os.path.expanduser(args.cafile),
        },
        "capture": {
            "started_at_utc": started_at.isoformat(),
            "finished_at_utc": finished_at.isoformat(),
            "duration_s_requested": args.duration,
            "duration_s_actual": actual_duration_s,
            "total_lines_received": total_lines,
            "valid_messages": valid_messages,
            "invalid_lines": invalid_lines,
        },
        "files": {
            "raw_txt": str(paths["raw_txt"]),
            "processed_csv": str(paths["csv"]),
            "metadata_json": str(paths["metadata"]),
        },
        "device": {
            "device_id": first_payload.get("device_id") if first_payload else None,
            "protocol": first_payload.get("protocol") if first_payload else None,
            "source": first_payload.get("source") if first_payload else None,
            "lead": first_payload.get("lead") if first_payload else None,
            "acquisition_sampling_rate_hz": first_payload.get("acquisition_sampling_rate_hz")
            if first_payload
            else None,
            "publish_interval_ms": first_payload.get("publish_interval_ms")
            if first_payload
            else None,
        },
        "sample_range": {
            "first_sample_index": first_payload.get("sample_index") if first_payload else None,
            "last_sample_index": last_payload.get("sample_index") if last_payload else None,
            "first_time_ms": first_payload.get("time_ms") if first_payload else None,
            "last_time_ms": last_payload.get("time_ms") if last_payload else None,
        },
        "csv_validation": pandas_check,
        "notes": [
            "La captura bruta conserva los mensajes MQTT recibidos durante la sesión.",
            "El CSV estructura los campos principales para análisis posterior.",
            "Los datos reales se almacenan en ml/data/real/ y no se mezclan con los datos públicos Kaggle/MIT-BIH.",
            "Esta captura no se utiliza todavía para entrenar modelos en este sprint.",
            "La prueba tiene carácter técnico y experimental, no médico ni diagnóstico.",
        ],
    }

    if stderr_output.strip():
        metadata["mosquitto_stderr"] = stderr_output.strip()

    paths["metadata"].write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print()
    print("Captura finalizada.")
    print(f"  subject_id: {args.subject_id}")
    print(f"  session_id: {args.session_id}")
    print(f"  líneas recibidas: {total_lines}")
    print(f"  mensajes válidos: {valid_messages}")
    print(f"  líneas ignoradas: {invalid_lines}")
    print(f"  validación pandas: {pandas_check['pandas_validation']}")

    if stderr_output.strip():
        print()
        print("Salida de error de mosquitto_sub:")
        print(stderr_output.strip())

    if valid_messages == 0:
        print(
            "\nNo se recibieron mensajes válidos. Revisa broker, topic, TLS, usuario/contraseña y firmware.",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
