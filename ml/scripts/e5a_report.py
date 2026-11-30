#!/usr/bin/env python3
"""Read archived development receipts and render arithmetic trace cards only.

Derived review (no campaign read):
python -B -m ml.scripts.e5a_report --derive-from revision-20261109-01 --revision NEW_REVISION
Original reconstruction: --revision NEW_REVISION --diagnostics PATH
Requires the audit's existing base receipt; writes NEW trace/report directories.
No dependency on model runtimes, scientific arrays, checkpoints or signal readers.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import math
from pathlib import Path
import re

from ml.src.rhythm.e5a_trace import (
    CHECKPOINTS, OUTCOMES, VALIDATION, artificial_proportional_weights, new_destination,
    require, select_four, sha256, valid_hash, validate_card,
)

STYLE = """
body{font:17px/1.55 system-ui,sans-serif;color:#172c39;background:#eef3f6;margin:0}
main{max-width:1100px;margin:auto;padding:32px}h1,h2,h3{line-height:1.25}
.intro,.card{background:white;padding:24px;border:1px solid #bccbd4;border-radius:12px;margin:20px 0}
.badge{display:inline-block;background:#e6eef4;padding:4px 12px;border-radius:5px;font-weight:700}
.error{color:#9b153c;background:#fff0f3}table{border-collapse:collapse;width:100%;margin:18px 0}
th,td{text-align:left;border-bottom:1px solid #ced9df;padding:10px;vertical-align:top}
th{background:#eaf2f6}.small{font-size:14px;color:#425b69}code{overflow-wrap:anywhere}
a{color:#005b80}details{margin:15px 0}summary{cursor:pointer;font-weight:600}
.table-scroll{overflow-x:auto}
@media(max-width:650px){main{padding:12px}.card,.intro{padding:16px}table{font-size:14px}th,td{padding:6px}}
@media print{body{background:white}main{padding:0}.card{break-inside:avoid}a{color:inherit}}
"""


def esc(value):
    return html.escape(str(value))


def card_fragment(outcome, card):
    identity=card["identity"]; calculation=card["calculation"]
    start=identity["start_tick"]/identity["ticks_per_second"]
    end=identity["end_tick"]/identity["ticks_per_second"]
    names={"TN":"N correctamente clasificado", "TP":"AFIB correctamente clasificada",
           "FP":"Falso positivo: N clasificado como AFIB", "FN":"Falso negativo: AFIB clasificada como N"}
    rows="".join(f'<tr><td>C1 · semilla {seed}</td><td>{score:.17g}</td><td>1/3</td><td>{part:.17g}</td></tr>'
                 for seed,score,part in zip((42,43,44),calculation["member_scores_afib"],
                                           calculation["arithmetic_contributions"]))
    return f'''<article class="card" id="{outcome}">
<span class="badge {'error' if outcome in ('FP','FN') else ''}">{outcome} · {names[outcome]}</span>
<h2>Registro {esc(identity['record_id'])} · {start:g}–{end:g} s</h2>
<p>MIT-BIH 1.0.0 · MLII · mV · 360 Hz · validación de desarrollo · segmento 10 s / cadencia 5 s.</p>
<p><b>Referencia anotada:</b> {esc(card['reference_annotated'])}. <b>Resultado V3:</b> {esc(card['result'])}.</p>
<h3>Cómo se calculó</h3>
<div class="table-scroll"><table><thead><tr><th>Miembro</th><th>Score AFIB archivado</th><th>Peso existente</th><th>Aporte aritmético</th></tr></thead><tbody>{rows}</tbody></table></div>
<p><code>{esc(calculation['formula'])}</code> = <b>{calculation['score_afib']:.17g}</b>.<br>
AFIB cuando el score &gt; {calculation['threshold']:.17g}; en caso contrario N.
La dispersión de scores es {calculation['member_score_range']:.8g}.</p>
<p class="small">Los términos son aportes numéricos al score. La media se reconstruye con math.fsum;
sumar decimales redondeados de la tabla puede introducir diferencias de redondeo. La dispersión no es confianza clínica.</p>
<h3>Evidencia explicativa y revisión</h3>
<p>Atribución al ECG: <b>no calculada</b>. Mediciones fisiológicas: <b>no disponibles</b>.
Revisión de Carlos: <b>pendiente</b>. La ficha documenta una decisión guardada; no identifica ondas ni causas fisiológicas.</p>
<details><summary>Identidad verificable</summary><p>Trabajo: <code>{esc(identity['job_id'])}</code><br>
Reloj: <code>{esc(identity['clock_id'])}</code><br>
Ticks: [{identity['start_tick']}, {identity['end_tick']})<br>
Ensemble: <code>{esc(identity['ensemble_sha256'])}</code><br>
Preparación: <code>{esc(identity['preparation_sha256'])}</code><br>
Tensor: <code>{esc(identity['tensor_sha256'])}</code><br>
Política: <code>{esc(identity['decision_policy_sha256'])}</code><br>
Sello de ficha: <code>{esc(card['identity_sha256'])}</code></p></details>
</article>'''


def render(bundle):
    validate_bundle(bundle)
    fragments="".join(card_fragment(outcome,card) for outcome,card in bundle["cards"].items())
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>E5-A · Trazabilidad de cuatro decisiones V3</title><style>{STYLE}</style><main>
<h1>E5-A · Cómo calculó V3 estas decisiones</h1>
<section class="intro"><p>Cuatro ejemplos reales archivados: aciertos N y AFIB, falso positivo y falso negativo.</p>
<p>Selección fijada: primer registro y segmento por orden ascendente dentro de cada resultado,
entre {bundle['eligible_receipts']} ventanas N/AFIB puras de validación, con entrada de 10 s y cadencia de 5 s.
No se han elegido por la apariencia del ECG.</p><p>Validación reutilizada durante desarrollo; ejemplos descriptivos.
Las anotaciones sirven como referencia para clasificar aciertos y errores. Cero inferencias o atribuciones nuevas.</p>
<nav><a href="#TN">N correcto</a> · <a href="#TP">AFIB correcta</a> · <a href="#FP">Falso positivo</a> · <a href="#FN">Falso negativo</a></nav></section>
{fragments}<p class="small">Generado a partir de recibos existentes, sin RAW, pesos ni credenciales.</p></main></html>'''


def _count(value, name):
    require(type(value) is int and value >= 0, "invalid count: " + name)
    return value


def _population(summary):
    n = _count(summary["windows"], "windows")
    require(set(summary["by_class"]) <= {"N", "AFIB"}, "incompatible classes")
    for key in ("by_class", "by_participant"):
        require(isinstance(summary[key], dict), "missing population map: " + key)
        require(sum(_count(v, key) for v in summary[key].values()) == n,
                "population total mismatch: " + key)
    return summary


def _metric(metric, support):
    """Check archived counts and coverage without replacing scientific metrics."""
    require(metric["row_order"] == ["N", "AFIB"]
            and metric["column_order"] == ["N", "AFIB", "unavailable"], "incompatible matrix classes")
    matrix = metric["matrix"]
    require(len(matrix) == 2 and all(len(row) == 3 for row in matrix), "invalid matrix shape")
    for row in matrix:
        for value in row:
            _count(value, "matrix")
    refs = dict(zip(("N", "AFIB"), map(sum, matrix)))
    n = sum(refs.values())
    missing = matrix[0][2] + matrix[1][2]
    for key in ("n", "answered", "unavailable", "FP", "FN"):
        _count(metric[key], key)
    for value in metric["reference_support"].values():
        _count(value, "class support")
    coverage = metric["coverage"]
    require(coverage is None or (type(coverage) in (int, float) and math.isfinite(coverage)),
            "invalid coverage type")
    require(metric["n"] == n == support["windows"]
            and metric["reference_support"] == refs == support["by_class"], "metric population mismatch")
    require(metric["answered"] == n - missing and metric["unavailable"] == missing
            and metric["coverage"] == ((n - missing) / n if n else None), "metric coverage mismatch")
    require(metric["FP"] == matrix[0][1] and metric["FN"] == matrix[1][0], "matrix/error mismatch")
    for key in ("macro_f1", "f1_N", "f1_AFIB"):
        value = metric[key]
        require(value is None or (type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1),
                "invalid archived metric: " + key)
    return metric


def audit_metadata(diagnostics, base_receipt, inventory):
    """Validate the supported E5-A contract and derive every report counter.

    No prediction, metric, weight or scientific rule is fitted or replaced.
    Incompatible/missing evidence fails closed, before creating output folders.
    """
    try:
        require(diagnostics["schema"] == "e5a_archive_complementarity/1.0.0", "unsupported diagnostic schema")
        require(base_receipt["schema"] == "e5a_base/1", "unsupported base receipt")
        require(inventory["schema"] == "e5a_candidate_inventory/1.0", "unsupported inventory schema")
        require(re.fullmatch(r"[0-9a-f]{40}", base_receipt["head"]) is not None, "invalid Git base")
        require(all(isinstance(base_receipt[key], str) and base_receipt[key]
                    for key in ("branch", "remote_status")), "missing Git provenance")
        pr = base_receipt.get("local_e4_merge_pr")
        require(pr is None or (type(pr) is int and pr > 0), "invalid local merge reference")
        require(diagnostics["execution"] == {
            "model_deserializations": 0, "new_thresholds_selected": False,
            "new_trained_inferences": 0, "new_weights_computed": False, "test_access": False},
            "diagnostic outside the E5-A execution scope")
        spec = diagnostics["baseline_spec"]
        require(spec["candidate_id"] == "V3-C1-mean3" and spec["class_order"] == ["N", "AFIB"]
                and spec["checkpoint_hashes"] == list(CHECKPOINTS)
                and spec["task"] == "rhythm_N_AFIB" and spec["n_meaning"] == "annotated_N_rhythm",
                "template requires original V3 rhythm reference")
        contract = inventory["common_contract"]
        for key, expected in {"classes": ["N", "AFIB"], "dataset": "MIT-BIH Arrhythmia Database original",
                              "version": "1.0.0", "channel": "MLII", "unit": "mV", "sampling_rate_hz": 360,
                              "independent_final_test": False, "trained_execution_budget": 0}.items():
            require(contract[key] == expected, "incompatible inventory contract: " + key)
        population = diagnostics["population"]
        for key in ("historical_10_10", "current_10_5_pure", "all_validation_10s_supports"):
            _count(population[key], key)
        records = population["records"]
        require(isinstance(records, list) and records and len(set(records)) == len(records)
                and set(records) <= VALIDATION, "unsupported or duplicate validation records")
        groups = {"mitdb_subject_" + record for record in records}
        require(population["split"] == "validation" and population["independent_evaluation"] is False,
                "template requires reused development validation")
        require(set(contract["validation_groups"]) == groups
                and len(contract["validation_groups"]) == len(groups), "inventory participant mismatch")
        items = diagnostics["comparisons"]
        require(isinstance(items, list) and items, "no comparisons")
        first = items[0]
        common = _population(first["intersection"])
        full = _population(first["expected_baseline"])
        missing = _population(first["outside_baseline_only"])
        require(set(common["by_class"]) == {"N", "AFIB"} and min(common["by_class"].values()) > 0,
                "template requires both reference classes")
        require(set(common["by_participant"]) == set(full["by_participant"]) == groups,
                "diagnostic participant mismatch")
        require(common["windows"] == population["historical_10_10"] == contract["validation_windows_10s"]
                and common["by_class"] == contract["validation_class_support"], "inventory/common population mismatch")
        require(full["windows"] == population["current_10_5_pure"], "full population mismatch")
        require(population["all_validation_10s_supports"] == full["windows"]
                + _count(population["excluded_nonbinary_validation_10s"], "excluded"), "full traversal mismatch")
        for key in ("by_class", "by_participant"):
            require(set(missing[key]) <= set(full[key]) and all(
                full[key][k] == common[key].get(k, 0) + missing[key].get(k, 0) for k in full[key]),
                "outside population mismatch: " + key)
        require(full["windows"] == common["windows"] + missing["windows"], "outside count mismatch")
        _metric(diagnostics["baseline_full_pure"], full)
        candidate_ids = set()
        for item in items:
            require(item["candidate_id"] not in candidate_ids, "duplicate comparison")
            candidate_ids.add(item["candidate_id"])
            require(item["baseline_id"] == spec["candidate_id"], "different reference model")
            for key in ("intersection", "expected_baseline", "outside_baseline_only", "baseline"):
                require(item[key] == first[key], "inconsistent population/reference between comparators: " + key)
            require(item["expected_candidate"] == common, "unsupported candidate-only population")
            require(_population(item["outside_candidate_only"])["windows"] == 0, "candidate-only supports")
            for key, expected in (("new_predictions_needed_for_pure_10_5", missing["windows"]),
                                  ("new_predictions_needed_for_full_10_5",
                                   population["all_validation_10s_supports"] - common["windows"])):
                require(_count(item[key], key) == expected, "missing coverage mismatch: " + key)
            require(set(item["by_participant"]) == groups, "missing participant details")
            for role in ("baseline", "candidate"):
                _metric(item[role], common)
                matrices = []
                for group, count in common["by_participant"].items():
                    part = item["by_participant"][group][role]
                    _metric(part, {"windows": count, "by_class": part["reference_support"]})
                    require(part["reference_support"] == first["by_participant"][group]["baseline"]["reference_support"],
                            "participant class composition mismatch")
                    if role == "baseline":
                        require(part == first["by_participant"][group][role], "participant reference mismatch")
                    matrices.append(part["matrix"])
                require([[sum(m[r][c] for m in matrices) for c in range(3)] for r in range(2)]
                        == item[role]["matrix"], "participant aggregate mismatch")
        afib_groups = {g for g, v in first["by_participant"].items() if v["baseline"]["reference_support"]["AFIB"] > 0}
        require(set(population["AFIB_participants"]) == {g.removeprefix("mitdb_subject_") for g in afib_groups}
                and len(population["AFIB_participants"]) == len(afib_groups), "AFIB participant mismatch")
        entries = inventory["candidate_records"]
        require(isinstance(entries, list) and entries, "empty inventory")
        ids, trained = set(), set()
        for entry in entries:
            identifier = entry["01_identifier_family_task"]["id"]
            require(identifier and identifier not in ids, "duplicate inventory identifier")
            ids.add(identifier)
            artifacts = entry["10_artifacts"]
            require(isinstance(artifacts, list) and artifacts, "missing artifact inventory")
            for artifact in artifacts:
                if Path(artifact["path"]).suffix in (".pt", ".joblib", ".pkl", ".pickle"):
                    require(type(artifact["exists"]) is bool, "missing artifact availability")
                    if artifact["exists"]:
                        require(valid_hash(artifact["sha256"]), "invalid artifact hash")
                        trained.add(artifact["sha256"])
        for item in [spec] + [item["candidate_spec"] for item in items]:
            require(item["checkpoint_hashes"] and set(item["checkpoint_hashes"]) <= trained,
                    "comparison artifact absent from inventory")
        return {"git": {"head": base_receipt["head"], "branch": base_receipt["branch"],
                        "local_e4_merge_pr": pr, "remote_status": base_receipt["remote_status"]},
                "inventory_entries": len(entries), "distinct_trained_artifacts": len(trained),
                "population": population, "common": common, "full": full,
                "missing_pure": missing["windows"], "participants": len(groups),
                "afib_participants": len(afib_groups), "baseline": first["baseline"],
                "baseline_full": diagnostics["baseline_full_pure"], "comparators": len(items)}
    except (KeyError, TypeError, IndexError, AttributeError) as exc:
        raise ValueError("missing or incompatible E5-A report metadata: " + str(exc)) from exc


def validate_bundle(bundle):
    """This report describes exactly the four archived, unmodified real cards."""
    require(set(bundle.get("cards", {})) == {"TN", "TP", "FP", "FN"}, "four trace outcomes required")
    _count(bundle.get("eligible_receipts"), "eligible trace receipts")
    for truth, prediction, outcome in OUTCOMES:
        card = validate_card(bundle["cards"][outcome])
        require(card["provenance"] == "real_archived_development", "artificial card cannot be presented as real")
        require((card["reference_annotated"], card["result"]) == (truth, prediction), "trace outcome mismatch")
    return bundle


def integer(value):
    return f"{value:,}".replace(",", ".")


def percentage(value):
    return "No estimable" if value is None else f"{100 * value:.2f} %"


def render_audit(diagnostics, base_receipt, inventory):
    """Render verified metadata and archived values, never new weighted results."""
    metadata = audit_metadata(diagnostics, base_receipt, inventory)
    git = metadata["git"]
    common = metadata["common"]
    full = metadata["full"]
    pr = "No consta" if git["local_e4_merge_pr"] is None else "#" + str(git["local_e4_merge_pr"])
    rows=[]
    for item in diagnostics["comparisons"]:
        metric=item["candidate"]; errors=item["errors"]
        admission=item["eligibility"]
        label="Candidato técnico" if admission["independent_additional_expert"] else "Diagnóstico; restricciones"
        macro="No estimable" if metric["macro_f1"] is None else f"{100*metric['macro_f1']:.2f} %"
        rows.append(f"<tr><td>{esc(item['candidate_id'])}<br><span class='small'>{label}</span></td>"
                    f"<td>{macro}</td><td>{metric['FP']}</td><td>{metric['FN']}</td>"
                    f"<td>{errors['baseline_error_corrected']}</td><td>{errors['new_candidate_error']}</td>"
                    f"<td>{errors['both_wrong']}</td><td>{percentage(metric['coverage'])} / {metric['unavailable']}</td></tr>")
    baseline=metadata["baseline"]
    sources=("e5a_inventario_modelos_ritmo", "e5a_compatibilidad_y_complementariedad",
             "e5a_explicabilidad_y_criterio_experto", "e5b_protocolo_propuesto",
             "e6_protocolo_explicabilidad_propuesto", "e6_ficha_revision_experta")
    links="".join(f'<li><a href="../../../../docs/ml/{name}.md">{name.replace("_"," ")}</a></li>' for name in sources)
    return f'''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>E5-A · Auditoría de candidatos y preparación de explicabilidad</title><style>{STYLE}</style><main>
<h1>E5-A · Qué aporta cada candidato frente a V3</h1>
<section class="intro"><p><b>Auditoría y diagnóstico terminados. Comparaciones ponderadas E5-B y atribuciones E6 pendientes.</b></p>
<p>{integer(metadata['inventory_entries'])} entradas inventariadas, {integer(metadata['distinct_trained_artifacts'])} artefactos entrenados distintos.
Las identidades compartidas constan en el inventario; no equivalen a expertos adicionales.</p>
<p>Base Git local acreditada: <code>{esc(git['head'])}</code>. Merge E4 documentado: {esc(pr)}.<br>
Rama del recibo: <code>{esc(git['branch'])}</code>.<br>
Estado remoto según el recibo: {esc(git['remote_status'])}.</p></section>
<section class="card"><h2>Comparación descriptiva sobre los mismos segmentos</h2>
<p>{integer(common['windows'])} ventanas de 10 s: {integer(common['by_class']['N'])} N y {integer(common['by_class']['AFIB'])} AFIB,
{metadata['participants']} participantes de validación reutilizada durante desarrollo. {metadata['afib_participants']} aportan AFIB.
Intersección exacta con E4-C3; no se rellenan los {integer(metadata['missing_pure'])} soportes puros adicionales de la rejilla 10/5.</p>
<p><b>V3 en esta intersección: Macro-F1 {percentage(baseline['macro_f1'])}, {baseline['FP']} FP y {baseline['FN']} FN.</b>
En la población ampliada de {integer(full['windows'])} soportes ({integer(full['by_class']['N'])} N y {integer(full['by_class']['AFIB'])} AFIB)
su Macro-F1 es {percentage(metadata['baseline_full']['macro_f1'])}; los denominadores son distintos.</p>
<p>{metadata['comparators']} comparadores. Cobertura de respuestas sobre la intersección: V3 {percentage(baseline['coverage'])}.
Cada fila conserva su cobertura e indisponibilidades.</p>
<div style="overflow-x:auto"><table><thead><tr><th>Candidato</th><th>Macro-F1</th><th>FP</th><th>FN</th>
<th>Errores V3 corregidos</th><th>Errores nuevos</th><th>Ambos fallan</th><th>Cobertura / no disponibles</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>Los errores corregidos y nuevos describen las decisiones individuales archivadas.
No son resultados de una combinación ni garantizan una mejora. Se conservan reglas históricas, fallos de campaña y condiciones CPU/GPU.</p></section>
<section class="card"><h2>Propuesta de comparación E5-B</h2>
<p>La propuesta enlazada fija candidatos, calibración, reglas de decisión y presupuesto para comparar individuales,
pesos iguales, proporcionales a Macro-F1 y una búsqueda acotada de ponderaciones.
No se ha calculado ningún peso nuevo real.</p>
<p>Primera propuesta archivada: cero nuevas inferencias. La separación por participante y la reutilización
del ajuste se declaran exploratorias. La extensión 10/5 requiere autorización y presupuesto propios.</p></section>
<section class="card"><h2>Explicación y criterio experto</h2>
<p><a href="fichas_trazabilidad.html">Abrir las cuatro fichas reales: TN, TP, FP y FN</a>.</p>
<p>Disponibles: identidades, scores, pesos históricos de 1/3 y regla exacta de decisión.
Atribuciones ECG: no calculadas. Mediciones fisiológicas: no disponibles. Revisión de Carlos: pendiente.</p>
<p>Propuesta E6: Integrated Gradients sobre score AFIB y oclusión como control, con paridad, baselines,
convergencia y controles de parámetros. El presupuesto futuro, las fuentes primarias y los límites constan
en el protocolo enlazado. Consumido en E5-A: cero.</p></section>
<section class="card"><h2>Documentos para revisión</h2><ul>{links}</ul>
<p>Conservados fuera de Git: inventario con SHA, diagnósticos, fichas y recibos.
La documentación distingue artefacto presente, recarga histórica, comparación posible y autorización operativa.</p></section>
</main></html>'''


def _revision_name(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]+", value) is not None,
            "revision must be a simple directory name")
    return value


def _evidence_path(root, name):
    relative = Path(name)
    require(not relative.is_absolute() and ".." not in relative.parts, "unsafe evidence path")
    allowed = (root / "private/e5a-auditoria-ensemble", root / "artifacts/tfg/e5a_ensemble_explicabilidad")
    path = root
    for component in relative.parts:
        path = path / component
        require(not path.is_symlink(), "symlink evidence path")
    require(any(path.is_relative_to(parent) for parent in allowed)
            and path.suffix in (".json", ".html"), "not an E5-A JSON/HTML evidence")
    require(path.is_file(), "missing evidence: " + str(relative))
    return path


def derive_report(root, source_revision, revision):
    """Revalidate existing cards and render a NEW revision; never reopen E4 results.

    Original generation, later revalidation and this derivation remain separate
    receipts. Reads only E5-A JSON/HTML; never a model, RAW or campaign runner.
    """
    root = Path(root).resolve(strict=True)
    source_revision = _revision_name(source_revision)
    revision = _revision_name(revision)
    source = Path("private/e5a-auditoria-ensemble") / source_revision
    private_name = f"private/e5a-auditoria-ensemble/{revision}"
    public_name = f"artifacts/tfg/e5a_ensemble_explicabilidad/{revision}"
    require(not (root / private_name).exists() and not (root / public_name).exists(),
            "derived destination exists; preserve all prior evidence")
    files = {}
    def read(name):
        path = _evidence_path(root, str(source / name))
        files[str(path.relative_to(root))] = sha256(path)
        return json.loads(path.read_text(encoding="utf-8"))

    base = read("base-and-preservation.json")
    inventory = read("inventory.json")
    verified = read("inventory-verification.json")
    diagnostics = read("diagnostics-final2.json")
    bundle = read("trace/trace-cards.json")
    original = read("trace/receipt.json")
    previous = read("report-final-receipt.json")
    closure = read("closure-verification.json")
    require(original.get("schema") == "e5a_trace_receipt/1"
            and previous.get("schema") == "e5a_report_final_receipt/1"
            and closure.get("schema") == "e5a_closure_verification/1", "unsupported provenance receipt")
    for name, digest in files.items():
        if name != str(source / "closure-verification.json"):
            require(closure["evidence_files"].get(name) == digest, "closure evidence changed: " + name)
    require(verified["inventory_sha256"] == files[str(source / "inventory.json")]
            and verified["entries"] == len(inventory["candidate_records"])
            and verified["source_hashes_verified"] == len(inventory["source_files"]), "inventory verification mismatch")
    for receipt, key in ((original, "outputs"), (previous, "inputs"), (previous, "outputs")):
        for name, digest in receipt[key].items():
            path = _evidence_path(root, name)
            require(sha256(path) == digest, "original evidence changed: " + name)
            files[name] = digest
    cards_name = str(source / "trace/trace-cards.json")
    original_name = str(source / "trace/receipt.json")
    require(original["outputs"].get(cards_name) == files[cards_name]
            and previous["inputs"].get(cards_name) == files[cards_name]
            and previous["inputs"].get(original_name) == files[original_name]
            and previous["inputs"].get(str(source / "diagnostics-final2.json"))
            == files[str(source / "diagnostics-final2.json")], "incomplete trace provenance chain")
    require(bundle["source_files"] == original["source_files"], "trace source mismatch")
    for name, digest in bundle["source_files"].items():
        require(base["protected_files"].get(name) == digest
                and diagnostics["inputs"].get(name, {}).get("sha256") == digest, "campaign identity mismatch")
    results_name = "private/e4c3-mitbih-completo/results.jsonl"
    for card in validate_bundle(bundle)["cards"].values():
        require(card["receipt_source_sha256"] == bundle["source_files"][results_name], "card receipt mismatch")
    require(original["selected_jobs"] == {k: c["identity"]["job_id"] for k, c in bundle["cards"].items()},
            "selected trace jobs changed")
    for key in ("eligible_receipts", "scanned_receipts"):
        require(bundle[key] == original[key], "trace population changed: " + key)
    metadata = audit_metadata(diagnostics, base, inventory)
    require(bundle["eligible_receipts"] == metadata["full"]["windows"], "trace/full population mismatch")
    require(all(c["identity"]["record_id"] in metadata["population"]["records"] for c in bundle["cards"].values()),
            "trace record outside report population")
    html_report = render_audit(diagnostics, base, inventory)
    html_cards = render(bundle)
    # Validate everything before allocating new directories. Preserve the exact JSON bytes.
    private = new_destination(root, private_name)
    public = new_destination(root, public_name)
    card_copy = private / "trace-cards.json"
    with card_copy.open("xb") as handle:
        handle.write((root / cards_name).read_bytes())
    for name, content in (("informe_e5a.html", html_report), ("fichas_trazabilidad.html", html_cards)):
        with (public / name).open("x", encoding="utf-8") as handle:
            handle.write(content)
    require(sha256(card_copy) == files[cards_name], "derived cards are not byte-identical")
    require(all(sha256(root / name) == digest for name, digest in files.items()), "evidence changed during derivation")
    receipt = {
        "schema": "e5a_report_derivation/1", "utc": datetime.now(timezone.utc).isoformat(),
        "source_revision": source_revision, "revision": revision, "inputs": files,
        "original_generation_receipt": {"path": original_name, "sha256": files[original_name],
                                        "script_sha256": original["script_sha256"], "module_sha256": original["module_sha256"]},
        "previous_revalidation_receipt": {"path": str(source / "report-final-receipt.json"),
                                          "sha256": files[str(source / "report-final-receipt.json")],
                                          "code": previous["final_code"]},
        "current_revalidation_code": {
            "ml/scripts/e5a_report.py": sha256(Path(__file__).resolve()),
            "ml/src/rhythm/e5a_trace.py": sha256(Path(__file__).resolve().parents[1] / "src/rhythm/e5a_trace.py")},
        "metadata": metadata, "cards_revalidated": list(bundle["cards"]),
        "scientific_diagnostics_unchanged_sha256": files[str(source / "diagnostics-final2.json")],
        "trace_cards_byte_identical": True,
        "outputs": {str(p.relative_to(root)): sha256(p) for p in
                    (card_copy, public / "informe_e5a.html", public / "fichas_trazabilidad.html")},
        "new_model_loads": 0, "new_trained_forwards": 0, "new_backward_calls": 0,
        "new_weights_or_calibration": False, "reserved_test_access": False,
    }
    with (private / "derivation-receipt.json").open("x", encoding="utf-8") as handle:
        json.dump(receipt, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    return receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path.cwd())
    parser.add_argument("--revision",required=True)
    parser.add_argument("--diagnostics",type=Path,help="Existing E5-A diagnostic JSON, relative to repository")
    parser.add_argument("--inventory", type=Path, help="E5-A inventory JSON; defaults to diagnostic sibling")
    parser.add_argument("--derive-from", help="Preserve/revalidate cards from this existing E5-A revision; no campaign read")
    args=parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_-]+",args.revision):
        parser.error("revision must be a simple new directory name")
    root=args.root.resolve(strict=True)
    if args.derive_from:
        if args.diagnostics or args.inventory:
            parser.error("--derive-from uses the source revision receipts; omit --diagnostics/--inventory")
        receipt = derive_report(root, args.derive_from, args.revision)
        print(json.dumps({"revision": receipt["revision"], "metadata": receipt["metadata"],
                          "trace_cards_byte_identical": True, "new_trained_forwards": 0}, indent=2))
        return
    base=root/"private/e5a-auditoria-ensemble"/args.revision
    base_receipt=json.loads((base/"base-and-preservation.json").read_text())
    campaign=root/"private/e4c3-mitbih-completo"
    protocol_path=campaign/"protocol.json"; results_path=campaign/"results.jsonl"
    sources={str(p.relative_to(root)):sha256(p) for p in (protocol_path,results_path)}
    for name,digest in sources.items():
        if base_receipt["protected_files"].get(name)!=digest:
            raise ValueError("source changed since E5-A base: "+name)
    protocol=json.loads(protocol_path.read_text())
    jobs={job["job_id"]:job for job in protocol["jobs"]}
    if len(jobs)!=len(protocol["jobs"]):raise ValueError("duplicate planned job")
    with results_path.open() as handle:
        bundle=select_four((json.loads(line) for line in handle),jobs,
                           source_sha256=sources[str(results_path.relative_to(root))])
    if bundle["scanned_receipts"]!=len(jobs):raise ValueError("missing campaign receipts")
    for p in (protocol_path,results_path):
        if sha256(p)!=sources[str(p.relative_to(root))]:raise ValueError("source changed during read")
    bundle["source_files"]=sources
    bundle["original_checkpoints"]=list(CHECKPOINTS)
    bundle["artificial_weight_example"]={"provenance":"artificial","metrics":[.6,.9],
        "weights":artificial_proportional_weights([.6,.9],provenance="artificial"),
        "note":"Prueba de fórmula; no son pesos de candidatos reales ni se evalúa una combinación."}
    diagnostics=None
    if args.diagnostics:
        expected_parent=(root/"private/e5a-auditoria-ensemble").resolve()
        diagnostic_path=(root/args.diagnostics).resolve(strict=True)
        if not diagnostic_path.is_relative_to(expected_parent) or diagnostic_path.suffix!=".json":
            raise ValueError("diagnostics must be an E5-A JSON evidence file")
        diagnostics=json.loads(diagnostic_path.read_text())
        sources[str(diagnostic_path.relative_to(root))]=sha256(diagnostic_path)
        inventory_path = _evidence_path(root, str(args.inventory or diagnostic_path.relative_to(root).parent / "inventory.json"))
        inventory = json.loads(inventory_path.read_text())
        sources[str(inventory_path.relative_to(root))] = sha256(inventory_path)
        audit_metadata(diagnostics, base_receipt, inventory)
    validate_bundle(bundle)
    private=new_destination(root,f"private/e5a-auditoria-ensemble/{args.revision}/trace")
    public=new_destination(root,f"artifacts/tfg/e5a_ensemble_explicabilidad/{args.revision}")
    (private/"trace-cards.json").write_text(json.dumps(bundle,indent=2,ensure_ascii=False,allow_nan=False)+"\n")
    (public/"fichas_trazabilidad.html").write_text(render(bundle),encoding="utf-8")
    outputs=[private/"trace-cards.json",public/"fichas_trazabilidad.html"]
    if diagnostics is not None:
        (public/"informe_e5a.html").write_text(render_audit(diagnostics, base_receipt, inventory),encoding="utf-8")
        outputs.append(public/"informe_e5a.html")
    receipt={"schema":"e5a_trace_receipt/1","utc":datetime.now(timezone.utc).isoformat(),
             "source_files":sources,"script_sha256":sha256(Path(__file__)),
             "module_sha256":sha256(root/"ml/src/rhythm/e5a_trace.py"),
             "outputs":{str(p.relative_to(root)):sha256(p) for p in outputs},
             "selected_jobs":{k:c["identity"]["job_id"] for k,c in bundle["cards"].items()},
             "scanned_receipts":bundle["scanned_receipts"],"eligible_receipts":bundle["eligible_receipts"],
             "new_model_loads":0,"new_trained_forwards":0,"new_backward_calls":0,"reserved_test_access":False}
    (private/"receipt.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({"report":str(public/"fichas_trazabilidad.html"),"selected_jobs":receipt["selected_jobs"],
                      "eligible_receipts":bundle["eligible_receipts"],"new_trained_forwards":0},indent=2))


if __name__ == "__main__":
    main()
