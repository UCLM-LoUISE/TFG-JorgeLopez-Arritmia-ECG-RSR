"""Describe exact historical training support overlap; no model or signal I/O.

This is support identity, not new-participant validation. New 5/7-second
supports still come from training participants even though their exact length
was not used to fit these checkpoints. The original prepared tensor is never
assumed identical merely from support identity.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--analysis-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();root=args.root.resolve()
    sys.path.insert(0,str(root/'ml/src'))
    # Statistics only: this module never imports the predictor, Torch or WFDB.
    from rhythm.e4c3_analysis import cohort_metrics
    contract=json.loads((root/'ml/configs/rhythm_v1/evaluacion_preregistro_v1.json').read_text())
    index=contract['development_index_refs']['main_index.jsonl']
    path=root/index['path'];assert hashlib.sha256(path.read_bytes()).hexdigest()==index['sha256']
    indexed=[json.loads(line)for line in path.read_text().splitlines()if line.strip()]
    train=[r for r in indexed if r['split']=='train'and r['duration_s']==10]
    prepared=json.loads((root/'ml/reports/rhythm_v1/own_nafib_20261030_v1/prepared-train.json').read_text())
    ids=[r['window_id']for r in train]
    assert ids==[r['window_id']for r in prepared['windows']]
    for seed in(42,43,44):
        execution=json.loads((root/f'ml/reports/rhythm_v1/own_nafib_20261030_v1/C1_seed{seed}/execution.json').read_text())
        assert execution['train_ids']==ids
    exact={(r['record_id'],r['start_sample'],r['end_sample'],r['fs_hz'],r['channel_name'],r['units'])for r in train}
    assert len(exact)==len(train)==4165
    rows=[json.loads(line)for line in(args.analysis_dir/'rows.jsonl').read_text().splitlines()if line.strip()]
    groups={}
    for length in(5,7,10):
        selected=[r for r in rows if r['split']=='train'and r['kind']=='common'and r['length_seconds']==length]
        def seen(row):return(row['record_id'],row['start_tick'],row['end_tick'],row['ticks_per_second'],row['channel_name'],row['unit'])in exact
        groups[str(length)]={}
        for label,predicate in(('exact_historical_training_support',seen),('other_support_same_training_participants',lambda r:not seen(r))):
            selected_group=[r for r in selected if predicate(r)]
            pure=[r for r in selected_group if r['reference']['disposition']=='pure_binary']
            groups[str(length)][label]={'planned_all_references':len(selected_group),'pure_binary_n':len(pure),
                'metrics':cohort_metrics(pure),'identities':[r['job_id']for r in selected_group]}
    result={'schema':'e4c3_exact_training_support_overlap/1.0.0','historical_training_examples':4165,
        'index':index,'lengths':groups,'new_forwards':0,
        'meaning':'Exact source/channel/units/fs/start/end identity, not proof of prepared tensor equality. All these participants were used for training; unseen supports are NOT held-out subjects.'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x')as stream:json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({'status':'PASS','historical_training_examples':4165,'forwards':0,
        'exact_support_counts':{L:z['exact_historical_training_support']['planned_all_references']for L,z in groups.items()}}))


if __name__=='__main__':main()
