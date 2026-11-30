#!/usr/bin/env python3
"""Compila CONTROL/INSTRUMENTED con herramientas existentes, sin upload ni monitor.

Conserva binario, ELF, log e identidad en .pio/issue108/fifo-4096/<condición>/ (privado,
ignorado). Una compilación nunca sustituye el control físico del overhead.
"""
from __future__ import annotations

import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from datetime import datetime, timezone

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parents[1]
FIFO_CAPACITY = 4096


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_identity():
    paths = [PROJECT / "platformio.ini"]
    for directory in (PROJECT / "src", PROJECT / "lib" / "EcgCore"):
        paths.extend(p for p in directory.rglob("*") if p.suffix in (".h", ".cpp"))
    paths.extend(ROOT / p for p in (
        "backend/src/captures/captureStore.js", "backend/src/utils/normalizeEcgMessage.js"))
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def compile_build(condition, pio):
    config = configparser.ConfigParser()
    config.read(PROJECT / "platformio.ini")
    env_name = "d1_mini"
    settings = config[f"env:{env_name}"]
    if settings.get("board") != "d1_mini" or settings.get("framework") != "arduino":
        raise RuntimeError("Configuración funcional distinta: revisar antes de compilar.")
    if settings.get("board_build.f_cpu") != "160000000L":
        raise RuntimeError("CPU distinta de la base auditada; no cambiarla automáticamente.")
    core = (PROJECT / "lib" / "EcgCore" / "src" / "EcgCore.h").read_text()
    for name, expected in (("FIFO_CAPACITY", FIFO_CAPACITY), ("MAX_BATCH_SAMPLES", 32),
                           ("SAMPLE_INTERVAL_MS", 5), ("PUBLISH_INTERVAL_MS", 100)):
        match = re.search(rf"constexpr\s+\w+\s+{name}\s*=\s*(\d+)\s*;", core)
        if not match or int(match[1]) != expected:
            raise RuntimeError(f"Invariante funcional distinta: {name}; revisar.")
    core_dir = Path(os.environ.get("PLATFORMIO_CORE_DIR", Path.home() / ".platformio"))
    for name in ("toolchain-xtensa", "framework-arduinoespressif8266", "tool-scons",
                 "tool-esptool", "tool-esptoolpy"):
        if not (core_dir / "packages" / name).is_dir():
            raise RuntimeError(f"BUILD_NOT_EXECUTED_TOOLCHAIN_UNAVAILABLE: {name}")
    lib_dir = PROJECT / ".pio" / "libdeps" / env_name
    for name in ("PubSubClient", "Adafruit GFX Library", "Adafruit SSD1306", "Adafruit BusIO"):
        if not (lib_dir / name).is_dir():
            raise RuntimeError(f"Dependencia no disponible localmente: {name}; no instalar.")
    before_packages = {p.name for p in (core_dir / "packages").iterdir()}
    before_libraries = {p.name for p in lib_dir.iterdir() if p.is_dir()}
    sources = source_identity()
    flag = int(condition == "INSTRUMENTED")
    build_flags = f"-DECG_ACQUISITION_DIAGNOSTICS={flag}"
    output_dir = PROJECT / ".pio" / "issue108" / f"fifo-{FIFO_CAPACITY}" / condition.lower()
    output_dir.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    environment.update(PLATFORMIO_BUILD_FLAGS=build_flags,
                       PLATFORMIO_BUILD_DIR=str(output_dir / "work"),
                       PLATFORMIO_SETTING_ENABLE_TELEMETRY="no",
                       PLATFORMIO_SETTING_CHECK_PLATFORMIO_INTERVAL="365000")
    command = [str(pio), "run", "-d", str(PROJECT), "-e", env_name, "-j", "4"]
    # No targets upload/monitor, no detección de puertos ni acceso al dispositivo.
    lines = []
    with subprocess.Popen(command, env=environment, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            lines.append(line)
        returncode = process.wait()
    log = "".join(lines)
    (output_dir / "build.log").write_text(log)
    if returncode:
        raise RuntimeError(f"BUILD_FAILED: salida {returncode}; consultar log local.")
    if sources != source_identity():
        raise RuntimeError("Fuentes cambiaron durante la compilación; no usar el binario.")
    if before_packages != {p.name for p in (core_dir / "packages").iterdir()} or \
            before_libraries != {p.name for p in lib_dir.iterdir() if p.is_dir()}:
        raise RuntimeError("Dependencias cambiaron durante la compilación; revisar.")
    artifacts = {}
    for name in ("firmware.bin", "firmware.elf"):
        source = output_dir / "work" / env_name / name
        target = output_dir / name
        shutil.copyfile(source, target)
        artifacts[name] = {"sha256": digest(target), "bytes": target.stat().st_size,
                           "path": str(target.relative_to(ROOT))}
    usage = {}
    for label in ("RAM", "Flash"):
        match = re.search(rf"{label}:.*?used (\d+) bytes from (\d+) bytes", log)
        usage[label.lower()] = ({"used": int(match[1]), "limit": int(match[2])}
                                if match else None)
    identity = {
        "schema": "issue108_build/1", "condition": condition,
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "dirty": bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)),
        "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
        "environment": env_name, "board": "d1_mini", "cpu_hz": 160000000,
        "build_flags": build_flags, "diagnostics_enabled": bool(flag),
        "fifo_capacity": FIFO_CAPACITY, "batch_max": 32, "nominal_hz": 200,
        "publish_interval_ms": 100, "qos": 0, "tls": True,
        "functional_flags": settings.get("build_flags", ""),
        "source_identity": hashlib.sha256(json.dumps(sources, sort_keys=True,
                                                     separators=(",", ":")).encode()).hexdigest(),
        "artifact_sha256": artifacts["firmware.bin"]["sha256"],
        "source_hashes": sources, "artifacts": artifacts, "usage": usage,
        "built_at_utc_metadata_only": datetime.now(timezone.utc).isoformat(),
        "physical_validation": "PENDING", "upload_performed": False,
        "dependencies_installed": False,
    }
    # La fecha queda fuera de la identidad reproducible. No leer secrets.h.
    material = {k: v for k, v in identity.items()
                if k not in ("built_at_utc_metadata_only", "physical_validation")}
    identity["build_id"] = hashlib.sha256(json.dumps(material, sort_keys=True,
                                                     separators=(",", ":")).encode()).hexdigest()
    (output_dir / "identity.json").write_text(json.dumps(identity, indent=2) + "\n")
    print("Identidad local:", output_dir.relative_to(ROOT) / "identity.json")
    return identity


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--condition", choices=("CONTROL", "INSTRUMENTED"), required=True)
    parser.add_argument("--pio", type=Path)
    args = parser.parse_args()
    pio = args.pio or shutil.which("platformio") or shutil.which("pio")
    if not pio:
        candidate = Path.home() / ".platformio" / "penv" / "bin" / "platformio"
        pio = candidate if candidate.is_file() else None
    if not pio:
        parser.exit(2, "BUILD_NOT_EXECUTED_TOOLCHAIN_UNAVAILABLE\n")
    try:
        compile_build(args.condition, pio)
    except (OSError, RuntimeError, KeyError) as exc:
        parser.exit(2, str(exc) + "\n")


if __name__ == "__main__":
    main()
