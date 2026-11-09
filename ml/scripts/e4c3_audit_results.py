#!/usr/bin/env python3
"""Independent, read-only E4-C3 audit; standard library, zero neural inference.

Reconstructs supports and reference cohorts from the frozen authorized inventory,
checks the SQLite journal against the exported rows, and derives statistics without
importing the campaign planner, predictor, or analysis implementation. Output is a
NEW receipt. It never writes source data, checkpoints, journals or historical work.

Example (only AFTER the campaign and analysis have completed):
  python ml/scripts/e4c3_audit_results.py --root . \
    --campaign private/e4c3-mitbih-completo \
    --analysis private/e4c3-mitbih-completo/analysis \
    --output private/e4c3-mitbih-completo/independent-audit.json
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sqlite3

VALIDATION = frozenset('108 116 118 203 209 212 217 233'.split())
TRAIN = frozenset('100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234'.split())
LENGTHS = (5, 7, 10)
TAU = 0.21533401574318606
CLASSES = ('N', 'AFIB')
TERMINAL = ('COMPLETED', 'FAILED', 'INTERRUPTED')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def object_hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_hash(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'Expected a regular nonsymlink file: {path}')
    before = path.stat()
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    after = path.stat()
    if (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
            after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
        raise ValueError(f'Input changed while being read: {path}')
    return h.hexdigest()


def load_json(path):
    with Path(path).open(encoding='utf-8') as stream:
        return json.load(stream)


def load_rows(path):
    with Path(path).open(encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


class Audit:
    def __init__(self):
        self.checks = 0
        self.errors = []

    def check(self, condition, message):
        self.checks += 1
        if not condition:
            self.errors.append(message)
        return bool(condition)

    def equal(self, actual, expected, path='value'):
        """Subset comparison: extra narrative fields do not hide missing numbers."""
        if isinstance(expected, dict):
            if not self.check(isinstance(actual, dict), f'{path}: expected object'):
                return
            for key, value in expected.items():
                if self.check(key in actual, f'{path}.{key}: missing'):
                    self.equal(actual[key], value, f'{path}.{key}')
        elif isinstance(expected, list):
            if not self.check(isinstance(actual, list) and len(actual) == len(expected), f'{path}: list size'):
                return
            for i, value in enumerate(expected):
                self.equal(actual[i], value, f'{path}[{i}]')
        elif type(expected) is float:
            self.check(type(actual) in (int, float) and math.isfinite(actual) and
                       math.isclose(actual, expected, rel_tol=2e-11, abs_tol=2e-11),
                       f'{path}: {actual!r} != {expected!r}')
        else:
            self.check(actual == expected and not (type(actual) is bool and type(expected) is int),
                       f'{path}: {actual!r} != {expected!r}')


def reference(intervals, start, stop):
    """Intersect reference runs, keeping unknown time and nonbinary rhythms."""
    counts = Counter()
    covered = 0
    previous = start
    labels = []
    for interval in intervals:
        a, b = max(start, interval['start_tick']), min(stop, interval['end_tick'])
        if a >= b:
            continue
        if a < previous:
            raise ValueError('Overlapping annotated runs')
        previous = b
        label = interval['label']
        if label is not None:
            if label not in labels:
                labels.append(label)
            counts[label] += b - a
            covered += b - a
    pure = covered == stop - start and len(counts) == 1
    only = labels[0] if pure else None
    binary = {'(N': 'N', '(AFIB': 'AFIB'}.get(only)
    disposition = 'uncovered' if covered < stop - start else 'pure_binary' if binary else 'nonbinary' if pure else 'mixed'
    return {'label': binary, 'disposition': disposition, 'annotation_labels': labels,
            'label_ticks': dict(counts), 'covered_ticks': covered, 'duration_ticks': stop - start}


def reconstruct_plan(protocol, inventory, audit):
    records = sorted(inventory['records'], key=lambda r: (r['split'] != 'validation', r['record_id']))
    ids = [r['record_id'] for r in records]
    audit.check(len(ids) == 36 and set(ids) == VALIDATION | TRAIN, 'Exact 36 authorized records')
    audit.check(len({r['group_id'] for r in records}) == 35, 'Exact 35 participants')
    prior_groups = {}
    wanted = []
    serial_instant = 0
    for rec in records:
        rid = rec['record_id']
        split = 'validation' if rid in VALIDATION else 'train'
        group = 'mitdb_subject_' + ('201_202' if rid in ('201', '202') else rid)
        audit.check(rec['split'] == split and rec['group_id'] == group, f'{rid}: original split/group')
        audit.check(group not in prior_groups or prior_groups[group] == split, f'{rid}: no participant across splits')
        prior_groups[group] = split
        audit.check(rec['ticks_per_second'] == 360 and rec['channel_name'] == 'MLII' and rec['unit'] == 'mV', f'{rid}: native MLII contract')
        audit.check(rec['start_tick'] == 0 and rec['end_tick'] == 650000, f'{rid}: complete authorized record')
        intervals = rec.get('annotation_intervals', rec.get('rhythm_intervals'))
        base = {k: rec[k] for k in ('record_id', 'group_id', 'split', 'channel_index', 'channel_name', 'unit', 'ticks_per_second')}
        for end in range(3600, rec['end_tick'] + 1, 1800):
            refs = {length: reference(intervals, end - 360 * length, end) for length in LENGTHS}
            common = refs[5]['label'] if refs[5]['label'] == refs[7]['label'] == refs[10]['label'] else None
            offset = serial_instant % 3
            for length in LENGTHS[offset:] + LENGTHS[:offset]:
                wanted.append({**base, 'kind': 'common', 'job_id': f'common:{rid}:{end}:{length}',
                               'instant_id': f'mitbih:{rid}:{end}', 'start_tick': end - 360 * length,
                               'end_tick': end, 'length_seconds': length, 'reference': refs[length],
                               'common_reference': common})
            serial_instant += 1
        wanted.append({**base, 'kind': 'initial5', 'job_id': f'initial5:{rid}:1800:5',
                       'instant_id': f'mitbih:{rid}:1800', 'start_tick': 0, 'end_tick': 1800,
                       'length_seconds': 5, 'reference': reference(intervals, 0, 1800), 'common_reference': None})
    planned_scientific = [j for j in protocol['jobs'] if j['kind'] != 'parity']
    audit.equal(planned_scientific, wanted, 'protocol.jobs.scientific')
    audit.check(len(wanted) == 38916 and serial_instant == 12960, 'Complete common and initial-support inventory')
    parity = [j for j in protocol['jobs'] if j['kind'] == 'parity']
    audit.check(len(parity) == 6 and protocol['jobs'][:6] == parity, 'Six parity operations precede all campaign operations')
    audit.check([(j['record_id'], j['length_seconds']) for j in parity] ==
                [(rid, length) for rid in ('108', '203') for length in LENGTHS], 'Parity covers N and AFIB at all lengths')
    by_key = {(j['record_id'], j['end_tick'], j['length_seconds']): j for j in wanted}
    for j in parity:
        key = j['record_id'], j['end_tick'], j['length_seconds']
        if audit.check(key in by_key, f'{j["job_id"]}: parity support in independent plan'):
            expected = dict(by_key[key]); expected.update(kind='parity', job_id=j['job_id'])
            audit.equal(j, expected, f'parity.{j["job_id"]}')
    audit.check([j['sequence'] for j in protocol['jobs']] == list(range(len(protocol['jobs']))), 'Monotone unique planned sequence')
    audit.check(len({j['job_id'] for j in protocol['jobs']}) == len(protocol['jobs']) == 38922, 'Unique planned keys including parity')
    audit.check(protocol['decision_policy']['tau'] == TAU and protocol['decision_policy']['comparison'] == '>' and
                protocol['decision_policy']['tie'] == 'N', 'Frozen threshold and strict tie rule')
    audit.equal(protocol['budget'], {'planned_ensembles': 38922, 'planned_members': 116766,
        'ensemble_limit': 40000, 'member_limit': 120000, 'automatic_retry': False, 'trained_warmup': 0}, 'protocol.budget')
    return records, wanted


def audit_ledger(path, protocol, protocol_hash, exported, audit):
    """SQLite URI read-only; no PRAGMA, journal constructor, update or checkpoint."""
    uri = Path(path).resolve().as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True) as connection:
        connection.row_factory = sqlite3.Row
        meta = {r['key']: json.loads(r['value']) for r in connection.execute('SELECT key,value FROM metadata')}
        audit.equal(meta, {'protocol_sha256': protocol_hash, 'plan_sha256': object_hash(protocol['jobs']),
                          'ensemble_limit': 40000, 'member_limit': 120000, 'jobs': 38922}, 'ledger.metadata')
        operations = connection.execute('SELECT * FROM operations ORDER BY sequence').fetchall()
        events = defaultdict(list)
        for item in connection.execute('SELECT * FROM events ORDER BY sequence'):
            events[item['job_id']].append(dict(item))
    audit.check(len(operations) == len(protocol['jobs']) == len(exported), 'Journal / plan / export cardinality')
    audit.check(set(events).issubset({j['job_id'] for j in protocol['jobs']}), 'No unplanned journal events')
    statuses = Counter(); reserves = attempts = 0
    rows_by_id = {r['job_id']: r for r in exported}
    audit.check(len(rows_by_id) == len(exported), 'No duplicated exported keys')
    for op, job in zip(operations, protocol['jobs']):
        jid = job['job_id']; prefix = f'ledger.{jid}'
        audit.check(op['job_id'] == jid and op['sequence'] == job['sequence'] and
                    op['identity'] == object_hash(job) and json.loads(op['job_json']) == job, prefix + ': immutable job identity')
        status = op['status']; statuses[status] += 1
        reserve, attempted = op['reserved'], op['attempted_members']
        audit.check(reserve in (0, 1) and 0 <= attempted <= 3 and attempted <= 3 * reserve, prefix + ': reservation units')
        reserves += reserve; attempts += attempted
        audit.check(status in TERMINAL, prefix + ': complete final campaign; pending/reserved must remain explicit')
        if status in TERMINAL:
            audit.check(reserve == 1 and bool(op['started']) and bool(op['finished']), prefix + ': terminal has reservation and timestamps')
        payload = json.loads(op['result_json']) if op['result_json'] else {'status': status, 'predicted_class': None}
        expected = {**job, **payload, 'reserved_ensemble_units': reserve, 'reserved_member_units': reserve * 3, 'member_forwards': attempted}
        audit.check(rows_by_id.get(jid) == expected, prefix + ': exported row is exact durable result')
        audit.check(payload['status'] == status, prefix + ': ledger and payload status')
        names = [e['event'] for e in events[jid]]
        audit.check(names.count('RESERVED') == reserve and names.count('MEMBER_ATTEMPT') == attempted,
                    prefix + ': exact attempt/event accounting')
        expected_names = ['RESERVED'] + ['MEMBER_ATTEMPT'] * attempted + [status] if status in TERMINAL else []
        audit.check(names == expected_names, prefix + ': no repeat/retry or out-of-order terminal events')
        member_events = [json.loads(e['detail']) for e in events[jid] if e['event'] == 'MEMBER_ATTEMPT']
        audit.check(member_events == [{'index': i, 'seed': 42 + i} for i in range(attempted)], prefix + ': ordered member attempts')
        if status != 'COMPLETED':
            audit.check(payload.get('predicted_class') is None, prefix + ': unavailable is not N')
        else:
            audit.check(attempted == 3 and payload.get('member_forwards') == 3, prefix + ': complete three-member result')
    audit.check(reserves <= 40000 and reserves * 3 <= 120000 and attempts <= reserves * 3, 'New budget ceiling maintained')
    return {'planned': len(operations), 'status_counts': dict(statuses), 'reserved_ensembles': reserves,
            'reserved_members': reserves * 3, 'member_call_attempts': attempts,
            'reserved_not_attempted_members': reserves * 3 - attempts,
            'reserved_units_do_not_refund_failures': True, 'attempts_are_durable_pre_call_counters': True}


def audit_predictions(rows, protocol, audit):
    authority = protocol['members']
    parity_checks = []
    for row in rows:
        prefix = row['job_id']
        if row['status'] != 'COMPLETED':
            continue
        members = row.get('members', [])
        if not audit.check(len(members) == 3, prefix + ': three member certificates'):
            continue
        for i, (member, expected) in enumerate(zip(members, authority)):
            audit.check(all(member.get(k) == expected[k] for k in ('configuration', 'seed', 'epoch', 'checkpoint_sha256')),
                        prefix + f': member {i} checkpoint identity')
            scores = member.get('scores', [])
            logits = member.get('logits', [])
            audit.check(len(scores) == 2 and all(type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 1 for v in scores)
                        and abs(math.fsum(scores) - 1) <= 2e-6, prefix + f': member {i} finite normalized scores')
            audit.check(len(logits) == 2 and all(type(v) in (int, float) and math.isfinite(v) for v in logits),
                        prefix + f': member {i} finite logits')
            audit.check(member.get('tensor_sha256') == row.get('tensor_sha256'), prefix + ': same tensor for every member')
        score = math.fsum(m['scores'][1] for m in members) / 3
        prediction = 'AFIB' if score > TAU else 'N'
        audit.check(row.get('ensemble_score') == score and row.get('predicted_class') == prediction,
                    prefix + ': exact mean and unchanged decision')
        audit.equal(row.get('decision_certificate'), {'score': score, 'tau': TAU, 'tie': 'N',
                    'member_seeds': [42, 43, 44], 'predicted_class': prediction,
                    'rule': 'math_fsum_cpu_afib_scores_mean3_strict_gt'}, prefix + '.decision_certificate')
        audit.check(row.get('tensor_shape') == [1, row['length_seconds'] * 360, 1], prefix + ': real input length')
        audit.check(row.get('model_state_unchanged') is True and row.get('device') == 'cpu' and
                    row.get('precision') == 'float32' and row.get('batch') == 1 and row.get('threads') == 4,
                    prefix + ': unchanged model state and measured conditions')
        audit.check(row.get('manifest_sha256') == protocol['selected_manifest_sha256'] and
                    row.get('ensemble_sha256') == protocol['ensemble_sha256'] and
                    row.get('decision_policy_sha256') == protocol['decision_policy']['sha256'], prefix + ': frozen identities')
        audit.check(all(type(row.get(k)) in (int, float) and math.isfinite(row[k]) and row[k] >= 0
                        for k in ('preparation_seconds', 'inference_seconds', 'total_seconds')), prefix + ': finite monotonic durations')
        audit.check(row.get('inference_seconds') == math.fsum(m['forward_seconds'] for m in members), prefix + ': inference sums member forward + softmax')
        if row['kind'] == 'parity':
            old = row['historical_expected']
            ok = old['tensor_sha256'] == row['tensor_sha256'] and old['predicted_class'] == prediction
            for a, b in zip(old['members'], members):
                ok = ok and all(a[k] == b[k] for k in ('configuration', 'seed', 'epoch', 'checkpoint_sha256'))
                ok = ok and all(math.isclose(x, y, abs_tol=1e-7, rel_tol=1e-6)
                                for key in ('scores', 'logits') for x, y in zip(a[key], b[key]))
            ok = ok and math.isclose(old['ensemble_score'], score, abs_tol=1e-7, rel_tol=1e-6)
            audit.check(ok, prefix + ': historical exact support parity')
            parity_checks.append({'job_id': prefix, 'status': 'PASS' if ok else 'FAIL'})
    audit.check(len(parity_checks) == 6, 'All six parity checks have completed outputs')
    return parity_checks


def divide(n, d):
    return n / d if d else None


def metrics(matrix):
    """Independent fixed two-class accounting, with a separate unavailable column."""
    support = dict(zip(CLASSES, map(sum, matrix)))
    total = sum(support.values()); answered = sum(sum(r[:2]) for r in matrix)
    stats = {}
    for conditional in (False, True):
        classes = {}
        for i, label in enumerate(CLASSES):
            hits = matrix[i][i]
            wrong_positive = matrix[1-i][i]
            missed = matrix[i][1-i]
            unavailable = 0 if conditional else matrix[i][2]
            denom = hits + missed + unavailable
            classes[label] = {'support': denom, 'tp': hits, 'fp': wrong_positive,
                              'fn': missed + unavailable, 'wrong_class_fn': missed,
                              'unavailable_as_miss': unavailable,
                              'precision': divide(hits, hits + wrong_positive),
                              'recall': divide(hits, denom),
                              'f1': divide(2*hits, 2*hits + wrong_positive + missed + unavailable)}
        absent = [c for c in CLASSES if classes[c]['support'] == 0]
        macro = None if absent or any(classes[c]['f1'] is None for c in CLASSES) else math.fsum(classes[c]['f1'] for c in CLASSES)/2
        stats['conditional_on_response' if conditional else 'operational'] = {
            'n': answered if conditional else total, 'by_class': classes, 'macro_f1': macro,
            'macro_f1_estimable': macro is not None, 'missing_reference_classes': absent,
            'sensitivity_afib': classes['AFIB']['recall'], 'precision_afib': classes['AFIB']['precision'],
            'specificity': classes['N']['recall']}
    return {**stats, 'matrix': matrix, 'n': total, 'answered': answered, 'unavailable': total-answered,
            'unavailable_by_class': dict(zip(CLASSES, [r[2] for r in matrix])), 'coverage': divide(answered,total),
            'reference_support': support, 'TN': matrix[0][0], 'FP': matrix[0][1], 'FN': matrix[1][0], 'TP': matrix[1][1],
            'row_percent': [[divide(100*v, support[CLASSES[i]]) for v in r] for i,r in enumerate(matrix)]}


def prediction(row):
    return row.get('predicted_class') if row['status'] == 'COMPLETED' else None


def ranking(rows):
    scored = [r for r in rows if prediction(r) in CLASSES]
    labels = [r['reference']['label'] == 'AFIB' for r in scored]
    positives = sum(labels); negatives = len(labels)-positives
    result = {'n': len(scored), 'positive_n': positives, 'negative_n': negatives,
              'excluded_without_score_or_answer': len(rows)-len(scored), 'roc_auc': None, 'average_precision': None}
    if positives and negatives:
        # Ascending midranks calculate the Mann-Whitney area, including score ties.
        grouped = defaultdict(list)
        for r in scored:
            grouped[r['ensemble_score']].append(r['reference']['label'] == 'AFIB')
        rank_offset = 0; positive_rank_sum = 0.0
        for score in sorted(grouped):
            count = len(grouped[score]); p = sum(grouped[score])
            positive_rank_sum += p*(rank_offset+(count+1)/2)
            rank_offset += count
        result['roc_auc'] = (positive_rank_sum-positives*(positives+1)/2)/(positives*negatives)
        used = tp = 0; terms = []
        for score in sorted(grouped, reverse=True):
            p = sum(grouped[score]); used += len(grouped[score]); tp += p
            terms.append((p/positives)*(tp/used))
        result['average_precision'] = math.fsum(terms)
    return result


def population(rows):
    rows = list(rows); matrix = [[0,0,0],[0,0,0]]
    for row in rows:
        i = CLASSES.index(row['reference']['label']); pred = prediction(row)
        matrix[i][CLASSES.index(pred) if pred else 2] += 1
    return {**metrics(matrix), 'records': sorted({r['record_id'] for r in rows}),
            'groups': sorted({r['group_id'] for r in rows}), 'participants': len({r['group_id'] for r in rows}),
            'ranking': ranking(rows)}


def weighted_population(rows, all_groups):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['group_id']].append(r)
    parts = [[[] for _ in range(3)] for _ in range(2)]
    weights = {}
    for group, items in sorted(grouped.items()):
        w = 1/(len(grouped)*len(items))
        weights[group] = {'n': len(items), 'participant_weight': 1/len(grouped), 'weight_per_support': w}
        for r in items:
            i = CLASSES.index(r['reference']['label']); p = prediction(r)
            parts[i][CLASSES.index(p) if p else 2].append(w)
    matrix = [[math.fsum(cell) for cell in row] for row in parts]
    return {**metrics(matrix), 'participant_weights': weights, 'groups_without_eligible_support': sorted(set(all_groups)-set(grouped))}


def category(row):
    ref = row['reference']
    return ref['label'] if ref['disposition'] == 'pure_binary' else ref['disposition']+':'+'|'.join(ref['annotation_labels'])


def compare_lengths(by_length):
    output = {}; base = {r['instant_id']:r for r in by_length[10]}
    bm = population(by_length[10])
    for length in (5,7):
        alt = {r['instant_id']:r for r in by_length[length]}
        if base.keys() != alt.keys():
            raise ValueError('Independent paired cohort is not paired')
        counts = Counter(); changed = []
        for key, a in base.items():
            b = alt[key]; label = a['reference']['label']
            x,y = prediction(a),prediction(b); correct = x == label,y == label
            kind = {(True,True):'both_correct',(False,True):'corrected_error',(True,False):'new_error',(False,False):'both_incorrect'}[correct]
            counts[kind] += 1
            if x != y:
                changed.append({'instant_id':key,'record_id':a['record_id'],'group_id':a['group_id'],
                                'end_tick':a['end_tick'],'reference':label,'prediction_10':x,
                                'prediction_alternative':y,'classification':kind})
        am = population(by_length[length]); differences = {}
        for field in ('macro_f1','sensitivity_afib','precision_afib','specificity'):
            x,y = am['operational'][field],bm['operational'][field]
            differences[field+'_percentage_points'] = None if x is None or y is None else (x-y)*100
        differences['coverage_percentage_points'] = None if bm['coverage'] is None else (am['coverage']-bm['coverage'])*100
        output[str(length)] = {'reference_length':10,'alternative_length':length,'n':len(base),
                              'counts':{key:counts[key] for key in ('both_correct','corrected_error','new_error','both_incorrect')},
                              'differences':differences,'discordances':changed}
    return output


def partition(rows, records, split):
    recs = [r for r in records if r['split'] == split]
    record_ids = [r['record_id'] for r in recs]; groups = sorted({r['group_id'] for r in recs})
    common = [r for r in rows if r['split'] == split and r['kind'] == 'common']
    eligible = {length:{r['instant_id']:r for r in common if r['length_seconds'] == length and
                r['reference']['disposition'] == 'pure_binary'} for length in LENGTHS}
    paired_ids = sorted(set(eligible[5]) & set(eligible[7]) & set(eligible[10]))
    paired_ids = [key for key in paired_ids if len({eligible[length][key]['reference']['label'] for length in LENGTHS}) == 1]
    paired_set = set(paired_ids)
    paired = {length:[r for r in common if r['length_seconds'] == length and r['instant_id'] in paired_set] for length in LENGTHS}
    pure = {length:list(eligible[length].values()) for length in LENGTHS}
    result = {'split':split,'records':record_ids,'groups':groups,'participants':len(groups),
              'planned_common_instants':len({r['instant_id'] for r in common}),'paired_instants':len(paired_ids),
              'paired_instant_ids':paired_ids,'cohorts':{},'composition_common_grid':{},'other_rhythm_predictions':{},
              'comparisons_vs_10':compare_lengths(paired),'influence_remove_one_participant':{}}
    for cohort, selected in (('paired_common',paired),('pure_per_length',pure)):
        result['cohorts'][cohort] = {}
        for length, items in selected.items():
            result['cohorts'][cohort][str(length)] = {**population(items),
                'by_record':{rid:population(r for r in items if r['record_id'] == rid) for rid in sorted(record_ids)},
                'by_participant':{g:population(r for r in items if r['group_id'] == g) for g in groups},
                'participant_weighted':weighted_population(items, groups)}
    for length in LENGTHS:
        selected = [r for r in common if r['length_seconds'] == length]
        result['composition_common_grid'][str(length)] = dict(Counter(category(r) for r in selected))
        other = defaultdict(list)
        for r in selected:
            if r['reference']['disposition'] != 'pure_binary':
                other[category(r)].append(r)
        result['other_rhythm_predictions'][str(length)] = {}
        for key, items in sorted(other.items()):
            c = Counter(prediction(r) for r in items); n = len(items); available = n-c[None]
            result['other_rhythm_predictions'][str(length)][key] = {'n':n,'N':c['N'],'AFIB':c['AFIB'],
                'unavailable':c[None],'AFIB_fraction_all_planned':divide(c['AFIB'],n),
                'AFIB_fraction_answered':divide(c['AFIB'],available),'coverage':divide(available,n),'not_binary_normal_reference':True}
    for group in groups:
        remaining = {L:[r for r in items if r['group_id'] != group] for L,items in paired.items()}
        result['influence_remove_one_participant'][group] = {
            'lengths':{str(L):population(items) for L,items in remaining.items()},'comparisons_vs_10':compare_lengths(remaining)}
    initial = [r for r in rows if r['split'] == split and r['kind'] == 'initial5']
    initial_binary = [r for r in initial if r['reference']['disposition'] == 'pure_binary']
    result['initial5_separate'] = {'planned_n':len(initial),'composition':dict(Counter(category(r) for r in initial)),
                                  'binary_pure':population(initial_binary)}
    result['operational_pure_with_initial5'] = {str(L):population(pure[L]+(initial_binary if L == 5 else [])) for L in LENGTHS}
    return result


def distribution(values):
    values = sorted(v for v in values if v is not None and math.isfinite(v))
    def q(p):
        at = p*(len(values)-1); left = int(at); right = math.ceil(at)
        return values[left]+(values[right]-values[left])*(at-left)
    return {'n':len(values),'minimum':values[0] if values else None,'maximum':values[-1] if values else None,
            'median':q(.5) if values else None,'p95':q(.95) if values else None}


def costs(rows):
    output = {}
    for split in ('validation','train'):
        output[split] = {}
        for length in LENGTHS:
            items = [r for r in rows if r['split'] == split and r['kind'] == 'common' and r['length_seconds'] == length]
            times = {}
            for field in ('preparation_seconds','inference_seconds','total_seconds'):
                values = [r.get(field) for r in items]
                times[field] = {**distribution(values),'sum':math.fsum(v for v in values if v is not None),
                                'missing_n':sum(v is None for v in values)}
            output[split][str(length)] = {'planned_n':len(items),'reused_n':0,
                'by_status':dict(Counter(r['status'] for r in items)),'times':times}
    return output


def scientific_accounting(protocol, rows):
    scientific = [r for r in rows if r['kind'] != 'parity']
    return {'planned_all':len(protocol['jobs']),'result_rows':len(rows),'missing_results':len(protocol['jobs'])-len(rows),
            'result_status_counts':dict(Counter(r['status'] for r in rows)),
            'scientific_kind_counts':dict(Counter(r['kind'] for r in scientific)),
            'scientific_status_counts':dict(Counter(r['status'] for r in scientific)),
            'scientific_available':sum(prediction(r) is not None for r in scientific),
            'scientific_unavailable':sum(prediction(r) is None for r in scientific),'scientific_reused':0}


def independent_temporal(records, rows):
    """Independent publication sweep using only causal support-close times.

    References and published states are intersected as half-open intervals. A
    prefix at time t uses only closes strictly before t; a publication at t takes
    effect at t. This prevents retrospective support coloring from being counted
    as detection before the model could have produced its answer.
    """
    from bisect import bisect_left, bisect_right

    profiles = {}
    for length, stride in ((10,10),(10,5),(7,5),(5,5)):
        by_record = []
        for record in records:
            if record['split'] != 'validation':
                continue
            rid = record['record_id']; fs = record['ticks_per_second']; eof = record['end_tick']
            refs = []; cursor = 0
            original = record.get('annotation_intervals',record.get('rhythm_intervals'))
            for item in original:
                if item['start_tick'] > cursor:
                    refs.append({'start_tick':cursor,'end_tick':item['start_tick'],'label':None})
                a,b,label = item['start_tick'],item['end_tick'],item['label']
                if refs and refs[-1]['label'] == label and refs[-1]['end_tick'] == a:
                    refs[-1]['end_tick'] = b
                else:
                    refs.append({'start_tick':a,'end_tick':b,'label':label})
                cursor = b
            if cursor < eof:
                refs.append({'start_tick':cursor,'end_tick':eof,'label':None})
            ref_starts = [r['start_tick'] for r in refs]
            def ref_at(t):
                i = bisect_right(ref_starts,t)-1
                return refs[i]['label'] if i >= 0 and t < refs[i]['end_tick'] else None
            def ref_before(t):
                i = bisect_left(ref_starts,t)-1
                return refs[i]['label'] if i >= 0 and t <= refs[i]['end_tick'] else None
            first = (5 if length == 5 else 10)*fs
            closes = list(range(first,eof+1,stride*fs))
            present = {r['end_tick']:r for r in rows if r['record_id'] == rid and r['length_seconds'] == length}
            states = [prediction(present[t]) if t in present else None for t in closes]
            def state_before(t):
                i = bisect_left(closes,t)-1
                return states[i] if i >= 0 else None
            events = [{'tick':t,'state':states[i],'previous_state':states[i-1] if i else None,
                       'activation':states[i] == 'AFIB' and (not i or states[i-1] != 'AFIB')}
                      for i,t in enumerate(closes)]
            intervals = [(0,min(first,eof),None)]
            intervals.extend((t,min(t+stride*fs,eof),states[i]) for i,t in enumerate(closes) if t < eof)
            afib = [r for r in refs if r['label'] == '(AFIB']; episodes = []
            for i,run in enumerate(afib):
                a,b = run['start_tick'],run['end_tick']
                within = [e for e in events if a <= e['tick'] < b]
                responses = [e['tick'] for e in within if e['state'] == 'AFIB']
                activations = [e['tick'] for e in within if e['activation']]
                horizon = min(eof,b+10*fs,afib[i+1]['start_tick'] if i+1 < len(afib) else eof)
                post = [e['tick'] for e in events if b <= e['tick'] < horizon and e['state'] == 'AFIB']
                previous_reference = ref_before(a); prior = state_before(a)
                episodes.append({'record_id':rid,'group_id':record['group_id'],'start_tick':a,'end_tick':b,
                    'duration_seconds':(b-a)/fs,'start_seconds':a/fs,'end_seconds':b/fs,
                    'left_censored_by_record':a == 0,'right_censored_by_record':b == eof,
                    'onset_preceded_by_unknown_reference':a > 0 and previous_reference is None,
                    'onset_observed':a > 0 and previous_reference is not None,'previous_reference':previous_reference,
                    'prior_published_state':prior,'already_afib_before_onset':prior == 'AFIB',
                    'any_published_afib_state_during':any(s == 'AFIB' and left < b and right > a for left,right,s in intervals),
                    'afib_responses_during':len(responses),'any_afib_response_during':bool(responses),
                    'first_afib_response_tick':responses[0] if responses else None,
                    'first_response_delay_seconds':(responses[0]-a)/fs if responses else None,
                    'new_activations_during':len(activations),'any_new_activation_during':bool(activations),
                    'first_new_activation_tick':activations[0] if activations else None,
                    'first_new_activation_delay_seconds':(activations[0]-a)/fs if activations else None,
                    'without_afib_response_during':not responses,'post_episode_observation_start_tick':b,
                    'post_episode_observation_end_tick':horizon,'post_episode_horizon_seconds':10,
                    'post_episode_horizon_clipped':horizon < b+10*fs,
                    'first_post_episode_afib_response_tick':post[0] if post else None,
                    'first_post_episode_response_after_end_seconds':(post[0]-b)/fs if post else None,
                    'response_only_after_episode_in_fixed_horizon':not responses and bool(post)})
            normal = [r for r in refs if r['label'] == '(N']
            normal_ticks = sum(r['end_tick']-r['start_tick'] for r in normal)
            on_normal = Counter(); runs = []; carry = []
            for n in normal:
                a,b = n['start_tick'],n['end_tick']; local = []
                for left,right,state in intervals:
                    x,y = max(a,left),min(b,right)
                    if x >= y:
                        continue
                    on_normal[state] += y-x
                    if state == 'AFIB':
                        if local and local[-1][1] == x:
                            local[-1][1] = y
                        else:
                            local.append([x,y])
                for x,y in local:
                    prior = state_before(x); before = ref_before(x)
                    is_activation = any(e['tick'] == x and e['activation'] for e in events)
                    carried = x == a and prior == 'AFIB' and not is_activation
                    if carried:
                        carry.append({'tick':x,'previous_reference':before})
                    runs.append({'start_tick':x,'end_tick':y,'duration_seconds':(y-x)/fs,
                        'previous_state':prior,'reference_before_start':before,'carried_at_N_entry':carried,
                        'entry_kind':'carried_at_N_entry' if carried else 'new_activation',
                        'right_censored_by_N_end':y == b,'right_censored_by_record':y == eof})
            false = []
            for e in events:
                t = e['tick']
                if not e['activation'] or ref_at(t) != '(N':
                    continue
                before = ref_before(t)
                kind = 'within_N' if before == '(N' else 'record_start' if t == 0 else 'entry_from_AFIB' if before == '(AFIB' else 'entry_from_unknown' if before is None else 'entry_from_other_rhythm'
                false.append({'tick':t,'previous_state':e['previous_state'],'reference_before':before,'entry_kind':kind})
            hours = normal_ticks/fs/3600
            by_record.append({'record_id':rid,'group_id':record['group_id'],'split':'validation',
                'length_seconds':length,'stride_seconds':stride,'ticks_per_second':fs,'start_tick':0,'end_tick':eof,
                'trace':{'first_decision_tick':closes[0] if closes else None,'last_decision_tick':closes[-1] if closes else None,
                    'scheduled_decisions':len(closes),'available_decisions':sum(s is not None for s in states),
                    'missing_or_unavailable_decisions':sum(s is None for s in states),'warmup_seconds':min(first,eof)/fs,
                    'tail_after_last_close_seconds':(eof-closes[-1])/fs if closes else 0.0},
                'afib_episodes':episodes,'episode_summary':{'total':len(episodes),
                    'with_response_during':sum(e['any_afib_response_during'] for e in episodes),
                    'without_response_during':sum(e['without_afib_response_during'] for e in episodes),
                    'already_afib_before_onset':sum(e['already_afib_before_onset'] for e in episodes),
                    'with_new_activation_during':sum(e['any_new_activation_during'] for e in episodes),
                    'response_only_after_episode':sum(e['response_only_after_episode_in_fixed_horizon'] for e in episodes),
                    'left_record_censored':sum(e['left_censored_by_record'] for e in episodes),
                    'right_record_censored':sum(e['right_censored_by_record'] for e in episodes),
                    'first_response_delays_responding_only':distribution(e['first_response_delay_seconds'] for e in episodes),
                    'first_activation_delays_activated_only':distribution(e['first_new_activation_delay_seconds'] for e in episodes)},
                'normal_reference':{'N_ticks':normal_ticks,'N_seconds':normal_ticks/fs,'N_hours':hours,
                    'available_seconds':(normal_ticks-on_normal[None])/fs,'unavailable_seconds':on_normal[None]/fs,
                    'published_AFIB_seconds':on_normal['AFIB']/fs,'AFIB_fraction_of_all_N_time':divide(on_normal['AFIB'],normal_ticks),
                    'new_false_activations':len(false),'new_false_activations_per_N_hour':divide(len(false),hours),
                    'activations_by_previous_state':dict(Counter(e['previous_state'] or 'unavailable' for e in false)),
                    'activations_by_reference_entry':dict(Counter(e['entry_kind'] for e in false)),
                    'activation_events':false,'carried_AFIB_entries':carry,'false_runs':runs,'false_run_count':len(runs),
                    'false_runs_per_N_hour':divide(len(runs),hours),'false_run_duration_seconds':distribution(r['duration_seconds'] for r in runs)}})
        eps = [e for r in by_record for e in r['afib_episodes']]
        hours = sum(r['normal_reference']['N_hours'] for r in by_record)
        false_n = sum(r['normal_reference']['new_false_activations'] for r in by_record)
        profiles[f'{length}/{stride}'] = {'by_record':by_record,'pooled':{
            'records':len(by_record),'participants':len({r['group_id'] for r in by_record}),
            'episodes':len(eps),'episodes_with_response':sum(e['any_afib_response_during'] for e in eps),
            'episodes_without_response':sum(e['without_afib_response_during'] for e in eps),
            'episodes_with_new_activation':sum(e['any_new_activation_during'] for e in eps),
            'episodes_prior_AFIB':sum(e['already_afib_before_onset'] for e in eps),
            'episodes_only_post_response':sum(e['response_only_after_episode_in_fixed_horizon'] for e in eps),
            'first_response_delays_responding_only':distribution(e['first_response_delay_seconds'] for e in eps),
            'N_hours':hours,'new_false_activations':false_n,'new_false_activations_per_N_hour':divide(false_n,hours),
            'AFIB_state_on_N_seconds':sum(r['normal_reference']['published_AFIB_seconds'] for r in by_record),
            'unavailable_on_N_seconds':sum(r['normal_reference']['unavailable_seconds'] for r in by_record),
            'false_run_duration_seconds':distribution(run['duration_seconds'] for r in by_record for run in r['normal_reference']['false_runs'])}}
    return {'post_episode_horizon_seconds':10,'profiles':profiles}


def run(args):
    root = args.root.resolve(); campaign = args.campaign.resolve(); analysis_dir = args.analysis.resolve()
    if args.output.exists():
        raise FileExistsError('Choose a new receipt path; historical receipts are never overwritten')
    audit = Audit()
    inputs = {'protocol':campaign/'protocol.json','inventory':campaign/'inventory.json',
              'freeze_receipt':campaign/'freeze-receipt.json','results':campaign/'results.jsonl',
              'summary':analysis_dir/'summary.json','temporal':analysis_dir/'temporal.json'}
    initial_hashes = {key:file_hash(path) for key,path in inputs.items()}
    protocol = load_json(inputs['protocol']); inventory = load_json(inputs['inventory'])
    freeze = load_json(inputs['freeze_receipt'])
    audit.check(freeze['protocol_sha256'] == initial_hashes['protocol'], 'Protocol matches original frozen receipt')
    audit.check(protocol['trained_forwards_before_freeze'] == 0 and protocol['test_access'] is False and
                protocol['new_training'] is False and protocol['app_modified'] is False, 'Frozen experimental limits')
    frozen_hashes = {**protocol['code_sha256'],**protocol['files_sha256']}
    for relative, expected in frozen_hashes.items():
        path = (root/relative).resolve()
        if not audit.check(path.is_relative_to(root), f'Frozen path within repository: {relative}'):
            continue
        raw_prefix = 'ml/data/raw/mitbih_original/1.0.0/'
        if relative.startswith(raw_prefix) and not audit.check(Path(relative).stem in VALIDATION | TRAIN, 'Forbidden raw input in frozen inventory'):
            continue
        audit.check(file_hash(path) == expected, f'Frozen byte identity: {relative}')
    records, wanted = reconstruct_plan(protocol, inventory, audit)
    rows = load_rows(inputs['results'])
    ledger = audit_ledger(campaign/'campaign.sqlite3',protocol,initial_hashes['protocol'],rows,audit)
    parity = audit_predictions(rows,protocol,audit)
    # Job references were independently reconstructed above, before reading any result.
    wanted_by_id = {j['job_id']:j for j in wanted}
    scientific = []
    for row in rows:
        if row['kind'] != 'parity':
            derived = {**row,'reference':wanted_by_id[row['job_id']]['reference']}
            scientific.append(derived)
    summaries = {split:partition(scientific,records,split) for split in ('validation','train')}
    timing = costs(scientific)
    expected = {'threshold_unchanged':TAU,'accounting':scientific_accounting(protocol,rows),
                'partitions':summaries,'cost':timing}
    audit.equal(load_json(inputs['summary']),expected,'analysis')
    # Temporal audit is separately derived from original clock boundaries below.
    temporal = independent_temporal(records,scientific)
    audit.equal(load_json(inputs['temporal']),temporal,'temporal')
    final_hashes = {key:file_hash(path) for key,path in inputs.items()}
    audit.check(initial_hashes == final_hashes,'Audit inputs unchanged throughout read-only verification')
    receipt = {'schema':'e4c3_independent_results_audit/1.0.0','utc':datetime.now(timezone.utc).isoformat(),
               'status':'PASS' if not audit.errors else 'FAIL','checks':audit.checks,'error_count':len(audit.errors),
               'errors':audit.errors,'input_sha256':initial_hashes,'auditor_sha256':file_hash(__file__),
               'independence':'standard library; no imports of planner, predictor, campaign metrics or temporal module',
               'trained_forwards':0,'new_training':False,'raw_amplitudes_decoded':False,'checkpoint_deserialization':False,
               'reserved_signal_annotation_prediction_files_opened':False,
               'ledger':ledger,'parity':parity,'recomputed':expected,'recomputed_temporal':temporal,
               'limits':['Source annotations and authorized population come from the frozen provenance inventory; this is not new independent expert annotation.',
                         'Member counters are durable reservations immediately before a call; an interruption can make these conservative upper bounds on completed forwards.',
                         'Numerical receipt agreement does not establish clinical efficacy or independent test performance.',
                         'PDF/SVG/HTML rendering and presentation are checked separately after generation.']}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf-8') as stream:
        json.dump(receipt,stream,ensure_ascii=False,indent=2,allow_nan=False);stream.write('\n')
    print(canonical({'status':receipt['status'],'checks':audit.checks,'errors':len(audit.errors),'trained_forwards':0,'output':str(args.output)}))
    return 0 if not audit.errors else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--campaign',type=Path,required=True)
    parser.add_argument('--analysis',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == '__main__':
    main()
