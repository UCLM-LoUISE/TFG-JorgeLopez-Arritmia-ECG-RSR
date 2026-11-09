#!/usr/bin/env python3
"""Read-only independent comparison of archived C1 and new C3 exact supports.

No predictor, checkpoint loader, source waveform reader or campaign-analysis
import. Run after C3 completion. Historical and current files are never edited.
The chosen historical sample is descriptive; it cannot be an independent test.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def jsonl(path):
    with Path(path).open() as stream:
        return [json.loads(line) for line in stream if line.strip()]


def comparable_reference(value):
    return {k:value[k] for k in ('label','disposition','annotation_labels','label_ticks','covered_ticks','duration_ticks')}


def reference_comparison(old, current, record, start, end):
    """Recognize C1's archived string 'None' only as verified unknown time.

    C1 is not rewritten. A real nonbinary rhythm remains nonbinary. Unknown
    duration must independently agree with the frozen record annotation runs,
    and neither the binary label nor binary-pure eligibility may change.
    """
    literal_same = old == current
    normalized = comparable_reference(old)
    unknown = old['label_ticks'].get('None',0)
    verified_unknown = unknown == 0
    if unknown:
        labels = [label for label in old['annotation_labels'] if label != 'None']
        ticks = {label:n for label,n in old['label_ticks'].items() if label != 'None'}
        covered = sum(ticks.values());duration = old['duration_ticks']
        pure = covered == duration and len(ticks) == 1
        label = {'(N':'N','(AFIB':'AFIB'}.get(next(iter(ticks))) if pure else None
        normalized = {'label':label,'disposition':'uncovered' if covered < duration else
                      'pure_binary' if label else 'nonbinary' if pure else 'mixed',
                      'annotation_labels':labels,'label_ticks':ticks,'covered_ticks':covered,'duration_ticks':duration}
        intervals = record.get('rhythm_intervals',record.get('annotation_intervals'))
        if intervals is not None:
            known = sum(max(0,min(end,r['end_tick'])-max(start,r['start_tick']))
                        for r in intervals if r['label'] is not None)
            verified_unknown = end-start-known == unknown
    eligibility_same = (old['label'] == normalized['label'] and
                        (old['disposition'] == 'pure_binary') == (normalized['disposition'] == 'pure_binary'))
    semantic_same = normalized == comparable_reference(current) and verified_unknown and eligibility_same
    return {'raw_reference_same':literal_same,'semantic_reference_same':semantic_same,
            'historical_unknown_ticks':unknown,'original_unknown_time_verified':verified_unknown,
            'binary_pure_membership_unchanged':eligibility_same,
            'normalization_rule':'historical string None removed from covered rhythm labels only where frozen original reference is unknown' if unknown else 'none',
            'historical_reference':old,'current_reference':current,'normalized_historical_reference':normalized}


def paired_instant_ids(rows):
    groups={}
    for row in rows:
        groups.setdefault((row['record_id'],row['end_tick']),{})[row['length_seconds']]=row['reference']
    return sorted(f'mitbih:{rid}:{end}' for (rid,end),by_length in groups.items()
                  if set(by_length)=={5,7,10} and
                  all(r['disposition']=='pure_binary' and r['label'] in ('N','AFIB') for r in by_length.values()) and
                  len({r['label'] for r in by_length.values()})==1)


def compare(old, current, authority, record):
    errors = []; checks = {}
    for field in ('record_id','group_id','split','channel_name','unit','start_tick','end_tick',
                  'length_seconds','ticks_per_second','source_sha256','tensor_sha256'):
        checks[field] = field in old and field in current and old[field] == current[field]
    for field in ('record_id','group_id','split','channel_name','unit','ticks_per_second','source_sha256'):
        checks['authority.'+field] = field in current and field in record and current[field] == record[field]
    checks['channel'] = ('channel' in old and 'channel_index' in current and 'channel_index' in record
                         and old['channel'] == current['channel_index'] == record['channel_index'])
    checks['current.channel_alias'] = 'channel' not in current or current['channel'] == record.get('channel_index')
    checks['source_ref'] = 'source_ref' in old and 'source_ref' in record and old['source_ref'] == record['source_ref']
    checks['current.source_ref_alias'] = 'source_ref' not in current or current['source_ref'] == record.get('source_ref')
    checks['clock_id'] = old.get('clock_id') == record['clock_id']
    checks['signal_epoch_id'] = old.get('signal_epoch_id') == record['signal_epoch_id']
    ref = reference_comparison(old['reference'],current['reference'],record,old['start_tick'],old['end_tick'])
    checks['reference'] = ref['semantic_reference_same']
    checks['COMPLETED'] = old['status'] == current['status'] == 'COMPLETED'
    for field in ('output_shape','output_dtype','tensor_sha256','normalization_mean','normalization_std',
                  'start_tick','end_tick','raw_sample_count','raw_channel','raw_unit',
                  'filter_state_reset','left_context_used','right_hold_points'):
        checks['preparation.'+field] = field in old['preparation'] and field in current['preparation'] and old['preparation'][field] == current['preparation'][field]
    checks['member_count'] = len(old.get('members',[])) == len(current.get('members',[])) == len(authority) == 3
    differences = {'logits':[],'scores':[]}
    for i,(a,b,fixed) in enumerate(zip(old.get('members',[]),current.get('members',[]),authority)):
        for field in ('configuration','seed','epoch','checkpoint_sha256'):
            checks[f'member{i}.{field}'] = a.get(field) == b.get(field) == fixed[field]
        for field in ('logits','scores'):
            if len(a.get(field,[])) != 2 or len(b.get(field,[])) != 2:
                checks[f'member{i}.{field}'] = False
            else:
                differences[field].extend(abs(x-y) for x,y in zip(a[field],b[field]))
                checks[f'member{i}.{field}'] = all(math.isclose(x,y,abs_tol=1e-7,rel_tol=1e-6) for x,y in zip(a[field],b[field]))
    a,b = old.get('ensemble_score'),current.get('ensemble_score')
    difference = abs(a-b) if a is not None and b is not None else None
    checks['ensemble_score'] = difference is not None and math.isclose(a,b,abs_tol=1e-7,rel_tol=1e-6)
    checks['prediction'] = old.get('predicted_class') == current.get('predicted_class')
    for label in ('old','current'):
        row = old if label == 'old' else current
        scores = [m['scores'][1] for m in row.get('members',[])]
        mean = math.fsum(scores)/3 if len(scores) == 3 else None
        checks[label+'.mean3'] = mean is not None and mean == row.get('ensemble_score')
        checks[label+'.threshold'] = mean is not None and row.get('predicted_class') == ('AFIB' if mean > 0.21533401574318606 else 'N')
    errors = [key for key,matched in checks.items() if not matched]
    return {'record_id':old['record_id'],'length_seconds':old['length_seconds'],'start_tick':old['start_tick'],
            'end_tick':old['end_tick'],'historical_job_id':old['job_id'],'current_job_id':current['job_id'],
            'status':'PASS' if not errors else 'FAIL','checks':checks,'errors':errors,
            'reference_comparison':ref,
            'metadata_resolution':{'channel_current_field':'channel_index',
                'channel_authority':'frozen_protocol.records.channel_index',
                'current_channel_alias_present':'channel' in current,
                'source_ref_authority':'frozen_protocol.records.source_ref',
                'current_source_ref_alias_present':'source_ref' in current,
                'source_ref_resolution':'direct_alias_and_authority' if 'source_ref' in current else 'authority_after_record_group_source_hash_checks',
                'clock_and_epoch_authority':'frozen_protocol.records'},
            'score_absolute_difference':difference,'maximum_member_logit_difference':max(differences['logits'],default=None),
            'maximum_member_score_difference':max(differences['scores'],default=None)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--campaign',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError('Choose a NEW receipt')
    root=args.root.resolve();campaign=args.campaign.resolve()
    protocol_path=campaign/'protocol.json';current_path=campaign/'results.jsonl'
    historical_path=root/'private/e4c1-longitudes/analysis/pilot-results.jsonl'
    initial={'protocol':sha(protocol_path),'current_rows':sha(current_path),'historical_rows':sha(historical_path)}
    protocol=json.loads(protocol_path.read_text())
    if protocol['historical_file_sha256'] != initial['historical_rows']:
        raise ValueError('Historical input differs from the frozen original file')
    originals=jsonl(historical_path);now=jsonl(current_path)
    candidates=[r for r in now if r['kind']=='common' and r['split']=='validation']
    indexed={(r['record_id'],r['start_tick'],r['end_tick'],r['length_seconds']):r for r in candidates}
    if len(indexed)!=len(candidates):
        raise ValueError('Duplicate current exact-support key')
    records={r['record_id']:r for r in protocol['records']}
    selected=[r for r in originals if r.get('job_kind') in (None,'pilot_mitbih') and r.get('source_kind','mitbih')=='mitbih']
    if len(selected)!=240 or {r['record_id'] for r in selected} != set('108 116 118 203 209 212 217 233'.split()):
        raise ValueError('Expected the exact archived 240 authorized MIT-BIH supports')
    if len({(r['record_id'],r['start_tick'],r['end_tick'],r['length_seconds']) for r in selected})!=240:
        raise ValueError('Duplicate historical exact-support key')
    results=[];matching_current=[]
    for old in selected:
        key=old['record_id'],old['start_tick'],old['end_tick'],old['length_seconds']
        if key not in indexed:
            results.append({'record_id':old['record_id'],'start_tick':old['start_tick'],'end_tick':old['end_tick'],
                            'length_seconds':old['length_seconds'],'status':'FAIL','errors':['missing_exact_support']})
        else:
            results.append(compare(old,indexed[key],protocol['members'],records[old['record_id']]))
            matching_current.append(indexed[key])
    final={'protocol':sha(protocol_path),'current_rows':sha(current_path),'historical_rows':sha(historical_path)}
    errors=[]
    if initial!=final:errors.append('Input changed during audit')
    failed=[r for r in results if r['status']!='PASS']
    if failed:errors.append(f'{len(failed)} support comparisons failed')
    historical_paired=paired_instant_ids(selected);current_paired=paired_instant_ids(matching_current)
    same_paired=historical_paired==current_paired
    if not same_paired:errors.append('Historical common binary-pure cohort changed')
    differences=[{**{k:r[k] for k in ('record_id','start_tick','end_tick','length_seconds')},**r['reference_comparison']}
                 for r in results if 'reference_comparison' in r and not r['reference_comparison']['raw_reference_same']]
    result={'schema':'e4c3_independent_exact_pilot_comparison/1.0.0','utc':datetime.now(timezone.utc).isoformat(),
            'status':'PASS' if not errors else 'FAIL','errors':errors,'supports':len(results),'passed':len(results)-len(failed),
            'input_sha256':initial,'auditor_sha256':sha(__file__),'comparisons':results,'trained_forwards':0,
            'reference_representation_differences':differences,
            'reference_comparison_summary':{'literal_matches':sum(r.get('reference_comparison',{}).get('raw_reference_same',False) for r in results),
                'semantic_matches':sum(r.get('reference_comparison',{}).get('semantic_reference_same',False) for r in results),
                'difference_count':len(differences)},
            'main_paired_cohort':{'historical_instants':len(historical_paired),'current_instants':len(current_paired),
                'same_instant_ids':same_paired,'historical_instant_ids':historical_paired,'current_instant_ids':current_paired},
            'checkpoint_deserialization':False,'raw_amplitudes_decoded':False,
            'numerical_tolerance':{'atol':1e-7,'rtol':1e-6,'tensor_hash':'exact','class':'exact'},
            'preparation_identity_note':'C1/C2 version labels intentionally differ; same numeric operators and output tensor are checked on the same source support.',
            'limitation':'Known development pilot subset; this is numerical fidelity, not a second independent generalization evaluation.'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x') as stream:json.dump(result,stream,indent=2,ensure_ascii=False,allow_nan=False);stream.write('\n')
    print(json.dumps({'status':result['status'],'supports':len(results),'passed':result['passed'],'trained_forwards':0}))
    raise SystemExit(0 if not errors else 1)


if __name__=='__main__':
    main()
