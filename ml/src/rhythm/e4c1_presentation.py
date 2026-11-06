"""Post-pilot matrix layout, from saved analysis only; no model or signal I/O.

The frozen scientific renderer remains unchanged. This public helper reproduces
its final matrix layout with the cohort footnote at y=.075 (previously .11).
It writes only a new directory and records scientific content separately from
rendered bytes. Matplotlib versions and SVG identifiers can change those bytes.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import platform


LENGTHS = (5, 7, 10)
TITLE = "Comparación de longitudes · matriz pareada común"
CONTEXT = "Longitud de entrada: 5/7/10 s · salto común: 5 s"
LIMIT = "Piloto exploratorio · pesos entrenados con 10 s"
FOOTNOTE = "Misma cohorte y composición en las tres entradas · porcentajes por fila con indisponibles incluidos"
STEM = "01_matrices_pareadas"


def canonical_sha256(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def matrix_content(summary):
    """Retain stored counts/percentages/order, rejecting incompatible summaries.

    This checks internal consistency; it does not replace the independent
    reconstruction from manifest/results. Source rows and selected examples
    are fingerprinted so a layout receipt cannot silently change their order.
    """
    if summary.get("schema") != "e4c1_length_analysis/1.0.0":
        raise ValueError("unsupported saved analysis schema")
    if summary.get("figure_context") != CONTEXT or summary.get("figure_limit") != LIMIT:
        raise ValueError("saved figure context or limitation changed")
    panels = []
    for length in LENGTHS:
        row = summary["cohorts"]["paired_common"][str(length)]
        if row["class_order"] != ["N", "AFIB"] or row["prediction_order"] != ["N", "AFIB", "unavailable"]:
            raise ValueError("reference or prediction order changed")
        matrix, percentages = row["matrix"], row["row_percent"]
        if len(matrix) != 2 or any(len(values) != 3 for values in matrix):
            raise ValueError("expected a 2 by 3 matrix")
        if len(percentages) != 2 or any(len(values) != 3 for values in percentages):
            raise ValueError("expected a 2 by 3 percentage matrix")
        if any(type(count) is not int or count < 0 for values in matrix for count in values):
            raise ValueError("counts must be nonnegative integers")
        support = {name: sum(values) for name, values in zip(("N", "AFIB"), matrix)}
        if row["reference_support"] != support or row["n"] != sum(support.values()):
            raise ValueError("stored reference support contradicts matrix")
        expected = [[100*count/sum(values) if sum(values) else None for count in values] for values in matrix]
        if percentages != expected:
            raise ValueError("stored row percentages contradict counts")
        panels.append({"length_seconds": length, "title": f"Entrada {length} s · n={row['n']}",
                       "matrix": deepcopy(matrix), "row_percent": deepcopy(percentages),
                       "reference_support": deepcopy(support),
                       "reference_labels": [f"N\nn={support['N']}", f"AFIB\nn={support['AFIB']}"],
                       "prediction_labels": ["N", "AFIB", "No\ndisponible"],
                       "cell_text": [[f"{count}\n{'—' if pct is None else f'{pct:.1f} %'}"
                                      for count, pct in zip(values, percents)]
                                     for values, percents in zip(matrix, percentages)]})
    if any(panel["reference_support"] != panels[0]["reference_support"] for panel in panels[1:]):
        raise ValueError("paired cohort composition differs by length")
    rows = summary.get("rows", [])
    examples = (summary.get("discordant") or summary.get("paired") or [])[:4]
    return {"title": TITLE, "context": CONTEXT, "limitation": LIMIT, "footnote": FOOTNOTE,
            "footnote_y": .075, "x_label": "Predicción del ensemble", "y_label": "Referencia anotada",
            "panels": panels, "source_summary_content_sha256": canonical_sha256(summary),
            "source_rows_sha256": canonical_sha256(rows),
            "source_support_order": [{name: deepcopy(row.get(name)) for name in
                                      ("instant_id", "length_seconds", "start_tick", "end_tick", "reference")}
                                     for row in rows],
            "example_order": [example["instant_id"] for example in examples],
            "examples_sha256": canonical_sha256(examples)}


def render_matrix(summary, destination, *, summary_sha256=None):
    """Create a fresh derivative directory; never overwrite previous evidence."""
    content = matrix_content(summary)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    import matplotlib
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    # Local context and an explicit canvas avoid modifying global plotting
    # settings or monkeypatching the frozen scientific renderer.
    with matplotlib.rc_context({"font.family": "DejaVu Sans", "font.size": 11,
                                "svg.fonttype": "none", "axes.spines.top": False,
                                "axes.spines.right": False, "savefig.facecolor": "white"}):
        fig = Figure(figsize=(15, 6))
        FigureCanvasAgg(fig)
        axes = fig.subplots(1, 3)
        fig.subplots_adjust(top=.80, bottom=.21, left=.08, right=.98, wspace=.35)
        for ax, panel in zip(axes, content["panels"]):
            data = [[0 if value is None else value for value in values] for values in panel["row_percent"]]
            ax.imshow(data, cmap="Blues", vmin=0, vmax=100, aspect="auto")
            for i in range(2):
                for j in range(3):
                    ax.text(j, i, panel["cell_text"][i][j], ha="center", va="center",
                            color="white" if data[i][j] > 55 else "#172C38", fontsize=12, fontweight="bold")
            ax.set_xticks(range(3), panel["prediction_labels"])
            ax.set_yticks(range(2), panel["reference_labels"])
            ax.set_title(panel["title"], pad=12)
            ax.set_xlabel(content["x_label"])
            if panel["length_seconds"] == 5:
                ax.set_ylabel(content["y_label"])
        fig.text(.5, content["footnote_y"], content["footnote"], ha="center", fontsize=10)
        fig.suptitle(content["title"], fontsize=17, fontweight="bold", y=.97)
        fig.text(.5, .91, content["context"], ha="center", fontsize=11, color="#243744")
        fig.text(.5, .035, content["limitation"], ha="center", fontsize=11, color="#243744")
        fig.savefig(destination / f"{STEM}.svg", metadata={"Date": None})
        fig.savefig(destination / f"{STEM}.png", dpi=180)
        fig.clear()
    (destination / "presentation-content.json").write_text(
        json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    outputs = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
               for path in sorted(destination.iterdir())}
    receipt = {"schema": "e4c1_presentation/1.0.0", "scope": "post-pilot layout only",
               "source_summary_sha256": summary_sha256,
               "source_summary_content_sha256": content["source_summary_content_sha256"],
               "helper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "python_version": platform.python_version(), "matplotlib_version": matplotlib.__version__,
               "layout_change": {"element": "cohort footnote", "from_y": .11, "to_y": .075},
               "new_trained_forwards": 0, "outputs_sha256": outputs,
               "binary_reproducibility": "not promised across library versions or SVG identifiers"}
    (destination / "presentation-receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return receipt


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", type=Path, required=True, help="existing saved analysis JSON")
    parser.add_argument("--output", type=Path, required=True, help="new derivative directory")
    parser.add_argument("--expected-summary-sha256", required=True, help="pin the existing input bytes")
    args = parser.parse_args(argv)
    source = args.summary.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    if digest != args.expected_summary_sha256:
        raise ValueError("saved summary SHA-256 mismatch")
    receipt = render_matrix(json.loads(source), args.output, summary_sha256=digest)
    print(json.dumps(receipt, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
