"""Prospective E4-C3 enumeration. Standard library only; never opens ECG or weights."""
from collections import Counter
import hashlib
import json
from pathlib import Path

VALIDATION = ('108','116','118','203','209','212','217','233')
TRAIN = ('100','103','106','109','112','113','115','117','119','121','122','123','124',
         '200','201','202','205','207','208','210','214','215','220','222','223','228','230','234')
LENGTHS = (5,7,10)
MAX_ENSEMBLES = 40000
MAX_MEMBERS = 120000


def require(value, reason):
    if not value:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def file_sha256(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), 'e4c3_regular_file_required')
    before = path.stat(); value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            value.update(block)
    after = path.stat()
    require((before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
            (after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns), 'e4c3_input_changed')
    return value.hexdigest()


def support_reference(intervals, start, end):
    """Rhythm labels only. Missing reference never becomes N or a nonbinary rhythm."""
    require(type(start) is int and type(end) is int and 0 <= start < end, 'e4c3_support')
    pieces, counts, cursor, covered = [], Counter(), start, 0
    for item in intervals:
        left, right = max(start,item['start_tick']), min(end,item['end_tick'])
        if left >= right:
            continue
        require(left >= cursor, 'e4c3_reference_overlap')
        if left > cursor:
            pieces.append(dict(start_tick=cursor,end_tick=left,label=None))
        label = item['label']
        pieces.append(dict(start_tick=left,end_tick=right,label=label))
        if label is not None:
            counts[label] += right-left; covered += right-left
        cursor = right
    if cursor < end:
        pieces.append(dict(start_tick=cursor,end_tick=end,label=None))
    pure = next(iter(counts)) if covered == end-start and len(counts)==1 else None
    binary = {'(N':'N','(AFIB':'AFIB'}.get(pure)
    disposition = ('uncovered' if covered != end-start else 'pure_binary' if binary else
                   'nonbinary' if pure else 'mixed')
    return dict(label=binary,disposition=disposition,annotation_labels=list(counts),
                label_ticks=dict(counts),covered_ticks=covered,duration_ticks=end-start,pieces=pieces)


def validate_records(records, *, full=True):
    require(isinstance(records,list) and records, 'e4c3_inventory_missing')
    ids = [r['record_id'] for r in records]
    require(len(ids)==len(set(ids)), 'e4c3_duplicate_record')
    if full:
        require(set(ids)==set(VALIDATION+TRAIN), 'e4c3_exact_authorized_population')
    groups = {}
    for record in records:
        rid = record['record_id']
        require(rid in VALIDATION+TRAIN, 'e4c3_reserved_or_excluded_record')
        split = 'validation' if rid in VALIDATION else 'train'
        require(record['split']==split, 'e4c3_partition_changed')
        require(record['group_id']==f'mitdb_subject_{"201_202" if rid in ("201","202") else rid}', 'e4c3_participant_identity')
        require(record.get('start_tick',0)==0 and record['ticks_per_second']==360 and
                type(record['end_tick']) is int and record['end_tick']>0 and
                record['channel_name']=='MLII' and record['unit']=='mV' and
                type(record['channel_index']) is int and record['channel_index']>=0, 'e4c3_native_source_contract')
        if record['group_id'] in groups:
            require(groups[record['group_id']]==split, 'e4c3_participant_leakage')
        groups[record['group_id']] = split
        cursor=0
        for item in record['rhythm_intervals']:
            require(type(item['start_tick']) is int and type(item['end_tick']) is int and
                    cursor<=item['start_tick']<item['end_tick']<=record['end_tick'], 'e4c3_annotation_bounds')
            require(item['label'] is None or isinstance(item['label'],str) and item['label'].startswith('('),
                    'e4c3_rhythm_annotation_required_not_beat')
            cursor=item['end_tick']
    return sorted(records,key=lambda r:(r['split']!='validation',r['record_id']))


def make_plan(inventory, *, full=True):
    records = validate_records([{**row,'rhythm_intervals':row.get('rhythm_intervals',row.get('annotation_intervals'))}
                                for row in inventory['records']],full=full)
    jobs=[]; instants=0
    for record in records:
        rid=record['record_id'];frequency=record['ticks_per_second']
        base={key:record[key]for key in ('record_id','group_id','split','channel_index','channel_name','unit','ticks_per_second')}
        base.update(source_sha256=dict(record.get('source_sha256',{})),
                    source_ref=record.get('source_ref',f'mitbih_original/1.0.0/{rid}'),
                    channel=record['channel_index'],source_kind='mitbih')
        for end in range(10*frequency,record['end_tick']+1,5*frequency):
            ordered=LENGTHS[instants%3:]+LENGTHS[:instants%3]
            refs={length:support_reference(record['rhythm_intervals'],end-length*frequency,end)for length in LENGTHS}
            labels={ref['label']for ref in refs.values()}
            common=next(iter(labels)) if len(labels)==1 and None not in labels else None
            for length in ordered:
                jobs.append({**base,'kind':'common','job_id':f'common:{rid}:{end}:{length}',
                    'instant_id':f'mitbih:{rid}:{end}','length_seconds':length,
                    'start_tick':end-length*frequency,'end_tick':end,'reference':refs[length],
                    'common_reference':common})
            instants+=1
        if record['end_tick']>=5*frequency:
            jobs.append({**base,'kind':'initial5','job_id':f'initial5:{rid}:1800:5',
                'instant_id':f'mitbih:{rid}:1800','length_seconds':5,'start_tick':0,'end_tick':1800,
                'reference':support_reference(record['rhythm_intervals'],0,1800),'common_reference':None})
    for sequence,job in enumerate(jobs):job['sequence']=sequence
    counts=Counter((job['split'],job['kind'])for job in jobs)
    require(len(jobs)<=MAX_ENSEMBLES and len(jobs)*3<=MAX_MEMBERS,'e4c3_budget_exceeded')
    return {'schema':'e4c3_full_development_plan/1.0.0','records':records,'jobs':jobs,
        'lengths_seconds':list(LENGTHS),'stride_seconds':5,'grid_origin_tick':0,
        'counts':{f'{split}_{kind}':n for (split,kind),n in sorted(counts.items())},
        'planned_common_instants':instants,'planned_campaign_ensembles':len(jobs),
        'historical_prediction_cache':'DISABLED_BEFORE_PREDICTIONS',
        'own_completed_resume':'EXACT_IDENTITY_ONLY_NO_REPEAT',
        'order':'validation then train; records lexical; common ends increasing; lengths cyclic 5,7,10 / 7,10,5 / 10,5,7; initial5 separate after common record jobs',
        'annotations_choose_windows':False,'reserved_test_access':False}


def add_historical_parity(plan, archived_rows):
    """Cover annotated N and AFIB in fixed record/end order, never by predictions."""
    indexed={(j['record_id'],j['end_tick'],j['length_seconds']):j for j in plan['jobs']if j['kind']=='common'}
    by_key={(r['record_id'],r['end_tick'],r['length_seconds']):r for r in archived_rows}
    require(len(by_key)==len(archived_rows),'e4c3_historical_duplicate')
    selected=[]
    for rid,target in (('108','N'),('203','AFIB')):
        ends=sorted({key[1]for key in by_key if key[0]==rid and key in indexed
                     and indexed[key]['common_reference']==target})
        require(bool(ends),'e4c3_parity_source_missing');end=ends[0]
        for length in LENGTHS:
            key=(rid,end,length)
            require(key in indexed and key in by_key,'e4c3_parity_support_missing')
            old=by_key[key];new=indexed[key]
            require(old['status']=='COMPLETED' and all(old[k]==new[k]for k in
                ('record_id','group_id','split','start_tick','end_tick','length_seconds','ticks_per_second','channel_name','unit')),
                'e4c3_historical_identity_mismatch')
            selected.append({**new,'kind':'parity','job_id':f'parity:{rid}:{end}:{length}',
                'historical_job_id':old['job_id'],'historical_expected':{key:old[key]for key in
                    ('tensor_sha256','predicted_class','ensemble_score','members','source_sha256','preparation')}})
    alljobs=selected+plan['jobs']
    for sequence,job in enumerate(alljobs):job['sequence']=sequence
    require(len(alljobs)<=MAX_ENSEMBLES and len(alljobs)*3<=MAX_MEMBERS,'e4c3_budget_exceeded')
    return {**plan,'jobs':alljobs,'parity':{'operations':6,'rule':'first pure common N pilot end of108 and first pure common AFIB pilot end of203; annotation-only coverage; every length; no prediction-based selection',
        'atol':1e-7,'rtol':1e-6,'tensor':'exact','class':'exact','mismatch':'stop_before_main_campaign'},
        'budget':{'planned_ensembles':len(alljobs),'planned_members':len(alljobs)*3,
            'ensemble_limit':MAX_ENSEMBLES,'member_limit':MAX_MEMBERS,'automatic_retry':False,'trained_warmup':0}}
