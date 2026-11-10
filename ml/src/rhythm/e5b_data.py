"""Sealed development-only score archives for E5-B; never loads trained models."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
from ml.scripts.e5a_compare_archives import ArchiveReader, references, check_metrics_identity

E5A = 'private/e5a-auditoria-ensemble/revision-20261109-01/'
RECORDS = ('108','116','118','203','209','212','217','233')
LEAVES = tuple([f'C1_{s}' for s in (42,43,44)] + [f'C2_{s}' for s in (42,43,44)] +
               [f'FCN_{s}' for s in (42,43,44)] + ['TCN','TST','SVM','LGBM'])
TAU = 0.21533401574318606


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                     ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def native_rows(payload, refs, *, kind, own=False):
    """Join by each archive's exact ID; columns are local to that single archive."""
    if own:
        ids = [r['window_id'] for r in payload['rows']]
        for row in payload['rows']:
            require(row['window_id'] in refs, 'unauthorized support')
            identity = refs[row['window_id']]
            require(row['record_id'] == identity.record_id and row['group_id'] == identity.group_id
                    and row['start_sample'] == identity.start_tick and row['end_sample'] == identity.end_tick
                    and row['channel_name'] == 'MLII' and row['units'] == 'mV' and row['fs_hz'] == 360
                    and row['source_ref'] == {'dataset_id':'mitbih_original','version':'1.0.0','record_id':identity.record_id}
                    and row['clock_id'] == f'mitbih_original/1.0.0/{identity.record_id}/epoch_0'
                    and row['split'] == 'validation' and row['target_class'] == ('N','AFIB').index(identity.reference),
                    'own physical support mismatch')
        raw = [s[1] for s in payload['scores']]
    else:
        ids = payload.get('ids', payload.get('window_ids'))
        raw = payload['scores']
    labels = payload.get('predictions', payload.get('labels'))
    reasons = payload.get('reasons', [None]*len(ids))
    require(len(ids) == len(raw) == len(labels) == len(reasons), 'archive columns mismatch')
    require(len(ids) == len(set(ids)) and set(ids) == set(refs), 'support population mismatch')
    scores, predictions = {}, {}
    for key, score, label, reason in zip(ids, raw, labels, reasons):
        require(reason is None and type(score) in (int,float) and math.isfinite(score), 'missing native score')
        require(kind == 'margin' or 0 <= score <= 1, 'bounded score outside range')
        require(type(label) is int and label in (0,1), 'invalid native label')
        scores[key] = float(score)
        predictions[key] = ('N','AFIB')[label]
    return scores, predictions


def experiment_sets():
    a = {'V3':['V3'], 'C2_42':['C2_42']}
    b = {x:[x] for x in ('V3','C2_42','FCN_42','TCN','TST','SVM','LGBM')}
    c = {x:[x] for x in LEAVES}
    h = {f:[x for x in LEAVES if x.startswith(f+'_')] for f in ('C1','C2','FCN')}
    h.update({x:[x] for x in ('TCN','TST','SVM','LGBM')})
    return {k:{'blocks':v,'block_order':list(v)} for k,v in [('A',a),('B',b),('C_flat',c),('C_hier',h)]}


def repetitions():
    result = []
    for name,fit,evaluation in [('P_to_Q',['108','118','209','203'],['116','212','233','217']),
                                ('Q_to_P',['116','212','233','217'],['108','118','209','203'])]:
        result.append({'id':name,'fit_participants':fit,'evaluation_participants':evaluation,
                       'sensitivity':False,'status':'ready'})
        for excluded in fit:
            result.append({'id':name+'_without_'+excluded,
                           'fit_participants':[p for p in fit if p!=excluded],
                           'evaluation_participants':evaluation,'excluded':excluded,
                           'sensitivity':True,'status':'not_estimable' if excluded in ('203','217') else 'ready',
                           'reason':'only_AFIB_participant_removed' if excluded in ('203','217') else None})
    # Principal comparisons first; then fixed, predeclared sensitivity cases.
    return sorted(result, key=lambda r:(r['sensitivity'],r['id']))


def validate_expert_set(experts, leaves):
    seen = set()
    for key in leaves:
        require(key in experts, 'unknown expert')
        hashes = experts[key]['checkpoint_hashes']
        require(hashes and len(hashes)==len(set(hashes)), 'invalid checkpoint identity')
        require(not seen.intersection(hashes), 'duplicate trained checkpoint influence')
        seen.update(hashes)


def load_cohort(root):
    """Read exactly the authorized archives, verifying hashes before consumption."""
    reader = ArchiveReader(root)
    inventory = reader.json(E5A+'inventory.json')
    verification = reader.json(E5A+'inventory-verification.json')
    require(reader.receipts[E5A+'inventory.json']['sha256']==verification['inventory_sha256'], 'E5A seal mismatch')
    allowed = {s['path']:s['sha256'] for s in inventory['source_files'] if s['exists']}
    diag = reader.json(E5A+'diagnostics-final2.json')
    allowed.update({p:v['sha256'] for p,v in diag['inputs'].items()})
    def sealed(path):
        require(path in allowed, 'source not accredited by E5A: '+path)
        reader.verify(path, allowed[path])
        return reader.json(path)
    records, refs = references(reader)
    require(len(refs)==1154 and {v.record_id for v in refs.values()}==set(RECORDS), 'unexpected cohort')
    require(sum(v.reference=='AFIB' for v in refs.values())==135, 'unexpected classes')
    ordered = sorted(refs,key=lambda k:(refs[k].record_id,refs[k].start_tick))
    supports = [{'id':k,'dataset':'mitbih_original','version':'1.0.0','participant':refs[k].record_id,
                 'participant_id':refs[k].group_id,'record_id':refs[k].record_id,'split':'validation',
                 'truth':refs[k].reference,'source_ref':f'mitbih_original/1.0.0/{refs[k].record_id}/MLII',
                 'clock_id':refs[k].clock_id,'start_tick':refs[k].start_tick,'end_tick':refs[k].end_tick,
                 'fs':360,'channel':'MLII','unit':'mV'} for k in ordered]
    inv = {c['01_identifier_family_task']['id']:c for c in inventory['candidate_records']}
    names = {**{f'{f}_{s}':f'{f}_seed{s}' for f in ('C1','C2') for s in (42,43,44)},
             **{f'FCN_{s}':f'FCN-seed{s}' for s in (42,43,44)},
             'TCN':'TCN-seed42','TST':'TST-seed42','SVM':'SVM-RBF-G2','LGBM':'LightGBM-G2','V3':'V3'}
    experts,scores,predictions = {},{},{}
    for name, original in names.items():
        c = inv[original]
        require(c['02_class_order']['classes']==['N','AFIB'], 'class order')
        require(c['04_input_support']['seconds']==10, 'wrong duration')
        fit = set(c['07_fit_calibrate_select_participants']['fit_groups'])
        require(not fit.intersection(r['participant_id'] for r in supports), 'base training leakage')
        state=c['09_seed_run_state']['state']
        require(state in ('COMPLETED','ISSUE123_COMPLETED_LOCAL','HISTORICAL_EXPORT_PRESENT'), 'failed campaign')
        checkpoints=[a for a in c['10_artifacts'] if Path(a['path']).suffix in ('.pt','.joblib')]
        for a in c['10_artifacts']:
            require(a['exists'], 'missing provenance artifact')
            # Byte hashes only: never unpickle, deserialize or construct a trained model.
            reader.verify(a['path'],a['sha256'])
        source=c['11_archived_predictions']['path']
        family = name.split('_')[0] if '_' in name else name
        experts[name]={'id':name,'family':family,'label':original,'checkpoint_hashes':[a['sha256'] for a in checkpoints],
                       'class_order':['N','AFIB'],'score_kind':'margin' if name=='SVM' else 'afib_score',
                       'preparation':c['05_preparation_features_normalization'],'source':source,
                       'historical_rule':c['13_decision_calibration'],'campaign_state':state,
                       'training_participants':sorted(fit),'historical_reload':c['14_dependencies_permissions_reload']['historical_reload']}
        if name=='V3':continue
        data=sealed(source)
        if 'metrics' in data:check_metrics_identity(data['metrics']['identity'],reader)
        if name in ('SVM','LGBM'):
            meta=sealed(str(Path(source).with_name('metrics.json')))
            check_metrics_identity(meta['identity'],reader)
        scores[name],predictions[name]=native_rows(data,refs,kind=experts[name]['score_kind'],own=name.startswith(('C1_','C2_')))
    # The operational V3 baseline is the archived C3 CPU decision, not a newly fitted ensemble.
    source=experts['V3']['source']; reader.verify(source,allowed[source]);physical={(s['record_id'],s['start_tick'],s['end_tick']):s for s in supports}
    scores['V3'],predictions['V3'],members={},{},{}
    for row in reader.jsonl(source):
        require(row['split'] in ('train','validation'), 'reserved record in archive')
        if row['split']!='validation' or row['length_seconds']!=10 or row['kind']!='common':continue
        key=(row['record_id'],row['start_tick'],row['end_tick'])
        if key not in physical:continue
        support=physical[key];wid=support['id']
        require(wid not in scores['V3'],'duplicate baseline support')
        require(row['group_id']==support['participant_id'] and row['channel_name']=='MLII' and row['unit']=='mV'
                and row['ticks_per_second']==360 and row['reference']['disposition']=='pure_binary'
                and row['reference']['label']==support['truth'] and row['status']=='COMPLETED', 'baseline identity')
        require([m['checkpoint_sha256'] for m in row['members']]==experts['V3']['checkpoint_hashes'],'baseline checkpoint identity')
        raw=[m['scores'][1] for m in row['members']];value=math.fsum(raw)/3
        require(value==row['ensemble_score'] and row['decision_certificate']['tau']==TAU
                and row['predicted_class']==('AFIB' if value>TAU else 'N'), 'baseline arithmetic')
        scores['V3'][wid]=value;predictions['V3'][wid]=row['predicted_class'];members[wid]=raw
    require(set(scores['V3'])==set(refs),'baseline incomplete')
    for spec in experiment_sets().values():validate_expert_set(experts,[x for v in spec['blocks'].values() for x in v])
    require(len({h for x in LEAVES for h in experts[x]['checkpoint_hashes']})==13,'not 13 distinct checkpoints')
    cohort={'schema':'e5b_cohort/1','supports':supports,'native_scores':scores,'native_predictions':predictions,
            'baseline_member_scores':members,'baseline_policy':{'threshold':TAU,'operator':'>','tie':'N'},
            'execution_context':'V3 CPU C3; own individual C1/C2 GPU historical archives; recorded historical parity, no new model execution'}
    return cohort,experts,{p:v['sha256'] for p,v in reader.receipts.items()}
