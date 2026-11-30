#!/usr/bin/env python3
"""Standalone SVG/PNG figures from frozen E4 outputs; no inference or RAW reads."""
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / "private/e4-cadencia-afib"
OUT = ROOT / "artifacts/tfg/latencia_afib_e4"
STRIDES = ("10", "2", "1")
COLORS = {"10": "#245779", "2": "#007C83", "1": "#A3431C"}
RHYTHMS = {"N": "#168268", "AFIB": "#B72749", "NOD": "#7756A5"}


def load(name):
    return json.loads((PRIVATE / name).read_text())


def style():
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titleweight": "bold", "axes.labelcolor": "#243A49", "text.color": "#243A49",
        "axes.edgecolor": "#B2C2CC", "xtick.color": "#425664", "ytick.color": "#425664",
        "figure.facecolor": "white", "axes.facecolor": "white", "svg.fonttype": "none",
        "savefig.facecolor": "white"})


def save(fig, name, title, subtitle, footer):
    fig.suptitle(title, fontsize=20, fontweight="bold", x=.07, ha="left", y=.98)
    fig.text(.07, .925, subtitle, fontsize=11)
    fig.text(.07, .025, footer, fontsize=10, color="#526572")
    fig.subplots_adjust(top=.85, bottom=.14, left=.09, right=.96, hspace=.55, wspace=.32)
    for extension in ("svg", "png"):
        target = OUT / f"{name}.{extension}"
        if target.exists():
            raise FileExistsError(f"Do not overwrite figures silently: {target}")
        fig.savefig(target, dpi=190)
    plt.close(fig)


def timeline(data, frozen):
    fig, axes = plt.subplots(4, 1, figsize=(16, 9), sharex=True,
                             gridspec_kw={"height_ratios": [.8, 1, 1, 1]})
    references = frozen["sources"]["annotations"]["201"]
    for row in references:
        a, b = row["start_tick"] / 360, row["end_tick"] / 360
        label = row["label"].lstrip("(")
        axes[0].barh(.5, b-a, left=a, height=.6, color=RHYTHMS.get(label, "#737373"))
        axes[0].text((a+b)/2, .5, label, color="white", ha="center", va="center", fontweight="bold")
        for ax in axes[1:]:
            ax.axvspan(a, b, color=RHYTHMS.get(label, "#737373"), alpha=.07)
    axes[0].set_ylabel("Referencia", rotation=0, ha="right", va="center")
    axes[0].set_yticks([])
    delay = None
    for ax, stride in zip(axes[1:], STRIDES):
        policy = data["by_split"]["train"]["policies"][stride]
        record = next(r for r in policy["records"] if r["record_id"] == "201")
        for event in record["queue"]["events"]:
            if event["end_tick"] is None:
                continue
            prediction = event["prediction"]
            y = 1 if prediction == "AFIB" else 0 if prediction == "N" else -.5
            color = RHYTHMS.get(prediction, "#777777")
            end = event["end_tick"] / 360
            available = event["availability_seconds_simulated"]
            ax.plot([end, available], [y, y], color=color, lw=1)
            ax.scatter(end, y, marker="o", s=30, facecolors="white", edgecolors=color, zorder=3)
            ax.scatter(available, y, marker="|", s=150, color=color, zorder=4)
        ax.set_yticks([0, 1], ["N", "AFIB"])
        ax.set_ylim(-.55, 1.5)
        ax.set_ylabel(f"Salto {stride} s", fontweight="bold")
        ax.grid(axis="x", alpha=.15)
        if stride == "10":
            delay = next((e["nominal_window_delay_seconds"] for e in record["episode_rows"]
                          if e["nominal_window_delay_seconds"] is not None), None)
    axes[-1].set_xlim(450, 550)
    axes[-1].set_xlabel("Tiempo original del registro 201 (s)")
    axes[0].legend(handles=[Line2D([], [], marker="o", color="#526572", markerfacecolor="white", linestyle="none", label="Fin nominal de ventana"),
                           Line2D([], [], marker="|", markersize=14, color="#526572", linestyle="none", label="Disponibilidad simulada (incluye coste medido)")],
                   loc="upper center", bbox_to_anchor=(.5, 1.65), ncol=2, frameon=False, fontsize=10)
    note = f"Retraso nominal 10/10 reproducido: {delay:.6f} s." if delay is not None else "No se obtuvo una detección nueva durante el episodio en 10/10."
    save(fig, "01_tiempo_201", "Mismo contexto, distintas oportunidades de decisión",
         "V3 · 10 s de entrada · Train diagnóstico · Registro 201, un participante · NOD se conserva como ritmo distinto",
         note + " No es latencia clínica ni medición del navegador; los marcadores próximos pueden coincidir visualmente.")


def delays(data):
    policies = data["by_split"]["validation"]["policies"]
    ordered = policies["10"]["episode_rows"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 15), sharey=True)
    max_delay = max([e["delay_seconds_simulated"] or 0 for p in policies.values() for e in p["episode_rows"]] + [20])
    missing_x = max_delay * 1.12
    labels = [f"{e['record_id']} · {e['reference_start_tick']/360:.1f} s" for e in ordered]
    for ax, stride in zip(axes, STRIDES):
        episodes = {e["episode_id"]: e for e in policies[stride]["episode_rows"]}
        for i, base in enumerate(ordered):
            e = episodes[base["episode_id"]]
            if e["delay_seconds_simulated"] is not None:
                ax.scatter(e["delay_seconds_simulated"], i, color=COLORS[stride], marker="o" if e["onset_observed"] else "s", s=35)
            else:
                ax.scatter(missing_x, i, color="#AB2948" if not e["preexisting_positive"] else "#777777",
                           marker="x" if not e["preexisting_positive"] else "D", s=30)
        ax.axvline(missing_x-.04*max_delay, color="#B6C1C9", ls=":")
        ax.set_xlim(-1, missing_x+max_delay*.12)
        ax.set_title(f"Salto {stride} s")
        ax.grid(axis="y", alpha=.16)
        ax.set_xlabel("Retraso simulado (s)      Sin nueva detección")
    axes[0].set_yticks(range(len(labels)), labels, fontsize=9)
    axes[0].invert_yaxis()
    fig.legend(handles=[Line2D([], [], marker="o", color="#245779", ls="none", label="Detección nueva: comienzo observado"),
        Line2D([], [], marker="s", color="#245779", ls="none", label="Inicio no observado / censurado"),
        Line2D([], [], marker="x", color="#AB2948", ls="none", label="Sin detección nueva a tiempo"),
        Line2D([], [], marker="D", color="#777777", ls="none", label="Positivo preexistente, sin detección nueva")],
        ncol=2, loc="lower center", bbox_to_anchor=(.53,.055), frameon=False, fontsize=10)
    save(fig, "02_episodios_incluidos", "Los episodios omitidos también cuentan",
         "V3 · Validation reutilizada · 45 episodios AFIB, 2 participantes · Misma escala en las tres cadencias",
         "Disponibilidad simulada con costes offline medidos. Los positivos preexistentes no reciben retraso cero; consultar censura y tardanzas en el informe.")


def errors(data):
    policies = data["by_split"]["validation"]["policies"]
    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    x = np.arange(3)
    for ax, (metric, label) in zip(axes.flat[:2], [("macro_f1", "Macro-F1 por ventana pura"), ("afib_recall", "Sensibilidad AFIB por ventana pura")]):
        values = [policies[s]["windows"][metric] or 0 for s in STRIDES]
        ax.bar(x, values, color=[COLORS[s] for s in STRIDES], width=.6)
        ax.set_ylim(0, 1.08); ax.set_title(label)
        ax.set_xticks(x, [f"Salto {s} s" for s in STRIDES])
        for i, (s, value) in enumerate(zip(STRIDES, values)):
            ax.text(i, value+.025, f"{value:.4f}\nn={policies[s]['windows']['n_scored']}", ha="center", fontsize=10)
    ax = axes[1, 0]
    for i, s in enumerate(STRIDES):
        temporal = policies[s]["temporal"]
        ax.bar(i-.17, 100*(temporal["positive_burden_n"] or 0), width=.32, color=COLORS[s])
        ax.bar(i+.17, 100*(1-(temporal["coverage"] or 0)), width=.32, color="#ABBBC5")
    ax.set_title("Carga falsa y falta de cobertura temporal")
    ax.set_ylabel("% de puntos de la rejilla común de 1 s")
    ax.set_xticks(x, [f"Salto {s} s" for s in STRIDES])
    ax.legend(handles=[Patch(color="#245779", label="AFIB predicha durante N"), Patch(color="#ABBBC5", label="Sin resultado / todo el tiempo")], fontsize=9, frameon=False)
    ax = axes[1, 1]
    values = [policies[s]["temporal"]["false_alert_runs_per_hour_n"] or 0 for s in STRIDES]
    ax.bar(x, values, color=[COLORS[s] for s in STRIDES], width=.6)
    for i, value in enumerate(values): ax.text(i, value+.02, f"{value:.2f}", ha="center")
    ax.set_ylim(0, max(values+[1])*1.2); ax.set_title("Episodios de falso aviso por hora N")
    ax.set_xticks(x, [f"Salto {s} s" for s in STRIDES])
    save(fig, "03_errores_cobertura", "La cadencia se compara junto con errores y cobertura",
         "V3 · Validation reutilizada · 8 participantes; AFIB en 2 · Ventanas puras arriba, estado temporal simulado abajo",
         "Los soportes por ventana cambian con el salto. El denominador temporal es común; los avisos agrupan puntos contiguos, no ventanas independientes.")


def costs(data):
    policies = data["by_split"]["validation"]["policies"]
    fig, axes = plt.subplots(1, 3, figsize=(17, 7))
    x = np.arange(3)
    for offset, metric, label, alpha in [(-.18, "p50", "Mediana", 1), (.18, "p95", "P95", .55)]:
        values = [policies[s]["runtime"]["service_seconds_measured"][metric]*1000 for s in STRIDES]
        axes[0].bar(x+offset, values, width=.34, color=[COLORS[s] for s in STRIDES], alpha=alpha, label=label)
    axes[0].set_title("Operación completa offline, medida")
    axes[0].set_ylabel("Milisegundos"); axes[0].legend(frameon=False)
    axes[1].bar(x, [policies[s]["windows"]["planned_full"] for s in STRIDES], color=[COLORS[s] for s in STRIDES])
    axes[1].set_title("Oportunidades lógicas de análisis")
    axes[1].set_ylabel("Ventanas; reutilización offline acreditada")
    for i, s in enumerate(STRIDES):
        axes[1].text(i, policies[s]["windows"]["planned_full"]+200, str(policies[s]["windows"]["planned_full"]), ha="center")
    axes[1].set_ylim(0, 16500)
    axes[2].bar(x, [policies[s]["runtime"]["queue_max_waiting_simulated"] for s in STRIDES], color=[COLORS[s] for s in STRIDES])
    axes[2].axhline(8, color="#B72749", ls="--", label="Límite: 8 pendientes")
    axes[2].set_ylim(0, 9); axes[2].set_title("Cola simulada a velocidad 1×")
    axes[2].set_ylabel("Máximo de ventanas pendientes"); axes[2].legend(frameon=False, fontsize=9)
    for ax in axes: ax.set_xticks(x, [f"Salto {s} s" for s in STRIDES])
    run = data["run"]
    save(fig, "04_coste_y_cola", "Medición informática y simulación temporal, separadas",
         "V3 · CPU FP32 · Validation, 8 participantes · Coste de cada ventana única medido y reutilizado en las políticas",
         f"Campaña completa: {run['wall_seconds']:.1f} s de pared; {run['process_cpu_seconds']:.1f} s CPU; máximo RSS {run['peak_rss_kib']/1024:.0f} MiB. Sin transporte ni pintado medidos.")


def confusions(data):
    policies = data["by_split"]["validation"]["policies"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    for ax, stride in zip(axes, STRIDES):
        m = np.asarray(policies[stride]["windows"]["confusion"])
        fractions = m / np.maximum(m.sum(axis=1, keepdims=True), 1)
        ax.imshow(fractions, cmap="Blues", vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{m[i,j]}\n{100*fractions[i,j]:.1f}%", ha="center", va="center", fontsize=15,
                        color="white" if fractions[i,j] > .55 else "#243A49")
        ax.set_xticks([0, 1], ["N", "AFIB"]); ax.set_yticks([0, 1], ["N", "AFIB"])
        ax.set_xlabel("Predicción"); ax.set_ylabel("Referencia")
        ax.set_title(f"Salto {stride} s · Macro-F1 {policies[stride]['windows']['macro_f1']:.4f}")
    save(fig, "05_matrices_confusion", "Confusión N/AFIB sobre ventanas puras",
         "V3 · Contexto 10 s · Validation reutilizada, 8 participantes · Porcentajes normalizados por fila",
         "No incluye ritmos mixtos/otros como N. Los diferentes soportes y la dependencia de ventanas solapadas impiden interpretar esto como tres tests independientes.")


def main():
    style(); OUT.mkdir(parents=True, exist_ok=True)
    data, frozen = load("evaluation.json"), load("freeze.json")
    timeline(data, frozen); delays(data); errors(data); costs(data); confusions(data)
    guide = "# E4-A · Figuras para la memoria\n\nV3, contexto fijo de 10 s. Se compara el salto; la aplicación conserva 10/10.\n\n"
    for name, title in [("01_tiempo_201", "Recorrido 201, N→AFIB→NOD→N (train)"),
                        ("02_episodios_incluidos", "Episodios, detecciones y omisiones (validation)"),
                        ("03_errores_cobertura", "Errores, cobertura y falsos avisos"),
                        ("04_coste_y_cola", "Coste medido y cola simulada"),
                        ("05_matrices_confusion", "Matrices N/AFIB de ventanas puras")]:
        guide += f"- {title}: [SVG]({name}.svg) · [PNG]({name}.png)\n"
    guide += "\nValidation se reutilizó para desarrollar V3. Hay 8 participantes y solo 2 con AFIB; train se presenta aparte. Los retrasos de episodio y las colas son simulaciones 1× con coste offline medido, no latencia clínica ni del navegador.\n"
    guide += "\nDatos técnicos completos, casos fallidos y diario: `private/e4-cadencia-afib/`. Protocolo y resultados versionables: `docs/ml/e4_cadencia_*.md`.\n"
    (OUT / "README.md").write_text(guide)


if __name__ == "__main__":
    main()
