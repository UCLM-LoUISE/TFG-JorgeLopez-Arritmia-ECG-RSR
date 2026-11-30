#!/usr/bin/env python3
"""Render E4-A2 documents and SVG/PNG from an already evaluated, frozen plan.

No model, waveform, checkpoint or inference imports. This module does not select
windows or calculate predictions. Call generate(evaluation, plan, output_dir,
report_path), or supply the four explicit paths through the CLI.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import tempfile
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np


STRIDES = ("10", "8", "7", "5", "2", "1")
COLORS = {"10": "#245779", "8": "#697539", "7": "#7756A5", "5": "#306DB5",
          "2": "#007C83", "1": "#A3431C"}
RHYTHMS = {"N": "#168268", "AFIB": "#B72749", "NOD": "#7756A5", "UNKNOWN": "#7B858B"}
DISCLAIMER = "Exploratorio posterior a E4-A · Validation reutilizada · Sin inferencias nuevas · La aplicación conserva 10/10"
FIGURES = (
    ("01_metricas_ventana", "Métricas de ventanas puras y denominadores"),
    ("02_activaciones_episodios", "Todos los episodios: nuevas activaciones, positivos previos y ausencias"),
    ("03_cobertura_episodios", "Cobertura AFIB de cada episodio sobre la rejilla común"),
    ("04_tiempo_comun", "Carga falsa, cobertura y omisión temporal"),
    ("05_coste_heredado_cola", "Servicio heredado, oportunidades y cola simulada"),
    ("06_matrices_confusion", "Matrices N/AFIB con soportes distintos"),
    ("07_recorrido_201", "Caso train 201: N→AFIB→NOD→N"),
    ("08_recorrido_202", "Caso train 202: N→AFIB→N y errores conservados"),
)


def number(value, digits=3):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "sí" if value else "no"
    if isinstance(value, int):
        return str(value)
    return f"{float(value):.{digits}f}".replace(".", ",")


def percent(value, digits=2):
    return "—" if value is None else f"{number(100 * value, digits)} %"


def table(headers, rows):
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(map(cell, headers)) + " |",
                      "| " + " | ".join("---" for _ in headers) + " |"] +
                     ["| " + " | ".join(map(cell, row)) + " |" for row in rows])


def labelled(values):
    return "; ".join(f"{key}: {value}" for key, value in sorted(values.items())) or "ninguno"


def episode_label(row):
    rate = row["ticks_per_second"]
    return f"{row['record_id']} · {row['observed_start_tick'] / rate:.1f}–{row['observed_end_tick'] / rate:.1f} s"


def _validate(evaluation, plan):
    if evaluation["context_seconds"] != 10:
        raise ValueError("This presentation requires an unchanged 10-second context")
    if tuple(str(s) for s in evaluation["strides_seconds"]) != STRIDES:
        raise ValueError("Expected the frozen order 10/8/7/5/2/1")
    for split_name in ("validation", "train"):
        policies = evaluation["by_split"][split_name]["policies"]
        if set(policies) != set(STRIDES):
            raise ValueError("Missing or unexpected policy")
        expected_episodes = {row["episode_id"] for row in policies["10"]["episode_rows"]}
        for stride in STRIDES:
            policy = policies[stride]
            if policy["context_seconds"] != 10 or policy["stride_seconds"] != int(stride):
                raise ValueError("Policy metadata mismatch")
            if {row["episode_id"] for row in policy["episode_rows"]} != expected_episodes:
                raise ValueError("Policies have different episode cohorts")
            if {row["episode_id"] for row in policy["episode_descriptive_rows"]} != expected_episodes:
                raise ValueError("Descriptive episode rows are missing")
            for metric in ("windows", "temporal", "runtime", "episode_descriptives", "groups"):
                if metric not in policy:
                    raise ValueError(f"Missing required presentation input: {metric}")
    if not isinstance(plan, dict) or not plan:
        raise ValueError("An explicit nonempty plan is required")


def _style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.labelcolor": "#243A49", "text.color": "#243A49",
        "axes.edgecolor": "#B2C2CC", "xtick.color": "#425664", "ytick.color": "#425664",
        "figure.facecolor": "white", "axes.facecolor": "white", "svg.fonttype": "none",
        "savefig.facecolor": "white"})


def _save(fig, folder, name, title, subtitle, footer, *, top=.82, bottom=.14, left=.08, hspace=.56):
    fig.suptitle(title, x=.065, y=.98, ha="left", fontsize=19, fontweight="bold")
    fig.text(.065, .922, subtitle, fontsize=10)
    lines = textwrap.wrap(footer, 155)
    fig.text(.065, .025, "\n".join(lines), fontsize=9, color="#526572")
    fig.subplots_adjust(top=top, bottom=bottom, left=left, right=.96, hspace=hspace, wspace=.38)
    for suffix in ("svg", "png"):
        target = folder / f"{name}.{suffix}"
        if target.exists():
            raise FileExistsError(target)
        fig.savefig(target, dpi=180)
    plt.close(fig)


def _bars(ax, values, title, *, ylabel=None, percentage=False, labels=None, ceiling=None):
    x = np.arange(len(STRIDES))
    plotted = [np.nan if value is None else value * (100 if percentage else 1) for value in values]
    ax.bar(x, plotted, color=[COLORS[s] for s in STRIDES], width=.65)
    ax.set_xticks(x, [f"{s} s" for s in STRIDES])
    ax.set_title(title, fontsize=11, pad=12)
    if ylabel:
        ax.set_ylabel(ylabel)
    maximum = max([float(v) for v in plotted if math.isfinite(v)] + [1.0])
    top = ceiling if ceiling is not None else maximum * 1.24
    ax.set_ylim(0, top)
    for index, value in enumerate(plotted):
        if math.isfinite(value):
            label = labels[index] if labels else f"{value:.2f}"
            ax.annotate(label, (index, value), xytext=(0, 5), textcoords="offset points",
                        ha="center", va="bottom", fontsize=8.5)
        else:
            ax.text(index, .04 * top, "s/d", ha="center", color="#6B747A")
    ax.grid(axis="y", alpha=.12)
    ax.set_axisbelow(True)


def _window_metrics(policies, folder):
    fig, axes = plt.subplots(2, 3, figsize=(17, 10))
    metrics = (("macro_f1", "Macro-F1", False), ("afib_recall", "Sensibilidad AFIB", True),
               ("afib_precision", "Precisión AFIB", True), ("specificity", "Especificidad N", True),
               ("accuracy", "Exactitud", True), ("effective_eligible_coverage", "Cobertura de ventanas elegibles", True))
    for ax, (key, title, percentage) in zip(axes.flat, metrics):
        values = [policies[s]["windows"][key] for s in STRIDES]
        labels = [("s/d" if value is None else f"{value * (100 if percentage else 1):.{2 if percentage else 4}f}")
                  for value in values]
        _bars(ax, values, title, ylabel="%" if percentage else "0–1", percentage=percentage,
              labels=labels, ceiling=114 if percentage else 1.14)
    denominators = "; ".join(f"{s} s: {policies[s]['windows']['n_scored']}/{policies[s]['windows']['eligible_pure_n_afib']}"
                            for s in STRIDES)
    _save(fig, folder, "01_metricas_ventana", "Contexto fijo de 10 s: rendimiento y cobertura por salto",
          DISCLAIMER, "Ventanas puras puntuadas/elegibles: " + denominators +
          ". Los soportes cambian con el salto; las ventanas solapadas no son observaciones independientes.")


def _episodes(policies, folder):
    ordered = policies["10"]["episode_rows"]
    if not ordered:
        raise ValueError("No validation episodes to display")
    height = max(8, len(ordered) * .26 + 3.2)
    fig, ax = plt.subplots(figsize=(14, height))
    delays = [row["delay_seconds_simulated"] for p in policies.values() for row in p["episode_rows"]
              if row["delay_seconds_simulated"] is not None]
    vmax = max(delays + [1])
    cmap = plt.get_cmap("Blues")
    for column, stride in enumerate(STRIDES):
        rows = {row["episode_id"]: row for row in policies[stride]["episode_rows"]}
        for y, base in enumerate(ordered):
            row = rows[base["episode_id"]]
            delay = row["delay_seconds_simulated"]
            if delay is not None:
                ax.scatter(column, y, s=350, marker="s", color=cmap(.15 + .75 * delay / vmax), edgecolors="white")
                text = f"{delay:.1f}" + ("*" if row["preexisting_positive"] else "")
                ax.text(column, y, text, ha="center", va="center", fontsize=8.5,
                        color="white" if delay / vmax > .55 else "#243A49")
            elif row["preexisting_positive"]:
                ax.scatter(column, y, marker="D", s=60, color="#78838B")
            else:
                ax.scatter(column, y, marker="x", s=60, color="#B72749")
    labels = [episode_label(row) + (" †" if not row["onset_observed"] else "") +
              (" ‡" if row["range_end_censored"] else "") for row in ordered]
    ax.set_yticks(np.arange(len(ordered)), labels, fontsize=8.5)
    ax.set_xticks(range(6), [f"Salto {s} s" for s in STRIDES])
    ax.xaxis.tick_top()
    ax.set_xlim(-.55, 5.55)
    ax.set_ylim(len(ordered) - .5, -.5)
    ax.grid(axis="y", alpha=.14)
    ax.set_axisbelow(True)
    ax.spines[["bottom", "left"]].set_visible(False)
    fig.legend(handles=[Line2D([], [], marker="s", ls="none", color="#245779", label="Número: retraso de nueva activación (s), simulado"),
                        Line2D([], [], marker="D", ls="none", color="#78838B", label="AFIB previo; sin nueva activación"),
                        Line2D([], [], marker="x", ls="none", color="#B72749", label="Sin activación nueva a tiempo ni AFIB previo")],
               loc="lower center", bbox_to_anchor=(.56, .055), ncol=1, frameon=False, fontsize=9)
    _save(fig, folder, "02_activaciones_episodios", "Todos los episodios, incluidas las ausencias de activación",
          f"{len(ordered)} episodios · Contexto 10 s · Validation reutilizada · Métrica histórica de activación, no sensibilidad por episodio",
          "* Existía AFIB antes del inicio: el número puede reflejar una reactivación posterior, no un episodio nuevo. "
          "† Inicio no observado/desconocido. ‡ Censura final. Sin nueva activación no equivale automáticamente a falso negativo.",
          left=.28, top=.86, bottom=.15)

    fig, ax = plt.subplots(figsize=(14, height))
    values = []
    detail_maps = {s: {r["episode_id"]: r for r in policies[s]["episode_descriptive_rows"]} for s in STRIDES}
    for row in ordered:
        values.append([detail_maps[s][row["episode_id"]]["afib_temporal_coverage"] for s in STRIDES])
    matrix = np.asarray([[np.nan if v is None else 100 * v for v in row] for row in values])
    ax.imshow(np.ma.masked_invalid(matrix), cmap="YlGnBu", vmin=0, vmax=100, aspect="auto")
    for y, row in enumerate(ordered):
        for column, stride in enumerate(STRIDES):
            detail = detail_maps[stride][row["episode_id"]]
            value = matrix[y, column]
            marker = "" if detail["any_valid_afib_response"] else " ×"
            label = (f"{value:.0f}%" if math.isfinite(value) else "s/p") + marker
            ax.text(column, y, label, ha="center", va="center", fontsize=8.5,
                    color="white" if math.isfinite(value) and value >= 65 else "#243A49")
    ax.set_yticks(range(len(ordered)), labels, fontsize=8.5)
    ax.set_xticks(range(6), [f"Salto {s} s" for s in STRIDES])
    ax.xaxis.tick_top()
    _save(fig, folder, "03_cobertura_episodios", "Cuánto del episodio queda cubierto por una salida AFIB",
          f"{len(ordered)} episodios · Porcentaje de puntos de la rejilla original de 1 s con estado AFIB · Temporización simulada",
          "× No hubo respuesta AFIB válida con soporte solapado y disponible durante el episodio. "
          "s/p: sin puntos en la rejilla; no equivale a cero. N y ausencia de salida permanecen separados en el informe. "
          "† Inicio no observado/desconocido; ‡ censura final.", left=.28, top=.86, bottom=.12)


def _temporal(policies, folder):
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    _bars(axes[0, 0], [policies[s]["temporal"]["positive_burden_n"] for s in STRIDES],
          "AFIB predicha durante referencia N", percentage=True, ylabel="% de puntos N")
    _bars(axes[0, 1], [policies[s]["temporal"]["false_alert_runs_per_hour_n"] for s in STRIDES],
          "Rachas falsas por hora N muestreada", ylabel="Rachas / hora N")
    _bars(axes[1, 0], [policies[s]["temporal"]["coverage"] for s in STRIDES],
          "Cobertura temporal disponible", percentage=True, ylabel="% de puntos", ceiling=114)
    ax = axes[1, 1]
    denominators = [policies[s]["temporal"]["afib_samples"] for s in STRIDES]
    negative = [100 * policies[s]["temporal"]["afib_negative_samples"] / n if n else np.nan
                for s, n in zip(STRIDES, denominators)]
    missing = [100 * policies[s]["temporal"]["afib_unavailable_samples"] / n if n else np.nan
               for s, n in zip(STRIDES, denominators)]
    ax.bar(range(6), negative, color="#B72749", label="Estado N durante AFIB")
    ax.bar(range(6), missing, bottom=negative, color="#ABBBC5", label="Sin salida durante AFIB")
    ax.set_xticks(range(6), [f"{s} s" for s in STRIDES]); ax.set_ylabel("% de puntos AFIB")
    ax.set_title("AFIB con N o sin respuesta", fontsize=11, pad=12)
    ax.set_ylim(0, max([a + b for a, b in zip(negative, missing) if math.isfinite(a + b)] + [1]) * 1.65)
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    base = policies["10"]["temporal"]
    _save(fig, folder, "04_tiempo_comun", "Rapidez, falsas rachas y omisión temporal se valoran juntas",
          DISCLAIMER, f"Denominadores comunes: {base['sample_count']} puntos; N={base['n_samples']}; AFIB={base['afib_samples']}. "
          "Son puntos de una rejilla de 1 s, no una integración continua. Las rachas no son alarmas audibles reales.")


def _costs(policies, folder):
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    ax = axes[0, 0]
    for offset, quantile, alpha, label in ((-.19, "p50", 1, "Mediana"), (.19, "p95", .45, "P95")):
        values = [policies[s]["runtime"]["service_seconds_measured"][quantile] for s in STRIDES]
        ax.bar(np.arange(6) + offset, [np.nan if v is None else 1000 * v for v in values], width=.35,
               color=[COLORS[s] for s in STRIDES], alpha=alpha, label=label)
    max_height = max([patch.get_height() for patch in ax.patches if math.isfinite(patch.get_height())] + [1])
    ax.set_ylim(0, max_height * 1.35); ax.set_title("Servicio offline heredado, sin volver a medir", fontsize=11, pad=12)
    ax.set_ylabel("Milisegundos"); ax.set_xticks(range(6), [f"{s} s" for s in STRIDES]); ax.legend(frameon=False)
    _bars(axes[0, 1], [policies[s]["windows"]["planned_full"] for s in STRIDES],
          "Oportunidades lógicas de clasificación", ylabel="Ventanas previstas",
          labels=[str(policies[s]["windows"]["planned_full"]) for s in STRIDES])
    _bars(axes[1, 0], [policies[s]["runtime"]["queue_max_waiting_simulated"] for s in STRIDES],
          "Máximo de pendientes simulado a 1×", ylabel="Ventanas", ceiling=9,
          labels=[str(policies[s]["runtime"]["queue_max_waiting_simulated"]) for s in STRIDES])
    axes[1, 0].axhline(8, color="#B72749", ls="--", label="Límite: 8 pendientes")
    axes[1, 0].legend(frameon=False, fontsize=9)
    _bars(axes[1, 1], [policies[s]["runtime"]["queue_wait_seconds_simulated"]["p95"] for s in STRIDES],
          "Espera de cola P95 simulada", ylabel="Segundos")
    _save(fig, folder, "05_coste_heredado_cola", "Más clasificaciones no son más episodios ni CPU nueva medida",
          "Contexto 10 s · Un trabajador, ocho pendientes · Timeouts 8/30 s · Reutilización de costes de E4-A",
          "Las políticas seleccionan soportes ya calculados. Las mismas duraciones se reutilizan; no son nuevas medidas ni seis pruebas de carga. "
          "Colas y disponibilidad son simuladas; transporte, navegador y una sesión web densa no se midieron.")


def _confusions(policies, folder):
    fig, axes = plt.subplots(2, 3, figsize=(16, 11))
    for ax, stride in zip(axes.flat, STRIDES):
        window = policies[stride]["windows"]
        matrix = np.asarray(window["confusion"])
        totals = matrix.sum(axis=1, keepdims=True)
        fractions = np.divide(matrix, totals, out=np.zeros_like(matrix, dtype=float), where=totals > 0)
        ax.imshow(fractions, cmap="Blues", vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                label = f"{matrix[i, j]}\n{100 * fractions[i, j]:.1f}%" if totals[i, 0] else "0\nsin soporte"
                ax.text(j, i, label, ha="center", va="center", fontsize=12,
                        color="white" if fractions[i, j] > .55 else "#243A49")
        ax.set_xticks([0, 1], ["N", "AFIB"]); ax.set_yticks([0, 1], ["N", "AFIB"])
        ax.set_xlabel("Predicción"); ax.set_ylabel("Referencia")
        ax.set_title(f"Salto {stride} s · F1 macro {number(window['macro_f1'], 4)}\nn={window['n_scored']}", fontsize=10, pad=12)
    _save(fig, folder, "06_matrices_confusion", "Errores N/AFIB con sus soportes, sin ocultar ventanas excluidas",
          "Validation reutilizada · Contexto 10 s · Filas de referencia; porcentajes por fila · Ventanas íntegramente N o AFIB",
          "Los tamaños y la composición cambian con el salto. No se convierten ritmos mixtos, NOD, AFL, VT, P ni desconocidos en N. "
          "Una macro-F1 mayor no equivale a menor omisión por episodio.", top=.81, hspace=.68)


def _timeline(evaluation, plan, folder, record_id):
    policies = evaluation["by_split"]["train"]["policies"]
    records = {s: next(r for r in policies[s]["records"] if r["record_id"] == record_id) for s in STRIDES}
    base = records["10"]
    selection = base["selection"]
    rate = selection["ticks_per_second"]
    annotation_source = plan.get("annotations", plan.get("sources", {}).get("annotations"))
    if annotation_source is None:
        raise ValueError("Plan must contain inherited annotations, without reading annotation files")
    annotations = annotation_source[record_id]
    fig, axes = plt.subplots(7, 1, figsize=(16, 11), sharex=True, gridspec_kw={"height_ratios": [.8] + [1] * 6})
    for row in annotations:
        a, b = max(row["start_tick"], selection["start_tick"]) / rate, min(row["end_tick"], selection["end_tick"]) / rate
        if b <= a:
            continue
        label = (row.get("label") or "UNKNOWN").lstrip("(")
        color = RHYTHMS.get(label, "#737373")
        axes[0].barh(.5, b - a, left=a, height=.65, color=color)
        if b - a >= 3:
            axes[0].text((a + b) / 2, .5, label, ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        for ax in axes[1:]:
            ax.axvspan(a, b, color=color, alpha=.08)
    axes[0].set_yticks([]); axes[0].set_ylabel("Referencia", rotation=0, ha="right", va="center")
    for ax, stride in zip(axes[1:], STRIDES):
        temporal = records[stride]["temporal"]["samples"]
        times = [row["second"] for row in temporal]
        states = [1 if row["prediction"] == "AFIB" else 0 if row["prediction"] == "N" else -.5 for row in temporal]
        ax.step(times, states, where="post", color=COLORS[stride], linewidth=1.4)
        for row, y in zip(temporal, states):
            error = row["reference"] in ("N", "AFIB") and row["prediction"] in ("N", "AFIB") and row["reference"] != row["prediction"]
            if error:
                ax.scatter(row["second"], y, marker="x", s=17, color="#B72749", zorder=3)
        ax.set_yticks([-.5, 0, 1], ["s/s", "N", "AFIB"], fontsize=8)
        ax.set_ylim(-.8, 1.35); ax.set_ylabel(f"{stride} s", fontweight="bold", rotation=0, ha="right", va="center")
        ax.grid(axis="x", alpha=.13)
    axes[-1].set_xlim(selection["start_tick"] / rate, selection["end_tick"] / rate)
    axes[-1].set_xlabel(f"Reloj original del registro {record_id} (s)")
    axes[0].legend(handles=[Line2D([], [], marker="x", ls="none", color="#B72749", label="Punto N/AFIB incorrecto"),
                           Line2D([], [], color="#526572", label="Estado en rejilla de 1 s; s/s = sin salida")],
                   loc="upper center", bbox_to_anchor=(.5, 1.9), ncol=2, frameon=False, fontsize=9)
    name = "07_recorrido_201" if record_id == "201" else "08_recorrido_202"
    _save(fig, folder, name, f"Registro {record_id}: recorrido completo, errores incluidos",
          "Train diagnóstico · 201/202 pertenecen al mismo participante · Sin selección de política a partir de estos casos",
          "La referencia de fondo procede del manifiesto heredado. NOD se conserva como otro ritmo, no como N. "
          "Estados posteriores a disponibilidad simulada; no es un ECG nuevo ni una sesión web ejecutada. Calentamiento/fallos permanecen sin salida.",
          top=.81, bottom=.14, hspace=.55)


def _report(evaluation, plan, output_dir, report_path):
    sections = ["# E4-A2 · Cadencias intermedias con contexto de 10 segundos"]
    def add(text):
        sections.append(text.strip())
    policies = evaluation["by_split"]["validation"]["policies"]
    base = policies["10"]
    add("**Análisis exploratorio posterior a E4-A; usa predicciones y validation ya conocidas.** "
        "Se comparan saltos 10/8/7/5/2/1 s con el mismo contexto de 10 s, los mismos pesos, preparación y umbral. "
        "No se ejecutan nuevas inferencias, ni se modifica la conclusión histórica de E4-A. La aplicación conserva 10/10. "
        "Este estudio no alimenta V3 con 5, 7 u 8 segundos de señal.")
    add("## Qué se compara y con qué evidencia")
    add("Contexto es la duración de entrada; salto es la separación de inicios/finales consecutivos. "
        "Retraso es la diferencia entre inicio anotado y disponibilidad de una respuesta relevante. "
        "La frecuencia de clasificaciones no cuenta episodios distintos. La fase primaria es cero sobre el reloj original: "
        "`inicio = k × salto × ticks/s`, `fin = inicio + 10 × ticks/s`; solo se aceptan soportes completos dentro del alcance. "
        "Para 7/8 s, el primer final desde cero es 10 s, seguido de 17/18 s, respectivamente. No se reinicia el reloj en recortes ni episodios.")
    add(f"Validation contiene {base['record_count']} registros y {base['group_count']} participantes, con "
        f"{base['episodes']['total']} episodios AFIB en {base['episodes']['afib_group_count']} participantes. "
        "Train diagnóstico permanece separado; 201/202 son un único participante. No se abren test reservado, "
        "señales RAW, nuevas anotaciones, MQTT ni checkpoints. Las 48 repeticiones técnicas históricas no son nuevas ventanas de evaluación.")
    add("Los scores son salidas reales de la campaña E4-A, seleccionadas del archivo denso. Los costes por soporte "
        "también se heredan; no se han vuelto a medir. La cola y la disponibilidad son simulaciones a 1× con un trabajador, "
        "ocho pendientes y timeouts históricos de 8/30 s. Transporte, navegador y una sesión productiva densa no están medidos. "
        "Los dos fallos originales se mantienen como no disponibles donde su soporte pertenece a una política; un soporte faltante es MISSING, nunca N.")
    parity = evaluation.get("historical_parity", plan.get("historical_parity"))
    if parity is not None:
        add("### Paridad histórica acreditada\n\n```json\n" + json.dumps(parity, ensure_ascii=False, indent=2) + "\n```")
    else:
        add("La verificación de paridad histórica debe consultarse en el manifiesto de ejecución A2; "
            "este generador de presentación no declara una comprobación que no se haya suministrado.")
    add("## Ventanas puras y cobertura")
    add(table(["Salto", "Previstas", "Puras elegibles", "Puntuadas", "No disponibles", "MISSING", "Cobertura elegible", "[[TN,FP],[FN,TP]]"],
              [[f"{s} s", w["planned_full"], w["eligible_pure_n_afib"], w["n_scored"], w["unavailable"], w["missing"],
                percent(w["effective_eligible_coverage"]), json.dumps(w["confusion"])]
               for s in STRIDES for w in [policies[s]["windows"]]]))
    add(table(["Salto", "Macro-F1", "Sensibilidad AFIB", "Precisión AFIB", "Especificidad N", "Exactitud", "Soportes de referencia"],
              [[f"{s} s", number(w["macro_f1"], 4), percent(w["afib_recall"]), percent(w["afib_precision"]),
                percent(w["specificity"]), percent(w["accuracy"]), labelled(w["reference_support"])]
               for s in STRIDES for w in [policies[s]["windows"]]]))
    add("Solo puntúan ventanas íntegramente N o AFIB. Mixtas, NOD, AFL, VT, P y desconocidas no se convierten en N. "
        "El salto cambia cantidad y composición de ventanas; los errores absolutos no se comparan sin soportes. "
        "Una disminución de macro-F1 de 0,01 equivale a un punto porcentual en escala 0–100, no a un 1 % más de episodios omitidos ni a una pérdida clínicamente trivial.")
    add("## Tiempo común y rachas falsas")
    add(table(["Salto", "Puntos comunes", "Cobertura", "Puntos N", "AFIB durante N", "Carga N", "Rachas / hora N", "Oscilaciones N↔AFIB"],
              [[f"{s} s", t["sample_count"], percent(t["coverage"]), t["n_samples"], t["positive_on_n_samples"],
                percent(t["positive_burden_n"]), number(t["false_alert_runs_per_hour_n"]), t["class_oscillations"]]
               for s in STRIDES for t in [policies[s]["temporal"]]]))
    add(table(["Salto", "Puntos AFIB", "AFIB con N", "AFIB sin salida", "AFIB con N o sin salida", "Sin salida, todas referencias"],
              [[f"{s} s"] + [policies[s]["temporal"][key] for key in ("afib_samples", "afib_negative_samples", "afib_unavailable_samples", "afib_uncovered_or_negative_samples", "unavailable_samples")]
               for s in STRIDES]))
    add("Son puntos enteros del reloj original sobre una rejilla común de 1 s, no integración temporal exacta. "
        "Una racha falsa agrupa puntos consecutivos con referencia N y estado AFIB; no es una alarma audible real. "
        "Calentamiento, EOF, fallos y ausencia de respuesta conservan su efecto sobre cobertura.")
    add("## Episodios completos, activaciones y cobertura")
    add("La métrica histórica cuenta nuevas activaciones y puede incluir una reactivación tras un falso N "
        "dentro de un episodio ya positivo. **No es sensibilidad por episodio.** Los positivos anteriores al inicio "
        "no reciben retraso cero ni se consideran detección anticipada correcta. Se separan: activación histórica, "
        "alguna respuesta AFIB válida con soporte solapado y disponible dentro del episodio, y cobertura temporal AFIB.")
    add(table(["Salto", "Episodios", "Nueva activación", "Sin nueva", "Positivo previo", "Alguna respuesta AFIB válida", "Tardíos", "Censura final"],
              [[f"{s} s", p["episodes"]["total"], p["episodes"]["detected_new"], p["episodes"]["missed_new"],
                d["preexisting_positive_count"], d["any_valid_afib_response_count"], p["episodes"]["late"], p["episodes"]["range_end_censored"]]
               for s in STRIDES for p in [policies[s]] for d in [p["episode_descriptives"]]]))
    add(table(["Salto", "Inicios observados sin positivo previo", "Con respuesta oportuna", "Sin respuesta oportuna", "Retrasos n", "p50 simulado (s)", "p95 simulado (s)", "Máximo (s)"],
              [[f"{s} s", d["no_prior_positive_observed_onset_cohort_count"], d["no_prior_positive_detected_count"], d["no_prior_positive_missed_count"],
                delay["n"], number(delay["p50"]), number(delay["p95"]), number(delay["max"])]
               for s in STRIDES for d in [policies[s]["episode_descriptives"]] for delay in [d["delay_no_prior_positive_seconds_simulated"]]]))
    add("Las distribuciones de retraso condicionan a respuestas oportunas; las ausencias y el denominador aparecen "
        "al lado. La cohorte sin positivo previo puede cambiar entre políticas: no equivale a una comparación emparejada. "
        "No se excluyen episodios cortos, transiciones con otros ritmos, iniciales o censurados.")
    ordered = policies["10"]["episode_rows"]
    historic = {s: {r["episode_id"]: r for r in policies[s]["episode_rows"]} for s in STRIDES}
    descriptive = {s: {r["episode_id"]: r for r in policies[s]["episode_descriptive_rows"]} for s in STRIDES}
    detail = []
    for episode in ordered:
        cells = []
        for stride in STRIDES:
            old, desc = historic[stride][episode["episode_id"]], descriptive[stride][episode["episode_id"]]
            activation = number(old["delay_seconds_simulated"]) + " s" if old["delay_seconds_simulated"] is not None else "sin nueva"
            cells.append(f"{activation}; previo={number(desc['preexisting_positive'])}; salida={number(desc['any_valid_afib_response'])}; "
                         f"AFIB={desc['afib_positive_samples']}/{desc['sample_count']}; N={desc['n_samples']}; s/s={desc['unavailable_samples']}")
        flags = ("inicio observado" if episode["onset_observed"] else "inicio no observado/desconocido") + ("; censura final" if episode["range_end_censored"] else "")
        detail.append([episode_label(episode), flags] + cells)
    add("### Inventario de todos los episodios de validation\n\n" + table(["Episodio", "Condición"] + [f"{s} s" for s in STRIDES], detail))
    add("Cada celda conserva retraso histórico simulado, estado previo, alguna salida válida y puntos de la rejilla "
        "AFIB/N/sin salida. Si el episodio carece de puntos de rejilla, la proporción temporal es indefinida, no cero.")
    add("## Coste heredado y simulación operativa")
    add(table(["Salto", "Frecuencia lógica", "Servicio n", "p50 heredado (ms)", "p95 heredado (ms)", "Suma reutilizada (s)", "Máx. pendientes", "Espera p95 simulada (s)", "Estados simulados"],
              [[f"{s} s", f"{60 / int(s):.3f}/min", r["service_seconds_measured"]["n"],
                number(None if r["service_seconds_measured"]["p50"] is None else 1000 * r["service_seconds_measured"]["p50"]),
                number(None if r["service_seconds_measured"]["p95"] is None else 1000 * r["service_seconds_measured"]["p95"]),
                number(r["service_seconds_measured"]["sum"]), r["queue_max_waiting_simulated"], number(r["queue_wait_seconds_simulated"]["p95"]), labelled(r["simulated_job_status_counts"])]
               for s in STRIDES for r in [policies[s]["runtime"]]]))
    add("No se atribuyen estas sumas a CPU nueva medida ni a seis campañas ejecutadas. El servicio heredado incluye "
        "la sobrecarga de guardas y diario de E4-A; su continuación técnica modificó la espera SQLite y mantuvo dos fallos. "
        "La pausa de reparación no se simula como funcionamiento clínico continuo. Descartes, timeout, sesiones terminadas "
        "y respuestas tardías permanecen en los datos, sin ampliar límites para favorecer una política.")
    add("## Resultados por participante")
    rows = []
    for group_id in sorted(base["groups"]):
        for stride in STRIDES:
            g = policies[stride]["groups"][group_id]
            w, t = g["windows"], g["temporal"]
            both = all(sum(row) > 0 for row in w["confusion"])
            rows.append([group_id, ", ".join(g["record_ids"]), f"{stride} s", w["n_scored"], json.dumps(w["confusion"]),
                         number(w["macro_f1"], 4) if both else "— (una clase o ninguna)", percent(t["coverage"]),
                         f"{t['positive_on_n_samples']}/{t['n_samples']}", number(t["false_alert_runs_per_hour_n"]),
                         f"{t['afib_uncovered_or_negative_samples']}/{t['afib_samples']}"])
    add(table(["Grupo", "Registros", "Salto", "Puntuadas", "[[TN,FP],[FN,TP]]", "Macro-F1 binaria", "Cobertura", "AFIB/N", "Rachas/h N", "N o sin salida/AFIB"], rows))
    add("No se presenta macro-F1 como comparación binaria si solo existe una clase puntuada. Los soportes y "
        "matrices se conservan. AFIB se concentra en dos participantes; aumentar el número de ventanas no aumenta "
        "el número de personas ni permite una inferencia clínica independiente.")
    add("## Train diagnóstico: 201/202 y controles")
    rows = []
    for stride in STRIDES:
        for record in evaluation["by_split"]["train"]["policies"][stride]["records"]:
            w = record["windows"]
            rows.append([record["record_id"], record["group_id"], f"{stride} s", w["planned_full"], labelled(w["reference_support"]),
                         json.dumps(w["confusion"]), record["episodes"]["detected_new"], record["episodes"]["total"]])
    add(table(["Registro", "Grupo", "Salto", "Previstas", "Referencias", "[[TN,FP],[FN,TP]]", "Nuevas activaciones", "Episodios"], rows))
    add("201 contiene N→AFIB→NOD→N; 202 contiene N→AFIB→N. Comparten participante y no seleccionan la política. "
        "Los controles 100/210 y los alcances E2 permanecen intactos. Las figuras muestran errores y ausencia de salida; "
        "no convierten NOD en recuperación N ni el caso AFIB inicialmente presente en un inicio observado.")
    add("## Diferencias y frontera de compromisos")
    tradeoffs = evaluation.get("tradeoffs")
    if tradeoffs is not None:
        add("El bloque siguiente procede del cálculo descriptivo congelado para A2, sin sumar métricas con pesos. "
            "Una opción no dominada no es un ganador clínico ni una recomendación de activación.")
        metric_labels = {
            "macro_f1": ("Macro-F1", 100, "pp"), "afib_recall": ("Sensibilidad AFIB", 100, "pp"),
            "afib_precision": ("Precisión AFIB", 100, "pp"), "specificity": ("Especificidad", 100, "pp"),
            "effective_eligible_coverage": ("Cobertura elegible", 100, "pp"),
            "temporal_coverage": ("Cobertura temporal", 100, "pp"),
            "positive_burden_n": ("Carga AFIB sobre N", 100, "pp"),
            "false_alert_runs_per_hour_n": ("Rachas falsas / hora N", 1, "rachas/h"),
            "afib_negative_or_unavailable_fraction": ("AFIB con N o sin salida", 100, "pp"),
            "logical_opportunities": ("Oportunidades lógicas", 1, "ventanas"),
            "service_sum_seconds_reused": ("Suma de servicio heredado", 1, "s"),
            "service_p95_seconds_reused": ("Servicio P95 heredado", 1000, "ms"),
            "episodes_without_any_valid_afib": ("Episodios sin respuesta AFIB válida", 1, "episodios"),
            "prior_positive_episodes": ("Episodios con positivo previo", 1, "episodios"),
            "oscillations": ("Oscilaciones N↔AFIB", 1, "cambios"),
        }
        absolute_rows, relative_rows = [], []
        comparison_policies = tradeoffs["policies"]
        metrics = list(next(iter(comparison_policies.values()))["metrics"])
        for metric in metrics:
            title, scale, unit = metric_labels.get(metric, (metric, 1, "unidad original"))
            absolute, relative = [], []
            for stride in STRIDES[1:]:
                entry = comparison_policies[stride]["metrics"][metric]
                delta = entry["absolute_difference"]
                absolute.append("—" if delta is None else f"{delta * scale:+.3f}".replace(".", ","))
                rel = entry["relative_change_percent"]
                relative.append("—" if rel is None else f"{rel:+.2f} %".replace(".", ","))
            reference = next(iter(comparison_policies.values()))["metrics"][metric]["reference"]
            absolute_rows.append([f"{title} ({unit})", number(None if reference is None else reference * scale)] + absolute)
            relative_rows.append([title] + relative)
        add("### Diferencias absolutas frente a 10/10\n\n" + table(
            ["Medida / unidad de diferencia", "Referencia 10 s"] + [f"Δ {s} s" for s in STRIDES[1:]], absolute_rows))
        add("En medidas fraccionales, la referencia se expresa en escala 0–100 y las diferencias en puntos "
            "porcentuales (pp). El signo indica cambio, no beneficio: menos retraso o falsas rachas puede ser mejor, "
            "mientras que menos sensibilidad o cobertura puede ser peor.")
        add("### Diferencias relativas frente a 10/10\n\n" + table(
            ["Medida"] + [f"{s} s" for s in STRIDES[1:]], relative_rows))
        add("Una diferencia relativa sin denominador válido se mantiene como «—»; no se sustituye por cero. "
            "Los porcentajes relativos no son puntos porcentuales ni cambios en episodios clínicos.")
        if all("historical_matched" in comparison_policies[s] for s in STRIDES):
            matched_rows = []
            for stride in STRIDES:
                matched = comparison_policies[stride]["historical_matched"]
                reduction = matched["matched_delay_reduction_seconds_simulated"]
                matched_rows.append([f"{stride} s", len(matched["matched_onset_episodes"]),
                                     number(reduction["p50"]), number(reduction["p95"]),
                                     ", ".join(matched["gained_episode_ids"]) or "ninguna",
                                     ", ".join(matched["lost_episode_ids"]) or "ninguna"])
            add("### Activaciones históricas emparejadas frente a 10/10\n\n" + table(
                ["Salto", "Pares resueltos", "Reducción p50 (s)", "Reducción p95 (s)",
                 "Activaciones ganadas", "Activaciones perdidas"], matched_rows))
            add("Reducción = retraso de 10/10 menos retraso de la candidata; un signo negativo indica "
                "más retraso. Esta comparación conserva la definición histórica de nueva activación "
                "y sus reactivaciones; no se renombra como sensibilidad ni sustituye la cohorte común sin positivo previo.")
        frontier = tradeoffs["pareto"]
        nondominated = [str(s) for s in frontier["non_dominated"]]
        add("**Opciones no dominadas según las dimensiones prefijadas:** " + ", ".join(f"10/{s}" for s in nondominated) + ". " +
            ("Las seis opciones permanecen en la frontera: este análisis no selecciona una única cadencia." if set(nondominated) == set(STRIDES)
             else "Pertenecer a la frontera expresa un compromiso descriptivo, no una autorización de activación."))
        add(table(["Salto", "Dominado por"], [[f"{s} s", ", ".join(map(str, frontier["dominated_by"].get(s, []))) or "ninguna"] for s in STRIDES]))
        add("Regla aplicada: " + frontier["rule"] + "\n\n" + table(
            ["Dimensión", "Dirección preferida"], [[key, value] for key, value in frontier["directions"].items()]))
        cohort = frontier["common_no_prior_onset_episode_ids"]
        excluded = frontier["excluded_episode_ids"]
        add(f"La comparación de retraso usa una cohorte común de {len(cohort)} episodios con inicio observado "
            "y sin AFIB previa en ninguna política. Cada episodio es una dimensión independiente: una omisión "
            "se ordena como peor que una detección, sin fabricar un retraso numérico. No se escogen solo pares favorables.\n\n"
            "Incluidos: " + (", ".join(f"`{item}`" for item in cohort) or "ninguno") + ".\n\n"
            "Fuera de esta cohorte de retraso: " + (", ".join(f"`{item}`" for item in excluded) or "ninguno") +
            ". Todos siguen presentes en los inventarios de episodios y cobertura anteriores.")
        reasons = frontier.get("excluded_episode_reasons", {})
        if set(reasons) != set(excluded):
            raise ValueError("Missing or unexpected reasons for excluded delay-cohort episodes")
        if excluded:
            add("### Motivo de exclusión de la cohorte común de retraso\n\n" + table(
                ["Episodio", "Inicio no observado: políticas", "AFIB previa: políticas"],
                [[identifier,
                  ", ".join(f"{s} s" for s in reasons[identifier]["onset_not_observed"]) or "ninguna",
                  ", ".join(f"{s} s" for s in reasons[identifier]["prior_positive_policies"]) or "ninguna"]
                 for identifier in excluded]))
            add("La exclusión solo afecta a la comparación emparejada del retraso desde un inicio observado "
                "sin positivo previo en las seis políticas. No elimina el episodio de los resultados, "
                "de su cobertura temporal ni de la tabla completa; tampoco convierte una activación previa en acierto.")
        if all("cohort_delays" in comparison_policies[s] for s in STRIDES):
            cohort_maps = {s: dict(zip(comparison_policies[s]["cohort_delays"]["episode_ids"],
                                       comparison_policies[s]["cohort_delays"]["delays_seconds_simulated"]))
                           for s in STRIDES}
            if any(set(values) != set(cohort) for values in cohort_maps.values()):
                raise ValueError("Presentation received inconsistent common delay cohorts")
            delay_rows = [[identifier] + [number(cohort_maps[s][identifier]) + " s"
                                          if cohort_maps[s][identifier] is not None else "sin respuesta oportuna"
                                          for s in STRIDES] for identifier in cohort]
            add("### Retrasos de cada episodio de la cohorte común\n\n" +
                (table(["Episodio"] + [f"{s} s" for s in STRIDES], delay_rows)
                 if delay_rows else "No existe una cohorte común identificable; no se fabrica una comparación de retrasos."))
    else:
        add("La tabla de diferencias y frontera de compromisos se entrega en la salida específica del ejecutor A2. "
            "Este generador no inventa un ranking cuando no recibe ese bloque.")
    add("La regla conservadora histórica de E4-A no se cambia retrospectivamente. A2 pregunta qué ganancias y "
        "pérdidas conviene discutir con Roberto y Carlos; no impone márgenes clínicos, pesos arbitrarios ni deriva "
        "una pérdida aceptable de un objetivo académico de macro-F1. Validation reutilizada no acredita equivalencia, "
        "no inferioridad clínica, generalización a personas nuevas ni reducción de mortalidad.")
    add("## Un futuro contexto de 5/7/8 s sería otro experimento")
    add("La inspección estática de [OwnRhythmNet.forward](../../ml/src/rhythm/own_model.py) confirma que "
        "el contrato actual exige tensores finitos `float32` de forma `(B, 3600, 1)`, con `B ≥ 1`. "
        "En [own_preparation._finish](../../ml/src/rhythm/own_preparation.py), la rejilla debe tener "
        "exactamente 3600 muestras finitas y la salida normalizada es `(3600, 1)` en `float32`. "
        "Contextos de 5/7/8 s a 360 Hz tendrían 1800/2520/2880 muestras: son rechazados por el contrato "
        "actual. Esta conclusión procede de leer las guardas; no se cargaron pesos ni se ejecutaron "
        "nuevos forwards para comprobarla.")
    add("Probar duraciones menores requeriría un cambio explícito de arquitectura, preparación y contrato, "
        "sin estirar el reloj ni rellenar con señal inventada o futura. Aceptar una longitud distinta no garantiza rendimiento de "
        "pesos entrenados con 10 s. Transferencia, ajuste o reentrenamiento exigirían protocolo independiente, "
        "particiones, semillas y presupuesto. Para aislar contexto se mantendría un salto común: 5/5 frente "
        "a 10/10 cambiaría ambos factores. No se ejecutó ese estudio aquí.")
    add("## Figuras, reproducción y límites")
    figure_rows = []
    for name, title in FIGURES:
        base_link = Path(os.path.relpath(output_dir / name, report_path.parent)).as_posix()
        figure_rows.append([title, f"[SVG]({base_link}.svg)", f"[PNG]({base_link}.png)"])
    add(table(["Figura local", "Vectorial", "Imagen"], figure_rows))
    add("La carpeta visual contiene SVG, PNG y guía; los manifiestos y datos técnicos permanecen en la carpeta "
        "privada A2. Los enlaces son locales: un clon sin artefactos debe regenerarlos desde sus entradas autorizadas. "
        "El generador versionable no depende de auxiliares privados no entregados y rechaza sobrescribir resultados.")
    add("```bash\n.venv-ritmos/bin/python -B scripts/e4a2_presentacion.py \\\n  --evaluation /ruta/explicita/evaluation.json \\\n  --plan /ruta/explicita/plan.json \\\n  --output-dir /ruta/nueva/figuras \\\n  --report-path /ruta/nueva/resultados.md\n```\n\n"
        "Estos comandos solo presentan una evaluación ya calculada; no sustituyen la auditoría, congelación ni "
        "verificación de paridad que realiza el ejecutor A2. La reproducción no requiere ejecutar freeze/run/report "
        "de E4-A ni reabrir la campaña de inferencia.")
    add("Este documento no altera pesos, umbral, preparación, FC/R-R, mosaico, E1/E2/E3 ni frontend/backend. "
        "No activa una cadencia, ni crea commit, push, PR o merge. Los tiempos de episodio y cola son simulados; "
        "las ventanas correlacionadas y la reutilización de validation limitan la interpretación. El análisis primario "
        "usa fase cero; no se ejecutó un barrido secundario de fases.")
    return "\n\n".join(sections) + "\n"


def generate(evaluation, plan, output_dir, report_path):
    """Generate all presentation outputs once from supplied in-memory results."""
    output_dir, report_path = Path(output_dir).resolve(), Path(report_path).resolve()
    if output_dir.exists() or report_path.exists():
        raise FileExistsError("Output directory and report must both be new paths")
    _validate(evaluation, plan)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    _style()
    policies = evaluation["by_split"]["validation"]["policies"]
    with tempfile.TemporaryDirectory(prefix="e4a2-presentation-", dir=output_dir.parent) as temporary:
        folder = Path(temporary) / "figures"
        folder.mkdir()
        _window_metrics(policies, folder)
        _episodes(policies, folder)
        _temporal(policies, folder)
        _costs(policies, folder)
        _confusions(policies, folder)
        _timeline(evaluation, plan, folder, "201")
        _timeline(evaluation, plan, folder, "202")
        report = _report(evaluation, plan, output_dir, report_path)
        guide = "# E4-A2 · Figuras de cadencias intermedias\n\n" + DISCLAIMER + ".\n\n"
        guide += "\n".join(f"- {title}: [SVG]({name}.svg) · [PNG]({name}.png)" for name, title in FIGURES)
        guide += "\n\nContexto fijo 10 s; saltos 10/8/7/5/2/1 s, fase 0. Costes heredados de E4-A; "
        guide += "disponibilidad y colas simuladas. Train 201/202 es diagnóstico y comparte participante. "
        guide += f"Los {policies['10']['episodes']['total']} episodios de la población principal se conservan, incluidos positivos previos, ausencias y censura.\n"
        (folder / "README.md").write_text(guide, encoding="utf-8")
        if output_dir.exists() or report_path.exists():
            raise FileExistsError("Another writer created a destination during rendering")
        with report_path.open("x", encoding="utf-8") as stream:
            stream.write(report)
        shutil.move(str(folder), str(output_dir))
    return {"output_dir": str(output_dir), "report_path": str(report_path), "figure_pairs": len(FIGURES),
            "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(), "new_forward_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluation", required=True, type=Path)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--report-path", required=True, type=Path)
    args = parser.parse_args()
    if args.output_dir.exists() or args.report_path.exists():
        parser.error("Use new explicit output paths; overwriting is forbidden")
    with args.evaluation.open() as stream:
        evaluation = json.load(stream)
    with args.plan.open() as stream:
        plan = json.load(stream)
    print(json.dumps(generate(evaluation, plan, args.output_dir, args.report_path), indent=2))


if __name__ == "__main__":
    main()
