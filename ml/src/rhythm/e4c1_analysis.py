"""Exploratory length-transfer reports; no signal, checkpoint or predictor I/O.

Membership comes from the frozen manifest, never from prediction success.
Missing and failed jobs remain in coverage and operational denominators.
Fixtures exercise this module without pretrained networks or real records.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import statistics


LENGTHS = (5, 7, 10)
CLASSES = ("N", "AFIB")
FIGURE_CONTEXT = "Longitud de entrada: 5/7/10 s · salto común: 5 s"
FIGURE_LIMIT = "Piloto exploratorio · pesos entrenados con 10 s"


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def job_key(row):
    """Use the full manifest identity, never a shortened record-only cache key."""
    if not isinstance(row, dict):
        raise ValueError("job must be an object")
    length = row.get("length_seconds")
    if type(length) is not int or length not in LENGTHS:
        raise ValueError("unapproved length")
    if not isinstance(row.get("instant_id"), str) or not row["instant_id"]:
        raise ValueError("instant identity missing")
    return row["instant_id"], length


def pure_reference(row):
    reference = row.get("reference", {})
    if not isinstance(reference, dict):
        raise ValueError("reference must retain its disposition")
    label = reference.get("label")
    return label if reference.get("disposition") == "pure_binary" and label in CLASSES else None


def merge_results(manifest, results):
    """Strict one-to-one join: missing results become explicit unavailable rows.

    Annotation fields always come from the manifest. If a merged runner result
    repeats them, contradictions are errors rather than silently trusted labels.
    No unknown result may disappear by an inner join.
    """
    jobs = manifest.get("jobs")
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("empty manifest jobs")
    expected = {}
    instants = defaultdict(dict)
    for job in jobs:
        key = job_key(job)
        if key in expected:
            raise ValueError("duplicate manifest job")
        if job.get("split") not in (None, "validation", "technical"):
            raise ValueError("only authorized validation/technical jobs enter this report")
        if job.get("record_id") in ("201", "202") and job.get("group_id") != "mitdb_subject_201_202":
            raise ValueError("201/202 participant grouping changed")
        expected[key] = job
        instants[key[0]][key[1]] = job
    for instant_id, lengths in instants.items():
        if set(lengths) != set(LENGTHS):
            raise ValueError(f"missing planned length for instant {instant_id}")
        identity = {(row.get("record_id"), row.get("group_id"), row.get("end_tick")) for row in lengths.values()}
        if len(identity) != 1:
            raise ValueError("paired jobs do not share participant, record and end")
        labels = [pure_reference(lengths[length]) for length in LENGTHS]
        common = labels[0] if labels[0] is not None and len(set(labels)) == 1 else None
        if any(row.get("common_reference") != common for row in lengths.values()):
            raise ValueError("common cohort contradicts annotation-only membership")
    actual = {}
    for result in results:
        key = job_key(result)
        if key not in expected:
            raise ValueError("result outside frozen manifest")
        if key in actual:
            raise ValueError("duplicate result; repetitions require separate ledger records")
        job = expected[key]
        for name, value in job.items():
            if name in result and result[name] != value:
                raise ValueError(f"result identity mismatch: {name}")
        status = result.get("status")
        if status not in ("COMPLETED", "UNAVAILABLE", "FAILED", "PENDING", "RESERVED"):
            raise ValueError("unknown result status")
        if status == "COMPLETED" and result.get("predicted_class") not in CLASSES:
            raise ValueError("completed result needs binary prediction")
        if status != "COMPLETED" and result.get("predicted_class") is not None:
            raise ValueError("unavailable result must never be converted to N")
        actual[key] = result
    joined = []
    for key, job in expected.items():
        result = actual.get(key, {"status": "PENDING", "reason": "missing_result"})
        row = {**job, **result, "reference": job["reference"], "common_reference": job.get("common_reference")}
        row["available_prediction"] = row.get("predicted_class") if row["status"] == "COMPLETED" else None
        joined.append(row)
    return sorted(joined, key=lambda row: (row["instant_id"], row["length_seconds"]))


def metrics(rows):
    """Reference rows N/AFIB, prediction columns N/AFIB/unavailable.

    Operational one-vs-rest F1 includes a missing response in the FN of its true
    class. Selective metrics use answered rows only and are explicitly separate.
    Undefined ratios are None; F1 uses fixed labels with zero_division=0.
    """
    matrix = [[0, 0, 0], [0, 0, 0]]
    for row in rows:
        label = pure_reference(row)
        if label is None:
            raise ValueError("binary metrics received non-pure reference")
        prediction = row.get("available_prediction")
        if prediction not in (*CLASSES, None):
            raise ValueError("invalid prediction")
        matrix[CLASSES.index(label)][CLASSES.index(prediction) if prediction is not None else 2] += 1
    support = [sum(row) for row in matrix]
    answered_support = [sum(row[:2]) for row in matrix]

    def summarize(keep_unavailable):
        denominators = support if keep_unavailable else answered_support
        by_class = {}
        for index, name in enumerate(CLASSES):
            tp = matrix[index][index]
            fp = matrix[1-index][index]
            fn = denominators[index] - tp
            by_class[name] = {"support": denominators[index], "tp": tp, "fp": fp, "fn": fn,
                              "precision": ratio(tp, tp+fp), "recall": ratio(tp, denominators[index]),
                              "f1": 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.0}
        return {"n": sum(denominators), "by_class": by_class,
                "macro_f1": sum(row["f1"] for row in by_class.values()) / 2,
                "sensitivity_afib": by_class["AFIB"]["recall"],
                "precision_afib": by_class["AFIB"]["precision"],
                "specificity": by_class["N"]["recall"],
                "missing_reference_class": [name for name, n in zip(CLASSES, denominators) if not n]}

    total, answered = sum(support), sum(answered_support)
    return {"n": total, "answered": answered, "unavailable": total-answered,
            "coverage": ratio(answered, total), "class_order": list(CLASSES),
            "prediction_order": [*CLASSES, "unavailable"], "matrix": matrix,
            "reference_support": dict(zip(CLASSES, support)),
            "row_percent": [[ratio(100*count, n) for count in row] for row, n in zip(matrix, support)],
            "operational": summarize(True), "conditional_on_response": summarize(False)}


def percentile(values, fraction):
    ordered = sorted(values)
    if not ordered:
        return None
    position = (len(ordered)-1)*fraction
    lower = int(math.floor(position))
    upper = int(math.ceil(position))
    return ordered[lower] + (ordered[upper]-ordered[lower])*(position-lower)


def timing_summary(rows):
    fields = ("preparation_seconds", "inference_seconds", "total_seconds")
    output = {}
    for field in fields:
        values = []
        for row in rows:
            value = row.get(field)
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError("invalid measured duration")
            values.append(value)
        output[field] = {"measured_n": len(values), "missing_n": len(rows)-len(values),
                         "median": statistics.median(values) if values else None,
                         "p95": percentile(values, 0.95), "sum": math.fsum(values),
                         "maximum": max(values) if values else None}
    return output


def analyze(manifest, results):
    joined = merge_results(manifest, results)
    cohorts = {}
    for name in ("paired_common", "pure_per_length"):
        selected = [row for row in joined if (row.get("common_reference") in CLASSES
                    if name == "paired_common" else pure_reference(row) in CLASSES)]
        by_length = {}
        for length in LENGTHS:
            rows = [row for row in selected if row["length_seconds"] == length]
            summary = metrics(rows)
            summary["records"] = sorted({row.get("record_id") for row in rows if row.get("record_id") is not None})
            summary["groups"] = sorted({row.get("group_id") for row in rows if row.get("group_id") is not None})
            summary["by_record"] = {record: metrics([row for row in rows if row.get("record_id") == record])
                                    for record in summary["records"]}
            summary["by_group"] = {group: metrics([row for row in rows if row.get("group_id") == group])
                                   for group in summary["groups"]}
            by_length[str(length)] = summary
        if name == "paired_common":
            if len({tuple(by_length[str(length)]["reference_support"].values()) for length in LENGTHS}) != 1:
                raise ValueError("common cohort composition changed")
        cohorts[name] = by_length
    by_instant = defaultdict(list)
    for row in joined:
        by_instant[row["instant_id"]].append(row)
    paired = []
    for instant_id, rows in sorted(by_instant.items()):
        predictions = [row["available_prediction"] for row in rows]
        pure_errors = [row["length_seconds"] for row in rows if pure_reference(row) is not None
                       and row["available_prediction"] is not None and row["available_prediction"] != pure_reference(row)]
        paired.append({"instant_id": instant_id, "record_id": rows[0].get("record_id"),
                       "group_id": rows[0].get("group_id"), "end_tick": rows[0].get("end_tick"),
                       "common_reference": rows[0].get("common_reference"),
                       "discordant_predictions": len(set(predictions)) > 1,
                       "pure_error_lengths": pure_errors,
                       "unavailable_lengths": [row["length_seconds"] for row in rows if row["available_prediction"] is None],
                       "supports": rows})
    excluded = [row for row in joined if pure_reference(row) is None]
    cost = {str(length): timing_summary([row for row in joined if row["length_seconds"] == length]) for length in LENGTHS}
    return {"schema": "e4c1_length_analysis/1.0.0", "figure_context": FIGURE_CONTEXT,
            "figure_limit": FIGURE_LIMIT, "planned_jobs": len(joined), "planned_instants": len(paired),
            "status_counts": dict(Counter(row["status"] for row in joined)), "cohorts": cohorts,
            "excluded_binary_n_by_length": {str(length): sum(row["length_seconds"] == length for row in excluded) for length in LENGTHS},
            "excluded_binary": excluded, "rows": joined, "paired": paired,
            "discordant": [row for row in paired if row["discordant_predictions"]],
            "errors": [row for row in joined if pure_reference(row) is not None
                       and row["available_prediction"] is not None and row["available_prediction"] != pure_reference(row)],
            "failures": [row for row in joined if row["available_prediction"] is None], "cost": cost,
            "limits": ["selected_enriched_reused_validation_not_independent_test",
                       "weights_trained_on_10s_short_lengths_are_transfer",
                       "sparse_instants_no_episode_latency_or_hourly_rates",
                       "scores_not_clinical_probabilities",
                       "no_length_optimization_or_threshold_tuning"]}


def _percent(value, decimals=1):
    return "—" if value is None else f"{100*value:.{decimals}f} %"


def markdown_report(summary):
    lines = ["# E4-C1 · Resultados del piloto de transferencia", "", FIGURE_CONTEXT, "", FIGURE_LIMIT, "",
             f"Planificados: {summary['planned_instants']} instantes, {summary['planned_jobs']} soportes. "
             f"Estados: `{json.dumps(summary['status_counts'], ensure_ascii=False, sort_keys=True)}`.", "",
             "Los participantes se agrupan por su identidad original; las ventanas y los tres miembros no son personas independientes.", ""]
    for name, title in (("paired_common", "Cohorte pareada común: misma referencia pura"),
                        ("pure_per_length", "Cohorte pura por longitud: composición potencialmente distinta")):
        lines += [f"## {title}", "", "Métricas operativas: indisponibles permanecen en el denominador y no cuentan como aciertos.", "",
                  "| Entrada | n (N / AFIB) | Cobertura | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad |", "| --- | --- | --- | --- | --- | --- | --- |"]
        for length in LENGTHS:
            row = summary["cohorts"][name][str(length)]
            op, support = row["operational"], row["reference_support"]
            lines.append(f"| {length} s | {row['n']} ({support['N']} / {support['AFIB']}) | {_percent(row['coverage'])} | "
                         f"{op['macro_f1']:.4f} | {_percent(op['sensitivity_afib'])} | {_percent(op['precision_afib'])} | {_percent(op['specificity'])} |")
        lines += ["", "Condicionado a respuesta —solo subconjunto disponible—:", "",
                  "| Entrada | Respuestas / soportes | Macro-F1 | Sensibilidad AFIB | Precisión AFIB | Especificidad |", "| --- | --- | --- | --- | --- | --- |"]
        for length in LENGTHS:
            row = summary["cohorts"][name][str(length)]
            selective = row["conditional_on_response"]
            lines.append(f"| {length} s | {row['answered']} / {row['n']} | {selective['macro_f1']:.4f} | {_percent(selective['sensitivity_afib'])} | "
                         f"{_percent(selective['precision_afib'])} | {_percent(selective['specificity'])} |")
        lines.append("")
    lines += ["## Referencias mixtas, otras e indisponibilidades", "",
              f"Exclusiones de matriz binaria por longitud: `{json.dumps(summary['excluded_binary_n_by_length'], sort_keys=True)}`. "
              "Las referencias y resultados completos permanecen en el JSON técnico, sin convertir NOD/AFL/mixto en N.", "",
              f"Instantes con decisiones discordantes: {len(summary['discordant'])}. "
              f"Errores con referencia pura: {len(summary['errors'])}. "
              f"Resultados no disponibles: {len(summary['failures'])}.", "",
              "## Coste medido", "", "| Entrada | n preparación / inferencia | Preparación mediana (ms) | Inferencia mediana (ms) | Inferencia p95 (ms) | Inferencia total (s) |",
              "| --- | --- | --- | --- | --- | --- |"]
    for length in LENGTHS:
        row = summary["cost"][str(length)]
        prep, infer = row["preparation_seconds"], row["inference_seconds"]
        fmt = lambda value: "—" if value is None else f"{1000*value:.2f}"
        lines.append(f"| {length} s | {prep['measured_n']} / {infer['measured_n']} | {fmt(prep['median'])} | {fmt(infer['median'])} | {fmt(infer['p95'])} | {infer['sum']:.3f} |")
    lines += ["", "Tiempos de reloj monotónico del proceso: no incluyen adquisición, transporte ni actualización visual; no son retrasos clínicos. "
              "Métricas de instantes dispersos no permiten medir episodios por hora, rachas ni retrasos continuos.", "",
              "No hay entrenamiento por longitud ni selección de umbral. La reutilización de validación y la concentración de AFIB limitan la generalización. "
              "Este piloto no establece una longitud óptima ni eficacia clínica.", ""]
    return "\n".join(lines)


def render_figures(summary, destination):
    """Standard reproducible Matplotlib SVG/PNG; no generated illustrative data."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11, "svg.fonttype": "none",
                         "axes.spines.top": False, "axes.spines.right": False, "savefig.facecolor": "white"})
    palette = {5: "#007A8A", 7: "#4B59A8", 10: "#B15118"}

    def save(fig, stem, title):
        fig.suptitle(title, fontsize=17, fontweight="bold", y=.97)
        fig.text(.5, .91, FIGURE_CONTEXT, ha="center", fontsize=11, color="#243744")
        fig.text(.5, .035, FIGURE_LIMIT, ha="center", fontsize=11, color="#243744")
        fig.savefig(destination / f"{stem}.svg", metadata={"Date": None})
        fig.savefig(destination / f"{stem}.png", dpi=180)
        plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    fig.subplots_adjust(top=.80, bottom=.21, left=.08, right=.98, wspace=.35)
    for ax, length in zip(axes, LENGTHS):
        row = summary["cohorts"]["paired_common"][str(length)]
        data = np.array([[0 if value is None else value for value in values] for values in row["row_percent"]])
        ax.imshow(data, cmap="Blues", vmin=0, vmax=100, aspect="auto")
        for i in range(2):
            for j in range(3):
                value = row["row_percent"][i][j]
                pct = "—" if value is None else f"{value:.1f} %"
                ax.text(j, i, f"{row['matrix'][i][j]}\n{pct}", ha="center", va="center",
                        color="white" if data[i, j] > 55 else "#172C38", fontsize=12, fontweight="bold")
        ax.set_xticks(range(3), ["N", "AFIB", "No\ndisponible"])
        ax.set_yticks(range(2), [f"N\nn={row['reference_support']['N']}", f"AFIB\nn={row['reference_support']['AFIB']}"])
        ax.set_title(f"Entrada {length} s · n={row['n']}", pad=12)
        ax.set_xlabel("Predicción del ensemble")
        if length == 5:
            ax.set_ylabel("Referencia anotada")
    fig.text(.5, .11, "Misma cohorte y composición en las tres entradas · porcentajes por fila con indisponibles incluidos", ha="center", fontsize=10)
    save(fig, "01_matrices_pareadas", "Comparación de longitudes · matriz pareada común")

    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    fig.subplots_adjust(top=.78, bottom=.25, left=.07, right=.98, wspace=.18)
    names = ["macro_f1", "sensitivity_afib", "precision_afib", "specificity", "coverage"]
    labels = ["Macro-F1", "Sensibilidad\nAFIB", "Precisión\nAFIB", "Especificidad", "Cobertura"]
    for ax, cohort, title in zip(axes, ("paired_common", "pure_per_length"), ("Pareada: misma referencia", "Pura por longitud")):
        for offset, length in enumerate(LENGTHS):
            row = summary["cohorts"][cohort][str(length)]
            values = [row["coverage"] if name == "coverage" else row["operational"][name] for name in names]
            x = np.arange(len(names)) + (offset-1)*.24
            ax.bar(x, [float("nan") if value is None else value for value in values], width=.22, color=palette[length], label=f"{length} s · n={row['n']}")
        ax.set_ylim(0, 1.1)
        ax.set_xticks(range(len(names)), labels, fontsize=9)
        ax.set_title(title, pad=12)
        ax.grid(axis="y", alpha=.2)
        ax.set_axisbelow(True)
        ax.legend(loc="upper center", bbox_to_anchor=(.5, -.24), ncol=3, frameon=False, fontsize=9)
    axes[0].set_ylabel("Fracción · métricas operativas (fallos incluidos)")
    save(fig, "02_metricas_cobertura", "Rendimiento y cobertura · transferencia de pesos de 10 s")

    fig, axes = plt.subplots(1, 2, figsize=(13, 6))
    fig.subplots_adjust(top=.80, bottom=.23, left=.08, right=.97, wspace=.25)
    for ax, field, title in zip(axes, ("preparation_seconds", "inference_seconds"), ("Preparación por soporte", "Inferencia de los tres miembros")):
        medians = [summary["cost"][str(length)][field]["median"] for length in LENGTHS]
        p95 = [summary["cost"][str(length)][field]["p95"] for length in LENGTHS]
        values = [float("nan") if value is None else value*1000 for value in medians]
        ax.bar(range(3), values, color=[palette[length] for length in LENGTHS], width=.6)
        for i, (median, high, length) in enumerate(zip(medians, p95, LENGTHS)):
            if median is not None:
                ax.plot([i, i], [median*1000, high*1000], color="#243744", lw=2)
                ax.plot(i, high*1000, marker="_", color="#243744", ms=14)
                ax.annotate(f"{median*1000:.1f} ms", (i, high*1000), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=10)
        ax.set_xticks(range(3), [f"{length} s\nn={summary['cost'][str(length)][field]['measured_n']}" for length in LENGTHS])
        ax.set_title(title)
        ax.set_ylabel("Milisegundos · mediana y p95")
        ax.grid(axis="y", alpha=.2)
        ax.set_axisbelow(True)
        ax.margins(y=.25)
    fig.text(.5, .12, "CPU/FP32 · batch 1 · sin tiempo de adquisición, transporte ni refresco visual", ha="center", fontsize=10)
    save(fig, "03_coste_longitud", "Coste medido por longitud de entrada")

    candidates = summary["discordant"] or summary["paired"]
    examples = candidates[:4]
    fig, axes = plt.subplots(max(1, len(examples)), 1, figsize=(14, 2.6+2.2*max(1, len(examples))), squeeze=False)
    fig.subplots_adjust(top=.82, bottom=.13, left=.13, right=.97, hspace=.8)
    if not examples:
        axes[0, 0].text(.5, .5, "Sin instantes planificados", ha="center", transform=axes[0, 0].transAxes)
    for ax, example in zip(axes[:, 0], examples):
        tps = example["supports"][0].get("ticks_per_second", 360)
        end_s = example["end_tick"] / tps
        for i, row in enumerate(example["supports"]):
            length = row["length_seconds"]
            ax.barh(i, length, left=-length, height=.45, color=palette[length], alpha=.9)
            reference = row["reference"].get("label") or row["reference"].get("disposition", "sin referencia")
            prediction = row["available_prediction"] or "no disponible"
            score = row.get("ensemble_score")
            score_text = "—" if score is None else f"{score:.4f}"
            ax.text(.2, i, f"Ref.: {reference} · salida: {prediction} · score AFIB: {score_text}", va="center", fontsize=10)
        ax.axvline(0, color="#243744", lw=1.5)
        ax.set_xlim(-10.5, 11)
        ax.set_yticks(range(3), ["5 s", "7 s", "10 s"])
        ax.set_xticks([-10, -7, -5, 0], ["t−10", "t−7", "t−5", "t"])
        ax.set_title(f"Registro {example['record_id']} · final común t={end_s:g} s · soportes reales, preparación independiente", loc="left", fontsize=11)
        ax.invert_yaxis()
        ax.grid(axis="x", alpha=.15)
    title = "Soportes del mismo instante · decisiones discordantes" if summary["discordant"] else "Soportes del mismo instante · no hubo discordancias"
    save(fig, "04_soportes_mismo_final", title)
    readme = ["# Figuras E4-C1", "", FIGURE_CONTEXT, "", FIGURE_LIMIT, "",
              "Figuras generadas con Matplotlib a partir de los resultados del piloto; SVG editables y PNG a 180 dpi.", "",
              "- `01_matrices_pareadas`: mismas filas elegibles y composición de referencia en las tres longitudes; indisponibles en columna propia.",
              "- `02_metricas_cobertura`: métricas operativas y cobertura; se diferencia cohorte pareada de pura por longitud.",
              "- `03_coste_longitud`: latencias medidas del proceso, sin tiempo de adquisición/transporte/interfaz.",
              "- `04_soportes_mismo_final`: hasta cuatro primeros desacuerdos por ID estable; conserva referencias distintas por longitud. Si no hay desacuerdos, primeros instantes planificados.", "",
              "Los JSON técnicos completos, errores, exclusiones y todos los desacuerdos permanecen en `private/e4c1-longitudes/`, separados de esta carpeta de presentación. "
              "La muestra es enriquecida y reutiliza validación; no establece una longitud óptima ni eficacia clínica. Las entradas de 5/7 s son transferencia de pesos entrenados con 10 s.", ""]
    (destination / "README.md").write_text("\n".join(readme), encoding="utf-8")


def read_results(path):
    text = Path(path).read_text(encoding="utf-8")
    if text.lstrip().startswith("["):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--figures", type=Path)
    args = parser.parse_args(argv)
    summary = analyze(json.loads(args.manifest.read_text()), read_results(args.results))
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")
    (args.output / "README.md").write_text(markdown_report(summary), encoding="utf-8")
    if args.figures is not None:
        render_figures(summary, args.figures)
    print(json.dumps({"planned_instants": summary["planned_instants"], "planned_jobs": summary["planned_jobs"],
                      "statuses": summary["status_counts"], "discordant": len(summary["discordant"]),
                      "errors": len(summary["errors"]), "unavailable": len(summary["failures"])}))


if __name__ == "__main__":
    main()
