#!/usr/bin/env python3
"""Render sealed E5-B results, without fitting, prediction or checkpoint access.

The generator reads JSON receipts only. Every destination must be new; original
receipts are hashed and linked, never rewritten. Plot imports are lazy so merely
importing this module has no plotting, filesystem or scientific side effects.
"""
from __future__ import annotations

import argparse
import hashlib
from html import escape
import json
import math
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = ("manifest.json", "cohort.json", "calibrators.json", "evaluations.json",
                "candidates.json", "ledger.json", "summary.json", "audit.json")
METHOD_NAMES = {"uniform": "Uniforme", "macro_f1": "Proporcional a Macro-F1", "joint": "Búsqueda conjunta"}
LEVEL_NAMES = {"A": "A · V3 + C2/42", "B": "B · Multifamilia", "C_flat": "C · Plano", "C_hier": "C · Jerárquico"}
COLORS = {"A": "#2c6a95", "B": "#0d7d72", "C_flat": "#8b56a2", "C_hier": "#b65e27"}
LIMITS = (
    "Evaluación exploratoria: la validación ya se utilizó durante el desarrollo de los modelos base.",
    "Solo dos participantes aportan AFIB. Los soportes históricos filtrados no permiten medir episodios ni latencia clínica.",
    "Los resultados archivados no son inferencia en directo ni acreditan una integración operativa nueva.",
    "Atribución a la señal no calculada; revisión sanitaria de Carlos pendiente.",
)


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _reject_constant(value):
    raise ValueError("nonfinite_json:" + value)


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), parse_constant=_reject_constant)


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _metric(item):
    return item.get("metrics", item)


def _number(value, digits=3, percent=False):
    if not _finite(value):
        return "No estimable"
    if percent:
        return f"{100 * value:.2f} %".replace(".", ",")
    if type(value) is int:
        return str(value)
    return f"{value:.{digits}f}".replace(".", ",")


def _name(method):
    return LEVEL_NAMES.get(method["level"], method["level"]) + " / " + METHOD_NAMES.get(method["method"], method["method"])


def _validate_summary(summary):
    _require(isinstance(summary, dict), "summary_object_required")
    _require(isinstance(summary.get("baseline"), dict), "baseline_missing")
    baseline = _metric(summary["baseline"])
    _require(type(baseline.get("n")) is int and baseline["n"] > 0, "baseline_population_missing")
    classes = baseline.get("reference_support")
    _require(isinstance(classes, dict) and set(classes) == {"N", "AFIB"}
             and all(type(value) is int and value >= 0 for value in classes.values())
             and sum(classes.values()) == baseline["n"], "baseline_class_population_invalid")
    participants = summary["baseline"].get("per_participant")
    _require(isinstance(participants, dict) and bool(participants), "participant_population_missing")
    _require(sum(_metric(value).get("n", 0) for value in participants.values()) == baseline["n"], "participant_population_mismatch")
    methods = summary.get("methods")
    _require(isinstance(methods, list) and bool(methods), "methods_missing")
    ids = [row.get("id") for row in methods]
    _require(all(isinstance(value, str) and value for value in ids) and len(ids) == len(set(ids)), "duplicate_or_missing_method_id")
    for method in methods:
        _require(method.get("level") in LEVEL_NAMES and method.get("method") in METHOD_NAMES, "unknown_method")
        result = _metric(method)
        _require(result.get("n") == baseline["n"] and result.get("reference_support") == classes, "inconsistent_method_population")
        by_participant = method.get("per_participant")
        _require(isinstance(by_participant, dict) and set(by_participant) == set(participants), "inconsistent_method_participants")
        for participant, reference in participants.items():
            _require(_metric(by_participant[participant]).get("n") == _metric(reference).get("n"), "inconsistent_participant_population")
            _require(_metric(by_participant[participant]).get("reference_support") == _metric(reference).get("reference_support"), "inconsistent_participant_classes")
        matrix = result.get("matrix")
        _require(isinstance(matrix, list) and len(matrix) == 2
                 and all(isinstance(row, list) and len(row) == 3 for row in matrix)
                 and all(type(value) is int and value >= 0 for row in matrix for value in row)
                 and [sum(row) for row in matrix] == [classes["N"], classes["AFIB"]], "inconsistent_method_matrix")
        _require([result.get(key) for key in ("TN", "FP", "FN", "TP")]
                 == [matrix[0][0], matrix[0][1], matrix[1][0], matrix[1][1]], "matrix_count_fields_disagree")
    for individual in summary.get("individuals", []):
        result = _metric(individual)
        _require(result.get("n") == baseline["n"] and result.get("reference_support") == classes,
                 "inconsistent_individual_population")
    return baseline, participants, methods


def _safe_paths(run, destination, root):
    root, run = Path(root).resolve(), Path(run).resolve()
    raw = Path(destination)
    _require(not raw.is_symlink(), "destination_symlink")
    destination = raw.resolve()
    _require(run.is_relative_to(root / "private/e5b-comite-expertos"), "run_outside_e5b_evidence")
    _require(destination.is_relative_to(root / "artifacts/tfg/e5b_comite_expertos"), "destination_outside_e5b_artifacts")
    _require(not destination.exists(), "destination_already_exists")
    _require(all((run / name).is_file() and (run / name).resolve().is_relative_to(run) for name in SOURCE_FILES), "missing_or_escaped_source_receipt")
    return root, run, destination


def _plot_results(summary, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.spines.top": False, "axes.spines.right": False,
                         "axes.labelcolor": "#263747", "text.color": "#172d3d",
                         "axes.titleweight": "bold", "svg.fonttype": "none",
                         "savefig.facecolor": "white", "figure.facecolor": "white"})
    baseline, participants, methods = _validate_summary(summary)
    names, colors = [_name(row) for row in methods], [COLORS[row["level"]] for row in methods]
    figures, skipped = [], []
    footer = f"{baseline['n']:,} soportes · {len(participants)} participantes · evaluación exploratoria sobre validación reutilizada".replace(",", ".")

    def save(fig, stem, title, description):
        fig.suptitle(title, fontsize=16, fontweight="bold", x=.02, ha="left", y=.99)
        fig.text(.02, .012, footer, fontsize=8, color="#526574")
        fig.tight_layout(rect=(0, .045, 1, .95))
        for extension in ("svg", "png"):
            fig.savefig(destination / f"{stem}.{extension}", dpi=180)
        plt.close(fig)
        figures.append({"stem": stem, "title": title, "description": description})

    y = np.arange(len(methods))
    fig, ax = plt.subplots(figsize=(12, max(5, .42 * len(methods))))
    values = [_metric(row).get("macro_f1") for row in methods]
    for index, (value, color) in enumerate(zip(values, colors)):
        if _finite(value):
            ax.barh(index, value, color=color, height=.66)
            ax.text(value + .008, index, f"{100 * value:.2f} %", va="center", fontsize=9)
        else:
            ax.text(.02, index, "No estimable", va="center")
    ax.set(yticks=y, yticklabels=names, xlim=(0, 1.12), xlabel="Macro-F1 (0–1)")
    ax.invert_yaxis()
    if _finite(baseline.get("macro_f1")):
        ax.axvline(baseline["macro_f1"], color="#202e38", ls="--", lw=1.4, label=f"V3 original: {100 * baseline['macro_f1']:.2f} %")
        ax.legend(loc="lower right")
    ax.grid(axis="x", alpha=.15)
    save(fig, "01_macro_f1", "Macro-F1 de las combinaciones", "Dos predictores de ajuste distintos; evaluación acumulada exploratoria. La línea conserva V3 original.")

    columns, rows = 3, math.ceil(len(methods) / 3)
    fig, axes = plt.subplots(rows, columns, figsize=(12, 3.05 * rows), squeeze=False)
    for ax, method in zip(axes.flat, methods):
        matrix = _metric(method)["matrix"]
        normalized = [[value / sum(row) if sum(row) else 0 for value in row] for row in matrix]
        ax.imshow(normalized, cmap="Blues", vmin=0, vmax=1, aspect="auto")
        for row in range(2):
            for column in range(3):
                ax.text(column, row, f"{matrix[row][column]}\n{100 * normalized[row][column]:.1f} %",
                        ha="center", va="center", color="white" if normalized[row][column] > .55 else "#15384b", fontsize=10)
        ax.set(xticks=[0, 1, 2], xticklabels=["N", "AFIB", "Sin salida"], yticks=[0, 1],
               yticklabels=["N", "AFIB"], xlabel="Resultado", ylabel="Referencia")
        ax.set_title(_name(method), fontsize=9, pad=10)
    for ax in list(axes.flat)[len(methods):]:
        ax.remove()
    save(fig, "02_matrices_confusion", "Matrices de confusión con indisponibilidades", "Conteos completos y porcentajes por referencia; una ausencia no se convierte en N.")

    fig, ax = plt.subplots(figsize=(12, max(5, .45 * len(methods))))
    ax.barh(y - .17, [_metric(row)["FP"] for row in methods], height=.32, color="#d68a28", label="Falso positivo")
    ax.barh(y + .17, [_metric(row)["FN"] for row in methods], height=.32, color="#b93b57", label="Falso negativo")
    ax.set(yticks=y, yticklabels=names, xlabel="Número de soportes")
    ax.invert_yaxis(); ax.legend(); ax.grid(axis="x", alpha=.15)
    save(fig, "03_falsos_positivos_negativos", "Errores N/AFIB conservados", "No se compensa un aumento de falsos negativos ocultándolo tras la métrica agregada.")

    fig, axes = plt.subplots(1, 3, figsize=(15, max(5, .43 * len(methods))), sharey=True)
    for ax, key, label in zip(axes, ("sensitivity_AFIB", "specificity", "precision_AFIB"), ("Sensibilidad AFIB", "Especificidad N", "Precisión positiva AFIB")):
        for index, (method, color) in enumerate(zip(methods, colors)):
            value = _metric(method).get(key)
            if _finite(value):
                ax.plot(value, index, "o", color=color)
            else:
                ax.text(.02, index, "NE", fontsize=8, va="center")
        if _finite(baseline.get(key)):
            ax.axvline(baseline[key], color="#243743", ls="--", lw=1)
        ax.set(xlim=(-.03, 1.03), xlabel=label, yticks=y, yticklabels=names)
        ax.grid(axis="x", alpha=.2)
    axes[0].invert_yaxis()
    save(fig, "04_sensibilidad_especificidad_ppv", "Tres perspectivas del rendimiento", "V3 original en línea discontinua; NE indica denominador no estimable.")

    individuals = summary.get("individuals", [])
    if individuals:
        fig, ax = plt.subplots(figsize=(12, max(5, .32 * len(individuals))))
        for index, row in enumerate(individuals):
            value = _metric(row).get("macro_f1")
            if _finite(value):
                ax.barh(index, value, color="#537b9b" if row.get("kind") == "native" else "#299e91", height=.7)
                ax.text(value + .008, index, f"{100 * value:.2f} %", va="center", fontsize=8)
            else:
                ax.text(.01, index, "No estimable", va="center", fontsize=8)
        labels = [row["id"] + (" · histórico" if row.get("kind") == "native" else " · calibrado") for row in individuals]
        ax.set(yticks=np.arange(len(individuals)), yticklabels=labels, xlim=(0, 1.12), xlabel="Macro-F1 (0–1)")
        ax.invert_yaxis(); ax.grid(axis="x", alpha=.15)
        save(fig, "05_modelos_individuales", "Controles individuales de los expertos", "El control calibrado cambia la transformación y el corte; no equivale al modelo histórico.")
    else:
        skipped.append("05_modelos_individuales: no hay controles individuales archivados")

    fig, ax = plt.subplots(figsize=(12, max(5, .45 * len(methods))))
    _require(all(all(type(row.get("complementarity", {}).get(key)) is int for key in
                     ("baseline_error_corrected", "new_candidate_error")) for row in methods), "complementarity_missing")
    corrected = [row["complementarity"]["baseline_error_corrected"] for row in methods]
    introduced = [row["complementarity"]["new_candidate_error"] for row in methods]
    ax.barh(y, corrected, color="#248875", label="Errores de V3 corregidos")
    ax.barh(y, [-value for value in introduced], color="#b93b57", label="Aciertos de V3 perdidos")
    ax.axvline(0, color="#536774", lw=1)
    ax.set(yticks=y, yticklabels=names, xlabel="Soportes; pérdidas a la izquierda, correcciones a la derecha")
    ax.invert_yaxis(); ax.legend(); ax.grid(axis="x", alpha=.15)
    save(fig, "06_errores_corregidos_y_nuevos", "Complementariedad frente a V3", "Cada combinación conserva también sus nuevos errores. Las barras no representan importancia causal.")

    weight_rows = []
    for method in methods:
        for fold in method.get("folds", []):
            if fold.get("weights") is not None:
                order = fold.get("block_order")
                _require(isinstance(order, list) and len(order) == len(fold["weights"]), "weight_manifest_order_missing")
                weight_rows.append((_name(method) + " / " + fold["id"], dict(zip(order, fold["weights"]))))
    if weight_rows:
        order = list(dict.fromkeys(expert for _, weights in weight_rows for expert in weights))
        values = [[weights.get(expert, math.nan) for expert in order] for _, weights in weight_rows]
        fig, ax = plt.subplots(figsize=(max(12, len(order) * .65), max(6, len(weight_rows) * .34)))
        im = ax.imshow(values, vmin=0, vmax=1, cmap="YlGnBu", aspect="auto")
        for row, vector in enumerate(values):
            for column, value in enumerate(vector):
                if _finite(value):
                    ax.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=7,
                            color="white" if value > .6 else "#173342")
        ax.set(xticks=np.arange(len(order)), xticklabels=order, yticks=np.arange(len(weight_rows)),
               yticklabels=[label for label, _ in weight_rows])
        ax.tick_params(axis="x", rotation=70)
        fig.colorbar(im, ax=ax, fraction=.015, pad=.02, label="Peso nominal")
        save(fig, "07_pesos_por_repeticion", "Pesos y estructura por repetición", "Blanco: no pertenece al conjunto. Familias y hojas son representaciones distintas; no se suman como votos adicionales.")
    else:
        skipped.append("07_pesos_por_repeticion: no hay pesos estimables")

    records = list(participants)
    rows = [("V3 original", summary["baseline"])] + list(zip(names, methods))
    fig, axes = plt.subplots(1, 2, figsize=(13, max(6, len(rows) * .4)), sharey=True)
    for ax, key, title in zip(axes, ("FP", "FN"), ("Falsos positivos", "Falsos negativos")):
        values = [[_metric(row["per_participant"][participant])[key] for participant in records] for _, row in rows]
        vmax = max(1, max(value for vector in values for value in vector))
        ax.imshow(values, cmap="OrRd", vmin=0, vmax=vmax, aspect="auto")
        for i, vector in enumerate(values):
            for j, value in enumerate(vector):
                ax.text(j, i, str(value), ha="center", va="center", color="white" if value > vmax * .6 else "#362b28", fontsize=9)
        ax.set(xticks=np.arange(len(records)), xticklabels=records, yticks=np.arange(len(rows)),
               yticklabels=[label for label, _ in rows], title=title)
        ax.tick_params(axis="x", rotation=70)
    save(fig, "08_errores_por_participante", "Los errores no se esconden en el agregado", "Conteos por participante. Los participantes monoclase no tienen Macro-F1 binaria estimable.")

    paired = {row["id"]: row for row in methods}
    triples = []
    for method in METHOD_NAMES:
        left, right = paired.get("C_flat/" + method), paired.get("C_hier/" + method)
        if left and right:
            triples.append((method, _metric(left).get("macro_f1"), _metric(right).get("macro_f1")))
    if triples and any(_finite(value) for _, left, right in triples for value in (left, right)):
        fig, ax = plt.subplots(figsize=(10, 5))
        x = np.arange(len(triples))
        for index, (_, left, right) in enumerate(triples):
            for offset, value, color in ((-.18, left, COLORS["C_flat"]), (.18, right, COLORS["C_hier"])):
                if _finite(value):
                    ax.bar(index + offset, value, width=.32, color=color)
                    ax.text(index + offset, value + .015, f"{100 * value:.2f} %", ha="center", fontsize=9)
        from matplotlib.patches import Patch
        ax.legend(handles=[Patch(color=COLORS["C_flat"], label="Plano"), Patch(color=COLORS["C_hier"], label="Jerárquico")])
        ax.set(xticks=x, xticklabels=[METHOD_NAMES[item[0]] for item in triples], ylim=(0, 1.12), ylabel="Macro-F1 (0–1)")
        ax.grid(axis="y", alpha=.15)
        save(fig, "09_plano_frente_jerarquico", "Mismas hojas, distinta estructura", "C plano y C jerárquico comparten checkpoints, calibradores y soportes; la media interna de cada familia es fija.")
    else:
        skipped.append("09_plano_frente_jerarquico: no hay contraste estimable")

    stability = []
    for method in methods:
        folds = method.get("folds", [])
        if len(folds) == 2 and all(fold.get("weights") is not None for fold in folds):
            left, right = folds
            _require(left.get("block_order") == right.get("block_order"), "stability_expert_order_mismatch")
            stability.append((_name(method), math.fsum(abs(a - b) for a, b in zip(left["weights"], right["weights"])), COLORS[method["level"]]))
    if stability:
        fig, ax = plt.subplots(figsize=(12, max(5, .42 * len(stability))))
        ax.barh(np.arange(len(stability)), [row[1] for row in stability], color=[row[2] for row in stability])
        ax.set(yticks=np.arange(len(stability)), yticklabels=[row[0] for row in stability], xlim=(0, 2), xlabel="Distancia L1 entre los dos vectores de pesos (0–2)")
        ax.invert_yaxis(); ax.grid(axis="x", alpha=.15)
        save(fig, "10_estabilidad_pesos", "Sensibilidad de los pesos a la población de ajuste", "Dos repeticiones no prueban estabilidad poblacional. Los pesos de ambas no se promedian para inventar un modelo evaluado.")
    else:
        skipped.append("10_estabilidad_pesos: faltan dos vectores estimables comparables")

    cost = summary.get("cost", {})
    times = [(label, cost[key]) for key, label in (("calibration_seconds", "Calibración offline"), ("weight_evaluation_seconds", "Evaluación de pesos")) if _finite(cost.get(key))]
    if times:
        fig, ax = plt.subplots(figsize=(10, 4.8))
        ax.barh([row[0] for row in times], [row[1] for row in times], color="#537b9b")
        for index, (_, value) in enumerate(times):
            ax.text(value, index, f" {value:.3f} s", va="center")
        ax.set_xlabel("Tiempo medido en esta campaña offline (s)")
        ax.margins(x=.25); ax.invert_yaxis()
        save(fig, "11_coste_offline_medido", "Coste medido del procesamiento archivado", "No es latencia de modelos base, adquisición física ni coste integral de un comité operativo.")
    else:
        skipped.append("11_coste_offline_medido: no hay tiempos medidos comparables")
    return figures, skipped


def _table(headers, rows):
    head = "".join("<th scope='col'>" + escape(str(value)) + "</th>" for value in headers)
    body = "".join("<tr>" + "".join("<td>" + escape(str(value)) + "</td>" for value in row) + "</tr>" for row in rows)
    return "<div class='table-wrap' tabindex='0'><table><thead><tr>" + head + "</tr></thead><tbody>" + body + "</tbody></table></div>"


def render_html(summary, figures, source_links, skipped=()):
    baseline, participants, methods = _validate_summary(summary)
    classes = baseline["reference_support"]
    rows = []
    for name, item in [("V3 original", summary["baseline"])] + [(_name(row), row) for row in methods]:
        result = _metric(item)
        rows.append((name, _number(result.get("macro_f1"), percent=True), _number(result.get("sensitivity_AFIB"), percent=True),
                     _number(result.get("specificity"), percent=True), _number(result.get("precision_AFIB"), percent=True),
                     result["FP"], result["FN"], _number(result.get("coverage"), percent=True)))
    methods_table = _table(("Configuración", "Macro-F1", "Sensibilidad AFIB", "Especificidad", "PPV AFIB", "FP", "FN", "Cobertura"), rows)
    limits = list(dict.fromkeys([*LIMITS, *summary.get("limitations", [])]))
    limitation_html = "".join("<li>" + escape(str(value)) + "</li>" for value in limits)
    figure_html = "".join(
        "<figure><h3>" + escape(row["title"]) + "</h3><a href='" + escape(row["stem"], quote=True) + ".svg'>"
        "<img loading='lazy' src='" + escape(row["stem"], quote=True) + ".svg' alt='" + escape(row["title"], quote=True) + "'></a>"
        "<figcaption>" + escape(row["description"]) + " <a href='" + escape(row["stem"], quote=True) + ".svg'>SVG</a> · "
        "<a href='" + escape(row["stem"], quote=True) + ".png'>PNG</a></figcaption></figure>"
        for row in figures)
    source_html = "".join("<li><a href='" + escape(link, quote=True) + "'>" + escape(name) + "</a></li>" for name, link in source_links.items())
    participant_rows = []
    for method in methods:
        for participant, item in method["per_participant"].items():
            result = _metric(item)
            participant_rows.append((_name(method), participant, result["n"], result["FP"], result["FN"],
                                     _number(result.get("sensitivity_AFIB"), percent=True), _number(result.get("macro_f1"), percent=True)))
    participant_html = _table(("Configuración", "Participante", "Soportes", "FP", "FN", "Sensibilidad AFIB", "Macro-F1"), participant_rows)
    fold_rows = []
    for method in methods:
        for fold in method.get("folds", []):
            values = _metric(fold)
            fold_rows.append((_name(method), fold["id"], _number(values.get("macro_f1"), percent=True),
                              values.get("FP", "No estimable"), values.get("FN", "No estimable"),
                              json.dumps(dict(zip(fold.get("block_order", []), fold.get("weights") or [])), ensure_ascii=False)))
    fold_html = _table(("Configuración", "Repetición", "Macro-F1 de evaluación", "FP", "FN", "Pesos congelados"), fold_rows)
    eligibility = summary.get("eligible", [])
    conclusion = ("Ninguna combinación cumple todos los criterios prospectivos offline. Se conserva V3."
                  if not eligibility else "Hipótesis que cumplen los criterios offline: " + ", ".join(str(value) for value in eligibility)
                  + ". Esto no acredita un artefacto final ni su integración operativa.")
    skipped_html = "".join("<li>" + escape(value) + "</li>" for value in skipped)
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>E5-B · Comité de expertos: resultados archivados</title>
<style>
:root{{color-scheme:light;--ink:#152f40;--muted:#506574;--line:#c7d4dd;--accent:#075f78}}
*{{box-sizing:border-box}}body{{margin:0;background:#f0f4f7;color:var(--ink);font:16px/1.6 system-ui,sans-serif}}
main{{max-width:1240px;margin:auto;padding:32px}}header,section{{background:white;border:1px solid var(--line);border-radius:14px;margin-bottom:24px;padding:24px}}
h1{{font-size:clamp(1.8rem,4vw,2.8rem);line-height:1.15;margin:14px 0}}h2{{margin:0 0 14px}}h3{{line-height:1.35}}
.eyebrow{{font-weight:700;color:var(--accent);letter-spacing:.08em;font-size:.8rem}}.lead{{font-size:1.12rem}}
.facts{{display:flex;flex-wrap:wrap;gap:10px}}.facts span{{background:#e7f0f5;border-radius:7px;padding:8px 12px}}
a{{color:#005c78;text-underline-offset:3px}}a:focus-visible,[tabindex]:focus-visible{{outline:3px solid #b45a06;outline-offset:4px}}
nav{{display:flex;flex-wrap:wrap;gap:12px;margin-top:22px}}figure{{margin:24px 0;border-top:1px solid var(--line);padding-top:12px}}
img{{display:block;width:100%;height:auto}}figcaption{{color:var(--muted);font-size:.94rem}}.table-wrap{{overflow-x:auto;border:1px solid var(--line);border-radius:8px}}
table{{border-collapse:collapse;width:100%;font-size:.91rem}}th,td{{text-align:left;padding:10px;vertical-align:top;border-bottom:1px solid #e0e8ed}}
th{{background:#e7f0f5}}td:not(:first-child){{font-variant-numeric:tabular-nums}}td:last-child{{overflow-wrap:anywhere}}
.notice{{border-left:4px solid #b45a06;padding:12px 16px;background:#fff4e4}}code{{overflow-wrap:anywhere}}
@media(max-width:640px){{main{{padding:12px}}header,section{{padding:16px}}body{{font-size:15px}}.facts span{{flex:1 1 120px}}}}
@media print{{body{{background:white}}main{{max-width:none;padding:0}}section,header{{break-inside:avoid;border:none}}nav{{display:none}}}}
</style></head><body><main>
<header><div class="eyebrow">E5-B · REVISIÓN DE RESULTADOS EXPERIMENTALES ARCHIVADOS</div>
<h1>Cómo colaboran los expertos N/AFIB</h1><p class="lead">Comparación de conjuntos, calibración y ponderaciones sobre los mismos soportes ECG históricos.</p>
<div class="facts"><span><strong>{baseline['n']}</strong> soportes</span><span><strong>{len(participants)}</strong> participantes</span><span><strong>{classes['N']}</strong> N · <strong>{classes['AFIB']}</strong> AFIB</span><span>Segmentos de 10 s · rejilla histórica 10/10</span></div>
<nav aria-label="Secciones del informe"><a href="#resultado">Resultado</a><a href="#metricas">Métricas</a><a href="#figuras">Figuras</a><a href="#repeticiones">Repeticiones</a><a href="#participantes">Participantes</a><a href="#limites">Límites</a><a href="#fuentes">Evidencia</a></nav></header>
<section id="resultado"><h2>Resultado de la comparación</h2><p class="notice">{escape(conclusion)}</p>
<p>Los pesos se ajustaron únicamente con el bloque de ajuste de cada repetición. Esta tabla acumula las predicciones de sus respectivos bloques de evaluación; no representa un único predictor reajustado con todos los datos.</p>
<p>Una mayoría de opiniones, su masa de pesos y el score combinado son cantidades diferentes. La regla de las combinaciones nuevas es score &gt; 0,5; el empate produce N. V3 conserva su regla original.</p></section>
<section id="metricas"><h2>Métricas de evaluación exploratoria</h2>{methods_table}<p>PPV: precisión positiva AFIB. Las ausencias conservan el denominador. Las cifras de ajuste, calibradores y candidatos completos permanecen en los recibos enlazados.</p></section>
<section id="figuras"><h2>Figuras para memoria y presentación</h2>{figure_html}{('<p>Figuras no generadas por ausencia de datos:</p><ul>'+skipped_html+'</ul>') if skipped else ''}</section>
<section id="repeticiones"><h2>Dos repeticiones, dos ajustes distintos</h2>{fold_html}</section>
<section id="participantes"><h2>Resultados por participante</h2>{participant_html}</section>
<section id="limites"><h2>Alcance y límites</h2><ul>{limitation_html}</ul></section>
<section id="fuentes"><h2>Evidencia reproducible</h2><p>Los enlaces apuntan a los archivos originales locales. El recibo de esta revisión conserva sus hashes y los de las figuras generadas.</p><ul>{source_html}</ul><a href="report-receipt.json">Recibo de generación derivada</a></section>
</main></body></html>"""


def generate(run, destination, root=ROOT):
    root, run, destination = _safe_paths(run, destination, root)
    sources = {name: _sha(run / name) for name in SOURCE_FILES}
    summary = _json(run / "summary.json")
    _validate_summary(summary)
    destination.mkdir(parents=True, exist_ok=False)
    figures, skipped = _plot_results(summary, destination)
    links = {name: os.path.relpath(run / name, destination) for name in SOURCE_FILES}
    page = render_html(summary, figures, links, skipped)
    (destination / "informe_e5b.html").write_text(page, encoding="utf-8")
    _require(all(_sha(run / name) == digest for name, digest in sources.items()), "source_changed_during_render")
    outputs = {path.name: _sha(path) for path in sorted(destination.iterdir()) if path.is_file()}
    receipt = {"schema": "e5b.report.v1", "source_run": str(run.relative_to(root)),
               "sources_sha256": sources, "generator_sha256": _sha(Path(__file__)),
               "outputs_sha256": outputs, "figures": figures, "not_generated": skipped,
               "new_base_inferences": 0, "new_calibrations": 0,
               "scientific_input": "sealed_summary_only", "originals_unchanged": True}
    (destination / "report-receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    receipt = generate(args.run, args.output)
    print(json.dumps({"output": str(args.output), "figures": len(receipt["figures"]),
                      "new_base_inferences": 0, "new_calibrations": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
