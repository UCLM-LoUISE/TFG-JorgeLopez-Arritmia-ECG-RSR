#!/usr/bin/env python3
"""Caracterización offline de #93; entradas privadas intactas, salidas en ml/reports."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import platform

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy
from scipy.signal import lombscargle

ROOT = Path(__file__).resolve().parents[3]
GAP_MS = 15
WINDOW_MS = 12000
FREQUENCIES = np.arange(10, 1601, dtype=float) / 20  # 0.5–80 Hz, paso 0.05.
DIAGNOSTICS = ("dropped_samples", "queue_capacity", "queue_depth", "queue_high_watermark",
               "free_heap_bytes", "oldest_sample_age_ms", "last_publish_duration_ms",
               "max_publish_duration_ms", "max_sample_gap_ms")


def sha256(path):
    """Identifica bytes de una entrada sin publicarlos ni modificarlos."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stats(values):
    """Resume con percentiles lower (floor((N-1)*p)), como la evidencia de #84."""
    a = np.asarray(values, dtype=float)
    if not a.size:
        return None
    return {"n": int(a.size), "mean": float(a.mean()), "std_population": float(a.std()),
            **{key: float(np.quantile(a, q, method="lower")) for key, q in
               (("min", 0), ("p01", .01), ("p25", .25), ("median", .5),
                ("p75", .75), ("p95", .95), ("p99", .99), ("max", 1))}}


def continuous_runs(times, indices):
    """Devuelve rangos de filas [a,b); no une saltos de índice ni dt >15 ms."""
    t, ix = np.asarray(times), np.asarray(indices)
    if len(t) < 2 or len(t) != len(ix):
        raise ValueError("Se requieren al menos dos muestras y vectores compatibles.")
    dt, di = np.diff(t), np.diff(ix)
    if np.any(dt <= 0) or np.any(di <= 0):
        raise ValueError("Reinicio, rollover, duplicado o desorden: analizar otra época, no ordenar/reparar.")
    cuts = np.flatnonzero((dt > GAP_MS) | (di != 1)) + 1
    edges = np.r_[0, cuts, len(t)]
    return [(int(a), int(b)) for a, b in zip(edges[:-1], edges[1:])]


def load_capture(session):
    """Valida RAW/CSV/metadata y conserva diagnósticos de lote separados de muestras."""
    raw = ROOT / f"ml/data/real/raw/subject_001/{session}/captura_mqtt_original.txt"
    meta = ROOT / f"ml/data/real/metadata/subject_001/{session}.json"
    csv_path = ROOT / f"ml/data/real/processed/subject_001/{session}/samples.csv"
    batches = []
    for number, line in enumerate(raw.read_text().splitlines(), 1):
        try:
            batch = json.loads(line)
            if batch["type"] != "ecg_batch" or not batch["samples"]:
                raise ValueError("Se esperaba lote no vacío.")
            for key in DIAGNOSTICS:
                if type(batch[key]) is not int or batch[key] < 0:
                    raise ValueError(f"Diagnóstico inválido: {key}")
            for sample in batch["samples"]:
                for key in ("sample_index", "time_ms", "value"):
                    if type(sample[key]) is not int or sample[key] < 0:
                        raise ValueError(f"Muestra inválida: {key}")
            batches.append(batch)
        except (ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"{session}, línea {number}: {exc}") from exc
    if not batches:
        raise ValueError("Captura vacía.")
    for key in ("device_id", "session_id", "subject_id", "source", "lead", "protocol",
                "acquisition_sampling_rate_hz", "publish_interval_ms", "queue_capacity"):
        if len({b[key] for b in batches}) != 1:
            raise ValueError(f"Cambio de contexto en {key}; no mezclar épocas.")
    if batches[0]["acquisition_sampling_rate_hz"] != 200:
        raise ValueError("El umbral 15 ms de esta revisión presupone objetivo nominal 200 Hz.")
    samples = [s for b in batches for s in b["samples"]]
    t, ix, y = (np.array([s[k] for s in samples]) for k in ("time_ms", "sample_index", "value"))
    runs = continuous_runs(t, ix)
    metadata = json.loads(meta.read_text())
    if metadata["session_id"] != session or metadata["capture"]["valid_messages"] != len(samples):
        raise ValueError("Metadata de otra captura o número de muestras diferente.")
    expected = dict(first_sample_index=int(ix[0]), last_sample_index=int(ix[-1]),
                    first_time_ms=int(t[0]), last_time_ms=int(t[-1]))
    if metadata["sample_range"] != expected or metadata["capture"]["total_lines_received"] != len(batches):
        raise ValueError("Metadata y RAW discrepan en rango o lotes.")
    with csv_path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != len(samples) or any(
            tuple(float(r[k]) for k in ("sample_index", "time_ms", "value")) !=
            (s["sample_index"], s["time_ms"], s["value"]) for r, s in zip(rows, samples)):
        raise ValueError("CSV y RAW no coinciden muestra a muestra.")
    if any(r["session_id"] != session for r in rows):
        raise ValueError("Identidad de sesión CSV incorrecta.")
    if np.any(np.diff([b["dropped_samples"] for b in batches]) < 0):
        raise ValueError("Contador de descartes decreciente: no restar atravesando reinicios.")
    provenance = {"session": session, "role": "principal" if session == "session_016" else "contraste",
                  "raw_sha256": sha256(raw), "csv_sha256": sha256(csv_path), "metadata_sha256": sha256(meta),
                  "capture": metadata["capture"], "payload_session_id": batches[0]["session_id"],
                  "nominal_hz": 200, "units": "ADC sin calibrar", "firmware_build_id": None}
    return batches, t, ix, y, runs, provenance


def select_segments(t, runs):
    """Elige hasta tres tramos de 12 s próximos a 20/50/80 %; no mira amplitud/espectro."""
    selected = []
    for fraction in (.2, .5, .8):
        target = t[0] + fraction * (t[-1] - t[0])
        candidates = []
        for a, b in runs:
            if t[b - 1] - t[a] < WINDOW_MS:
                continue
            start = np.clip(target - WINDOW_MS / 2, t[a], t[b - 1] - WINDOW_MS)
            left = max(a, int(np.searchsorted(t, start)))
            right = min(b, int(np.searchsorted(t, start + WINDOW_MS, side="right")))
            if any(left < old_b and right > old_a for _, old_a, old_b in selected):
                continue
            if right - left < 3:
                continue
            distance = abs((t[left] + t[right - 1]) / 2 - target)
            candidates.append((distance, left, right))
        if candidates:
            _, a, b = min(candidates)
            selected.append((fraction, a, b))
    return selected


def spectrum(t_ms, values):
    """Periodograma LS normalizado sobre tiempos originales; no PSD ni interpolación."""
    t = (np.asarray(t_ms) - t_ms[0]) / 1000
    y = np.asarray(values, dtype=float)
    if len(t) < 3 or np.any(np.diff(t) <= 0) or np.any(np.diff(t) > GAP_MS / 1000 + 1e-9):
        raise ValueError("Espectro exige tramo continuo y tiempos crecientes.")
    # Retirada de tendencia lineal exclusivamente analítica; RAW siempre se conserva.
    coefficients = np.polyfit(t, y, 1)
    residual = y - np.polyval(coefficients, t)
    if np.var(residual) < 1e-20:
        return np.zeros_like(FREQUENCIES), {"peak_hz": None, "peak_normalized": 0., "prominence_db": None}
    power = lombscargle(t, residual, 2 * np.pi * FREQUENCIES, normalize=True, floating_mean=True)
    band = (FREQUENCIES >= 48) & (FREQUENCIES <= 52)
    background = ((FREQUENCIES >= 45) & (FREQUENCIES < 48)) | ((FREQUENCIES > 52) & (FREQUENCIES <= 55))
    peak = np.flatnonzero(band)[np.argmax(power[band])]
    ratio = power[peak] / max(float(np.median(power[background])), np.finfo(float).tiny)
    return power, {"peak_hz": float(FREQUENCIES[peak]), "peak_normalized": float(power[peak]),
                   "prominence_db": float(10 * np.log10(max(ratio, np.finfo(float).tiny)))}


def coarse_medians(t, y, runs):
    """Resume bloques disjuntos de 1 s sin cruzar huecos; proxy, no línea base clínica."""
    values = []
    for a, b in runs:
        relative = (t[a:b] - t[a]) / 1000
        for second in range(int(relative[-1]) + 1):
            block = y[a:b][(relative >= second) & (relative < second + 1)]
            if len(block) >= 30:
                values.append(float(np.median(block)))
    return values


def temporal_summary(batches, t, ix, y, runs):
    """Cuantifica pérdidas observables y snapshots sin asignar causalidad a publish."""
    dt, di = np.diff(t), np.diff(ix)
    medians = coarse_medians(t, y, runs)
    snapshot = np.array([b["samples"][0]["time_ms"] + b["oldest_sample_age_ms"] for b in batches])
    drop = np.array([b["dropped_samples"] for b in batches])
    gaps = [{"before_index": int(ix[i]), "after_index": int(ix[i + 1]),
             "before_ms": int(t[i]), "after_ms": int(t[i + 1]), "interval_ms": int(dt[i]),
             "missing_indices": int(di[i] - 1), "adc_jump": int(y[i + 1] - y[i])}
            for i in np.flatnonzero((dt > GAP_MS) | (di != 1))]
    updates = [{"batch_1based": int(j + 1), "previous_snapshot_ms": int(snapshot[j - 1]),
                "snapshot_ms": int(snapshot[j]), "drop_increment": int(drop[j] - drop[j - 1]),
                "previous_queue_depth": batches[j - 1]["queue_depth"],
                "queue_depth": batches[j]["queue_depth"], "heap": batches[j]["free_heap_bytes"],
                "previous_attempt_duration_ms": batches[j]["last_publish_duration_ms"],
                "oldest_age_ms": batches[j]["oldest_sample_age_ms"]}
               for j in np.flatnonzero(np.diff(drop) > 0) + 1]
    repeat = maximum_repeat = 1
    for i in range(1, len(y)):
        repeat = repeat + 1 if y[i] == y[i - 1] and di[i - 1] == 1 and dt[i - 1] <= GAP_MS else 1
        maximum_repeat = max(maximum_repeat, repeat)
    return {"samples": len(t), "batches": len(batches), "first_time_ms": int(t[0]), "last_time_ms": int(t[-1]),
            "duration_s": float((t[-1] - t[0]) / 1000), "received_rate_hz": float((len(t) - 1) * 1000 / (t[-1] - t[0])),
            "n_over_duration": float(len(t) * 1000 / (t[-1] - t[0])), "dt_ms": stats(dt),
            "dt_histogram": {str(int(v)): int(n) for v, n in zip(*np.unique(dt, return_counts=True))},
            "dt_threshold_counts": {str(th): int(sum(dt > th)) for th in (15, 20, 50, 100)},
            "missing_indices": int(sum(di - 1)), "missing_fraction_index_range": float(sum(di - 1) / (ix[-1] - ix[0] + 1)),
            "index_gap_count": int(sum(di > 1)), "discontinuities": gaps,
            "continuous_segments": [{"first_index": int(ix[a]), "last_index": int(ix[b - 1]),
                                     "first_ms": int(t[a]), "last_ms": int(t[b - 1]), "samples": b - a,
                                     "duration_s": float((t[b - 1] - t[a]) / 1000)} for a, b in runs],
            "longest_continuous_s": max(float((t[b - 1] - t[a]) / 1000) for a, b in runs),
            "dropped_first": int(drop[0]), "dropped_last": int(drop[-1]), "dropped_delta": int(drop[-1] - drop[0]),
            "diagnostics": {key: stats([b[key] for b in batches]) for key in DIAGNOSTICS},
            "last_snapshot": {k: batches[-1][k] for k in DIAGNOSTICS},
            "batch_size": stats([len(b["samples"]) for b in batches]),
            "snapshot_spacing_ms": stats(np.diff(snapshot)), "drop_updates": updates,
            "one_second_medians": stats(medians), "one_second_median_range_adc": float(np.ptp(medians)) if medians else None,
            "adc": stats(y), "adc_rail_count": int(sum((y == 0) | (y == 1023))),
            "adc_out_of_range": int(sum((y < 0) | (y > 1023))), "max_identical_run_samples": maximum_repeat,
            "abs_adc_step_continuous": stats(np.abs(np.diff(y))[(dt <= GAP_MS) & (di == 1)])}


def characterize(session, output):
    """Analiza una captura por separado y dibuja figuras privadas regenerables."""
    batches, t, ix, y, runs, provenance = load_capture(session)
    summary = temporal_summary(batches, t, ix, y, runs)
    segments = []
    chosen = select_segments(t, runs)
    fig, axes = plt.subplots(max(1, len(chosen)), 2, figsize=(12, 3 * max(1, len(chosen))), squeeze=False)
    for row, (fraction, a, b) in enumerate(chosen):
        tt, yy = t[a:b], y[a:b]
        power, peak = spectrum(tt, yy)
        relative = (tt - tt[0]) / 1000
        medians = [float(np.median(yy[(relative >= k) & (relative < k + 1)])) for k in range(12)
                   if sum((relative >= k) & (relative < k + 1)) >= 30]
        segments.append({"target_fraction": fraction, "first_index": int(ix[a]), "last_index": int(ix[b - 1]),
                         "first_ms": int(tt[0]), "last_ms": int(tt[-1]), "samples": b - a,
                         "duration_s": float(relative[-1]), "continuous": True,
                         "time_rate_hz": float((b - a - 1) / relative[-1]), "dt_ms": stats(np.diff(tt)),
                         "adc": stats(yy), "one_second_median_range_adc": float(np.ptp(medians)) if medians else None,
                         "one_second_medians_adc": medians, "raw_linear_slope_adc_per_s": float(np.polyfit(relative, yy, 1)[0]),
                         "spectral_resolution_approx_hz": float(1 / relative[-1]), "near_50": peak})
        axes[row, 0].plot(relative, yy, linewidth=.65)
        axes[row, 0].set(xlabel="Tiempo del tramo (s)", ylabel="ADC crudo", title=f"{session}: objetivo {fraction:.0%}; índice {ix[a]}–{ix[b-1]}")
        axes[row, 1].semilogy(FREQUENCIES, np.maximum(power, 1e-12))
        axes[row, 1].axvspan(48, 52, alpha=.15, color="orange")
        axes[row, 1].set(xlabel="Frecuencia (Hz)", ylabel="Lomb–Scargle normalizado", title=f"Pico local: {peak['peak_hz']} Hz")
    fig.tight_layout(); fig.savefig(output / f"{session}_segments.png", dpi=140); plt.close(fig)
    fig, axes = plt.subplots(4, 1, figsize=(12, 9), sharex=True)
    for a, b in runs:
        axes[0].plot((t[a:b] - t[0]) / 1000, y[a:b], linewidth=.5)
    axes[0].set_ylabel("ADC crudo")
    axes[1].plot((t[1:] - t[0]) / 1000, np.diff(t), linewidth=.6); axes[1].set_yscale("log");axes[1].set_ylabel("dt (ms, log)")
    snapshots = np.array([b['samples'][0]['time_ms'] + b['oldest_sample_age_ms'] for b in batches])
    axes[2].plot((snapshots - t[0]) / 1000, [b['queue_depth'] for b in batches]);axes[2].set_ylabel("FIFO snapshot")
    # El valor en j describe el intento previo, no el envío de j.
    axes[3].plot((snapshots - t[0]) / 1000, [b['last_publish_duration_ms'] for b in batches]);axes[3].set(ylabel="Intento previo (ms)", xlabel="Tiempo desde primera muestra (s)")
    for g in summary['discontinuities']:
        for ax in axes: ax.axvspan((g['before_ms'] - t[0]) / 1000, (g['after_ms'] - t[0]) / 1000, color='red', alpha=.2)
    fig.suptitle(session + ': muestras y snapshots en reloj del dispositivo');fig.tight_layout();fig.savefig(output/f'{session}_overview.png',dpi=140);plt.close(fig)
    gaps = summary['discontinuities']
    if gaps:
        fig, axes = plt.subplots(len(gaps), 1, figsize=(10, 2.1 * len(gaps)), squeeze=False)
        for ax, gap in zip(axes[:, 0], gaps):
            for a, b in runs:
                mask = (t[a:b] >= gap['before_ms'] - 500) & (t[a:b] <= gap['after_ms'] + 500)
                ax.plot((t[a:b][mask]-gap['before_ms'])/1000, y[a:b][mask], '.-', markersize=2, linewidth=.7)
            ax.axvspan(0,gap['interval_ms']/1000,alpha=.15,color='red')
            ax.set(title=f"Índices {gap['before_index']} → {gap['after_index']}; omitidos {gap['missing_indices']}",xlabel='Tiempo relativo al borde izquierdo (s)',ylabel='ADC')
        fig.tight_layout();fig.savefig(output/f'{session}_gaps.png',dpi=140);plt.close(fig)
    return {"provenance": provenance, "temporal": summary, "selected_segments": segments}


def main():
    """Genera métricas y figuras solo bajo la carpeta de informes ignorada por Git."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'ml/reports/issue_93')
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to((ROOT/'ml/reports').resolve()) or output == (ROOT/'ml/reports').resolve():
        raise ValueError('La salida privada debe ser una subcarpeta de ml/reports.')
    output.mkdir(parents=True, exist_ok=True)
    result = {"analysis_id": "issue_93_v1", "script_sha256": sha256(__file__),
              "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__, "matplotlib": matplotlib.__version__},
              "method": {"gap_ms": GAP_MS, "segment_duration_ms": WINDOW_MS, "target_fractions": [.2,.5,.8],
                         "periodogram": "Lomb–Scargle, tiempos originales, detrend lineal, normalize=True, floating_mean=True",
                         "frequency_hz": [.5,80,.05], "prominence": "10log10(pico[48,52]/mediana[45,48)+ (52,55])",
                         "quantiles": "lower", "interpolated_samples": 0},
              "sessions": {sid: characterize(sid, output) for sid in ('session_016','session_017')}}
    (output/'metrics.json').write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    for sid, record in result['sessions'].items():
        t=record['temporal']; print(f"{sid}: {t['samples']} muestras; {t['received_rate_hz']:.6f} recibidas/s; {t['missing_indices']} índices omitidos; {len(t['discontinuities'])} discontinuidades")
    print('Resultados privados:', output.relative_to(ROOT))


if __name__ == '__main__':
    main()
