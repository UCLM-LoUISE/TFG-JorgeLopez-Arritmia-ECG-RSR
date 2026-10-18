"""#127 B0: validación pura de costes integrales persistidos.

No abre archivos ni carga un modelo o array. ``method`` e ``inventory`` son
autoridades externas: el llamador las identifica desde fuentes/binario antes
de invocar este módulo. Consistencia semántica no equivale a autenticación
frente a una falsificación coordinada de todas las autoridades y observaciones.
"""
from copy import deepcopy
import math

import numpy as np

from classical_g2_data import make_classical_cost_template
from cost_protocol import measurement, validate_cost_record, PREDICTION_STATES
from evaluation_guards import digest_json


STAGES = ('preparation_wall_seconds', 'g2_extraction_wall_seconds', 'model_wall_seconds')
BASE_OBSERVATION = {'window_id', 'phase', 'prediction_status', 'reason',
                    'elapsed_seconds', 'timings'}
TOP_LEVEL = {'schema', 'method', 'record', 'data_access_seconds', 'g2_equivalence',
             'warmups', 'measurements', 'deployment_scope', 'model_provenance'}
DEPLOYMENT_SCOPE = ('explicit local inference and benchmark tooling code/config/model; '
                    'scaler inside pipeline once; environment packages and input datasets excluded')
MODEL_PROVENANCE = ('trusted worker reload, binary SHA/size and learned-state descriptor; '
                    'not authentication against coordinated evidence forgery')


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _same(left, right):
    return digest_json(left) == digest_json(right)


def _number(value, *, integer=False):
    _require(type(value) is int if integer else type(value) in (int, float),
             'Observación numérica requiere tipo JSON y no bool')
    try:
        valid = math.isfinite(value) and value >= 0
    except (OverflowError, TypeError):
        valid = False
    _require(valid, 'Observación numérica no finita, negativa o desbordada')
    return value


def _observations(rows, ids, phase, family):
    _require(isinstance(rows, list) and len(rows) == len(ids),
             'Número de observaciones/IDs incompatible')
    stopped = False
    for row, identifier in zip(rows, ids):
        _require(isinstance(row, dict), 'Observación requiere un objeto JSON')
        state = row.get('prediction_status')
        _require(state in ('PREDICTION_AVAILABLE', 'FAILURE', 'NOT_MEASURED'),
                 'Estado ajeno al productor integral v1')
        expected = BASE_OBSERVATION | ({'prediction', 'score'} if state == 'PREDICTION_AVAILABLE' else set())
        _require(set(row) == expected and row['window_id'] == identifier and row['phase'] == phase,
                 'Campos, identidad u orden de observaciones incompatibles')
        if stopped:
            _require(state == 'NOT_MEASURED', 'Llamada posterior a un fallo/hueco no permitida')
        if state == 'PREDICTION_AVAILABLE':
            _require(row['reason'] is None, 'Resultado disponible no declara fallo')
            _require(type(row['prediction']) is int and row['prediction'] in (0, 1),
                     'Clase integral inválida')
            score = row['score']
            _require(type(score) in (int, float) and math.isfinite(score), 'Score no finito o bool')
            _require(family == 'svm' or 0 <= score <= 1, 'Score LightGBM fuera de [0,1]')
            _require(row['prediction'] == int(score >= 0 if family == 'svm' else score > .5),
                     'Clase/score o empate del clasificador inconsistentes')
            elapsed = _number(row['elapsed_seconds'])
            stages = row['timings']
            _require(isinstance(stages, dict) and set(stages) == set(STAGES), 'Fases integrales incompletas')
            total = float(sum(_number(stages[key]) for key in STAGES))
            # El reloj integral incluye overhead; solo se comprueba que no sea
            # menor que sus fases disjuntas, admitiendo redondeo binary64.
            _require(total <= elapsed or math.isclose(total, elapsed, rel_tol=1e-12, abs_tol=1e-15),
                     'Las fases exceden el reloj integral independiente')
        elif state == 'FAILURE':
            _require(isinstance(row['reason'], str) and bool(row['reason'].strip())
                     and row['timings'] is None, 'Fallo integral sin causa o fases incompatibles')
            _number(row['elapsed_seconds'])
            stopped = True
        else:
            _require(phase == 'measurement' and row['reason'] is None
                     and row['elapsed_seconds'] is None and row['timings'] is None,
                     'Una observación no medida contiene datos o es un warmup ficticio')
            stopped = True


def validate_integral_costs(value, metadata, family, *, method, inventory,
                            model_only_costs=None, require_complete=False):
    """Contrasta productor v1, política #120 y autoridades externas sin E/S.

    ``require_complete=True`` es obligatorio al acreditar COMPLETED/recovery.
    Con False también se pueden inspeccionar fallos parciales honestos, que
    nunca habilitan por sí solos COMPLETED. Devuelve resumen, sin mutar inputs.
    """
    try:
        return _validate(value, metadata, family, method, inventory,
                         model_only_costs, require_complete)
    except (KeyError, TypeError, AttributeError, OverflowError) as error:
        raise ValueError('Evidencia integral mal formada: ' + type(error).__name__) from error


def _validate(value, metadata, family, method, inventory, model_only_costs, require_complete):
    _require(family in ('svm', 'lightgbm') and type(require_complete) is bool, 'Familia/opción inválida')
    # Reject non-finite JSON anywhere, including metadata not consumed below.
    digest_json(value)
    _require(isinstance(value, dict) and set(value) == TOP_LEVEL, 'Salida integral truncada o con campos extra')
    _require(value['schema'] == 'issue127_integral_cost_observations/1.0.0', 'Versión integral incompatible')
    policy, expected = make_classical_cost_template(metadata, family)
    ids, warmup_ids = policy['selected_window_ids'], policy['warmup_window_ids']
    _require(policy['sample_size'] == 100 and len(ids) == len(set(ids)) == 100
             and len(warmup_ids) == 10 and policy['batch_size'] == 1, 'Política integral exige 100/10/batch1')
    _require(isinstance(method, dict)
             and method.get('method_hash') == digest_json({k: v for k, v in method.items() if k != 'method_hash'})
             and method.get('schema') == 'issue127_integral_cost_method/1.0.0'
             and method.get('status') == 'DRAFT_NOT_EXECUTED' and method.get('family') == family
             and method.get('policy_sha256') == policy['policy_sha256']
             and _same(method.get('window_ids'), ids) and _same(method.get('warmup_ids'), warmup_ids)
             and type(method.get('batch_size')) is int and method['batch_size'] == 1,
             'Autoridad del método integral inválida o ajena a la familia/política')
    _require(method.get('preparation_ref') == metadata['contract']['evaluation_identity']['preparation_ref']
             and method.get('g2_ref') == metadata['manifest']['g2_ref']
             and type(method.get('input_length')) is int and method['input_length'] == 3600
             and _same(method.get('g2_equivalence'), {
                 'rtol': 0.0, 'atol': 0.0, 'precheck_windows': 100,
                 'policy': 'reject before predictor; never overwrite official G2'}),
             'Receta, ventana o tolerancia G2 ajenas al método aceptado')
    _require(_same(value['method'], method), 'Método persistido distinto de autoridad externa')
    _require(value['g2_equivalence'] == 'EXACT_MATCH_100_PREFROZEN_IDS'
             and value['deployment_scope'] == DEPLOYMENT_SCOPE
             and value['model_provenance'] == MODEL_PROVENANCE, 'Ámbito/procedencia integral alterados')
    access = value['data_access_seconds']
    _require(isinstance(access, dict) and _same(access, measurement(_number(access.get('value')),
             unit='seconds', source='hash_decode_resident_validation_amplitudes')),
             'Acceso a datos requiere observación independiente en segundos')
    warmups, observations = value['warmups'], value['measurements']
    _require(isinstance(warmups, list) and 1 <= len(warmups) <= 10, 'Warmups integrales incompletos o ficticios')
    _observations(warmups, warmup_ids[:len(warmups)], 'warmup', family)
    _observations(observations, ids, 'measurement', family)
    warmup_ok = len(warmups) == 10 and all(row['prediction_status'] == 'PREDICTION_AVAILABLE' for row in warmups)
    if not warmup_ok:
        _require(warmups[-1]['prediction_status'] == 'FAILURE'
                 and all(row['prediction_status'] == 'NOT_MEASURED' for row in observations),
                 'Warmup cortado sin fallo o medición tras calentamiento fallido')
    complete = warmup_ok and all(row['prediction_status'] == 'PREDICTION_AVAILABLE' for row in observations)
    if warmup_ok and not complete:
        _require(any(row['prediction_status'] == 'FAILURE' for row in observations),
                 'Medición detenida sin causa de fallo')
    record = value['record']
    validate_cost_record(record, policy)
    _require(record['status'] in ('MEASURED', 'PARTIALLY_MEASURED'), 'Registro integral no observado')
    environment = record['environment']
    _require(type(environment['threads']) is int and environment['threads'] == 4
             and type(environment['seed']) is int and environment['seed'] == 42
             and environment['cuda_available'] is False
             and type(environment['gpu_count']) is int and environment['gpu_count'] == 0,
             'Entorno integral distinto de CPU/cuatro hilos/seed42')
    expected['environment'] = deepcopy(environment)
    expected['status'] = 'PARTIALLY_MEASURED'
    if complete:
        samples = [_number(row['elapsed_seconds']) for row in observations]
        expected['latency_batch1'].update(status='MEASURED', samples_seconds=samples,
            warmups_completed=measurement(10, unit='count', source='integral_completed_warmups'),
            median_seconds=measurement(float(np.median(samples)), unit='seconds', source='integral_100_latencies'),
            p95_seconds=measurement(float(np.percentile(samples, 95, method='linear')), unit='seconds', source='integral_100_latencies'))
        for key in STAGES:
            expected['timings'][key] = measurement(float(sum(row['timings'][key] for row in observations)),
                                                  unit='seconds', source='integral_observation_stages')
        expected['timings']['full_inference_wall_seconds'] = measurement(float(sum(samples)), unit='seconds', source='independent_integral_clock')
    fit = record['timings']['fit_wall_seconds']
    if fit['status'] == 'MEASURED':
        expected['timings']['fit_wall_seconds'] = measurement(_number(fit['value']), unit='seconds', source='previously_observed_same_fit')
    rss = record['resources']['process_peak_RSS_bytes']
    expected['resources']['process_peak_RSS_bytes'] = measurement(_number(rss['value'], integer=True), unit='bytes',
        source='Linux getrusage process peak; separate from supervisor sampled RSS')
    _require(isinstance(inventory, list) and bool(inventory), 'Falta inventario externo identificado')
    expected['artifacts'] = deepcopy(inventory)
    expected['artifact_manifest_status'] = 'MEASURED'
    for key, entries in (('model_only_size_bytes', [item for item in inventory if item['role'] == 'model']),
                         ('deployment_artifacts_size_bytes', inventory)):
        expected['resources'][key] = measurement(sum(_number(item['size_bytes']['value'], integer=True) for item in entries),
                                                unit='bytes', source='unique_integral_deployment_inventory')
    outcomes = expected['prediction_outcomes']
    outcomes['rows'] = [{key: row[key] for key in ('window_id', 'prediction_status', 'reason')} for row in observations]
    outcomes['counts'] = {state: sum(row['prediction_status'] == state for row in observations) for state in PREDICTION_STATES}
    missing = outcomes['counts']['NOT_MEASURED']
    outcomes['status'] = 'NOT_MEASURED' if missing == 100 else 'PARTIALLY_RECORDED' if missing else 'RECORDED'
    validate_cost_record(expected, policy)
    if complete:
        candidate = deepcopy(expected)
        candidate['status'] = 'MEASURED'
        try:
            validate_cost_record(candidate, policy)
        except ValueError:
            pass
        else:
            expected = candidate
    _require(_same(record, expected), 'Registro integral no reproduce observaciones, inventario o plantilla CPU')
    if model_only_costs is not None:
        secondary = model_only_costs['record']
        _require(_same(secondary['timings']['fit_wall_seconds']['value'], fit['value']), 'Tiempo de fit difiere de evidencia secundaria')
        _require(_same(secondary['resources']['model_only_size_bytes']['value'], record['resources']['model_only_size_bytes']['value']),
                 'Modelo integral distinto del inventario secundario')
        _require(rss['value'] >= secondary['resources']['process_peak_RSS_bytes']['value'],
                 'RSS máximo del mismo worker no puede disminuir')
    _require(not require_complete or record['status'] == 'MEASURED', 'COMPLETED requiere coste integral completo')
    return {'complete': record['status'] == 'MEASURED', 'method_hash': method['method_hash'],
            'record_sha256': digest_json(record), 'measurements': len(observations), 'warmups': len(warmups)}
