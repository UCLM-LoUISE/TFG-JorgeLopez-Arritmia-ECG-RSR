#!/usr/bin/env python3
"""Derive a legible figure 02 without changing frozen E4-A2 text or evidence.

Python standard library plus a local Chrome/Chromium executable. Only horizontal
scaling of numeric marker backgrounds is permitted. No evaluation/model imports.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", XLINK)
STEM = "02_activaciones_episodios_legible"
LONG_LABELS = ("158.7*", "157.9*", "152.7*", "149.7*")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def texts(root):
    return ["".join(node.itertext()) for node in root.iter(f"{{{SVG}}}text")]


def widen_numeric_markers(data):
    """Keep all text attributes, colors and positions; widen its square only."""
    root = ET.fromstring(data)
    original_text = [(dict(node.attrib), "".join(node.itertext()))
                     for node in root.iter(f"{{{SVG}}}text")]
    paths = {node.get("id"): node for node in root.iter(f"{{{SVG}}}path")}
    markers = [node for group in root.iter(f"{{{SVG}}}g")
               if group.get("id", "").startswith("PathCollection_")
               for node in group.iter(f"{{{SVG}}}use")]
    changed = []
    for node in root.iter(f"{{{SVG}}}text"):
        label = "".join(node.itertext())
        if not re.fullmatch(r"\d+\.\d\*?", label):
            continue
        size = re.search(r"font-size:\s*([\d.]+)px", node.get("style", ""))
        if not size:
            raise ValueError("Numeric label has no explicit font size")
        font = float(size.group(1))
        x, y = float(node.attrib["x"]), float(node.attrib["y"])
        candidates = [m for m in markers if abs(float(m.get("x", "nan")) - x) < .01
                      and abs(float(m.get("y", "nan")) - y) < font / 2]
        if len(candidates) != 1:
            raise ValueError("Numeric label has no unambiguous marker")
        marker = candidates[0]
        definition = paths[marker.attrib[f"{{{XLINK}}}href"].lstrip("#")]
        coords = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", definition.attrib["d"])]
        if (len(coords) != 8 or len(set(coords[::2])) != 2 or len(set(coords[1::2])) != 2
                or len(set(zip(coords[::2], coords[1::2]))) != 4 or "transform" in marker.attrib):
            raise ValueError("Expected an untransformed rectangular numeric background")
        old_width = max(coords[::2]) - min(coords[::2])
        # One full em per character plus padding deliberately bounds every
        # DejaVu Sans digit, dot and asterisk without reducing the font size.
        width = max(old_width, font * len(label) + 8)
        mx, my = marker.attrib["x"], marker.attrib["y"]
        marker.set("transform", f"translate({mx} {my}) scale({width / old_width:.9f} 1) translate(-{mx} -{my})")
        changed.append({"label": label, "x": x, "y": y,
                        "old_width": old_width, "new_width": width})
    if not changed:
        raise ValueError("No numeric episode labels found")
    after = [(dict(node.attrib), "".join(node.itertext())) for node in root.iter(f"{{{SVG}}}text")]
    if original_text != after:
        raise AssertionError("Text, order or text attributes changed")
    serialized = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    if texts(ET.fromstring(serialized)) != texts(ET.fromstring(data)):
        raise AssertionError("Serialized text changed")
    digest = hashlib.sha256(json.dumps(original_text, ensure_ascii=False).encode()).hexdigest()
    return serialized, {"all_text_and_attributes_equal": True, "text_nodes": len(after),
                        "text_attributes_sha256_before_and_after": digest,
                        "numeric_labels": [row["label"] for row in changed], "backgrounds": changed}


def png_size(path):
    header = Path(path).read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Expected PNG source")
    return struct.unpack(">II", header[16:24])


def render_png(svg_data, target, width, height, browser):
    """Rasterize the vector in an isolated temporary browser profile, offline."""
    root = ET.fromstring(svg_data)
    root.set("width", str(width)); root.set("height", str(height))
    with tempfile.TemporaryDirectory(prefix="e4a2-figure02-") as directory:
        temporary = Path(directory)
        html = temporary / "figure.html"
        html.write_text('<!doctype html><meta charset="utf-8"><style>html,body{margin:0;padding:0;overflow:hidden}svg{display:block}</style>'
                        + ET.tostring(root, encoding="unicode"), encoding="utf-8")
        command = [browser, "--headless=new", "--no-sandbox", "--disable-gpu",
                   "--disable-background-networking", "--disable-sync", "--disable-extensions",
                   "--no-first-run", "--no-default-browser-check", "--hide-scrollbars",
                   "--force-device-scale-factor=1", "--virtual-time-budget=1000",
                   f"--user-data-dir={temporary / 'profile'}", f"--window-size={width},{height}",
                   f"--screenshot={Path(target).resolve()}", html.as_uri()]
        process = subprocess.run(command, capture_output=True, timeout=60)
        if process.returncode or not Path(target).is_file():
            raise RuntimeError("Isolated SVG rasterization failed: " + process.stderr.decode(errors="replace")[-1200:])
    if png_size(target) != (width, height):
        raise ValueError("Derived PNG dimensions differ from the original")


def derive(args):
    output, manifest = args.output_dir.resolve(), args.manifest.resolve()
    if output.exists() or manifest.exists():
        raise FileExistsError("Use new output and manifest paths; originals are never overwritten")
    plan = json.loads(args.plan.read_text())
    helper = Path(__file__).resolve()
    repo = helper.parents[1]
    helper_relative = helper.relative_to(repo).as_posix()
    if helper_relative in plan["code_sha256"]:
        raise ValueError("This helper unexpectedly belongs to the frozen implementation")
    receipt = json.loads(args.receipt.read_text())
    if sha(args.plan) != receipt["plan_sha256"]:
        raise ValueError("Plan and presentation receipt disagree")
    original_files = receipt["files_sha256"]
    for path, expected in original_files.items():
        if sha(path) != expected:
            raise ValueError("Original presentation evidence changed: " + path)
    for source in (args.source_svg, args.source_png):
        if str(source.resolve()) not in original_files:
            raise ValueError("Source is not in the frozen presentation receipt")
    immutable = {str(p.resolve()): sha(p) for p in (args.plan, args.receipt, helper)}
    immutable.update(original_files)
    source = args.source_svg.read_bytes()
    derived, comparison = widen_numeric_markers(source)
    if any(comparison["numeric_labels"].count(label) != 1 for label in LONG_LABELS):
        raise ValueError("Expected four reported long labels were not preserved exactly once")
    width, height = png_size(args.source_png)
    browser = shutil.which(args.browser)
    if not browser:
        raise RuntimeError("A local Chrome/Chromium executable is required")
    browser_version = subprocess.check_output([browser, "--version"], text=True).strip()
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="figure02-derived-", dir=output.parent) as directory:
        staging = Path(directory)
        (staging / f"{STEM}.svg").write_bytes(derived)
        render_png(derived, staging / f"{STEM}.png", width, height, browser)
        command = shlex.join([sys.executable, helper_relative] + sys.argv[1:])
        (staging / "README.md").write_text(
            "# Figura 02 · Versión legible para memoria y presentación\n\n"
            f"[SVG]({STEM}.svg) · [PNG]({STEM}.png).\n\n"
            "Derivada de la figura congelada: solo se amplían horizontalmente los fondos numéricos. "
            "Se conservan texto, cifras, asteriscos, colores, posición y estados. Las ocho figuras "
            "originales y presentation.json permanecen intactos. No cambia ninguna métrica ni la aplicación.\n\n"
            "Reproducción: Python 3 estándar y Chrome/Chromium local, sin instalar paquetes ML. "
            "El navegador usa un perfil temporal separado y solo contenido local. Elegir destinos nuevos.\n\n"
            f"```bash\n{command}\n```\n", encoding="utf-8")
        for path, expected in immutable.items():
            if sha(path) != expected:
                raise ValueError("Original evidence changed during rendering: " + path)
        if output.exists() or manifest.exists():
            raise FileExistsError("A destination was created during rendering")
        payload = {"scope": "presentation-only derived figure 02", "command": command,
                   "helper_not_in_frozen_plan": True, "originals_sha256_before_and_after": immutable,
                   "source_svg": str(args.source_svg.resolve()), "source_png": str(args.source_png.resolve()),
                   "comparison": comparison, "renderer": browser_version, "png_dimensions": [width, height],
                   "derived_files_sha256": {str(output / p.name): sha(p) for p in staging.iterdir()},
                   "new_model_operations": 0, "visual_review": "pending inspection at 100 percent and zoom"}
        shutil.move(str(staging), str(output))
        with manifest.open("x", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2); stream.write("\n")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-svg", "source-png", "plan", "receipt", "output-dir", "manifest"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--browser", default="google-chrome")
    args = parser.parse_args()
    result = derive(args)
    print(json.dumps({"status": "derived", "manifest": str(args.manifest),
                      "text_equal": result["comparison"]["all_text_and_attributes_equal"],
                      "numeric_labels": len(result["comparison"]["numeric_labels"]),
                      "new_model_operations": 0}, indent=2))


if __name__ == "__main__":
    main()
