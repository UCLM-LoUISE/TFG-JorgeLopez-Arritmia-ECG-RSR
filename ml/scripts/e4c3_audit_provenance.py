"""Read-only E4-C3 provenance/header audit; never imports predictors or torch.

Only source files on the explicit 36-record allowlist may be opened. DAT and
checkpoint bytes are hashed, never decoded/loaded. Reserved entries are metadata.
"""
from __future__ import annotations
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

VALIDATION = '108 116 118 203 209 212 217 233'.split()
TRAIN = '100 103 106 109 112 113 115 117 119 121 122 123 124 200 201 202 205 207 208 210 214 215 220 222 223 228 230 234'.split()
SPLIT = 'ml/data/splits/mitbih_original/rhythm_protocol_v1.json'
CONFIG = 'ml/configs/rhythm_v1/own_nafib_20261030_v1.json'
REPORTS = 'ml/reports/rhythm_v1/own_nafib_20261030_v1'

def digest(value):
 return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def main():
 p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--output',type=Path,required=True);a=p.parse_args();root=a.root.resolve();out=a.output.resolve()
 out.mkdir(parents=True,exist_ok=True)
 for name in ('inventory.json','provenance-audit.json'):
  if (out/name).exists():raise FileExistsError('Audit outputs already exist; use separate revision output.')
 files={};checks=[]
 def sha(relative):
  path=root/relative;h=hashlib.sha256()
  with path.open('rb') as stream:
   for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
  value=h.hexdigest();files[relative]=value;return value
 def read(relative):
  sha(relative);return json.loads((root/relative).read_text())
 def check(name,value):
  checks.append({'name':name,'passed':bool(value)})
  if not value:raise AssertionError(name)
 split=read(SPLIT);cfg=read(CONFIG);meta=read('ml/data/manifests/mitbih_original.json')
 campaign=read('ml/configs/rhythm_v1/own_nafib_c1_mean3_fp_v3_20261030.json')
 pre=read(REPORTS+'/preregistration.json');contract=read(cfg['data']['contract']);build=read('ml/data/manifests/rhythm_development_build_v1.json')
 check('exact_validation_allowlist',split['partitions']['validation']['records']==VALIDATION)
 check('exact_train_allowlist',split['partitions']['train']['records']==TRAIN)
 for s in ('train','validation'):
  check('contract_partition_'+s,contract['development_partitions'][s]=={k:split['partitions'][s][k] for k in ('records','groups')})
 groups={s:set(split['partitions'][s]['groups']) for s in ('train','validation','test')}
 check('participant_disjoint_all_splits',not any(groups[a]&groups[b] for a,b in [('train','validation'),('train','test'),('validation','test')]))
 check('training_config_authentic',sha(CONFIG)==pre['config_sha256'])
 check('training_contract_authentic',sha(cfg['data']['contract'])==pre['data_contract_sha256'])
 check('original_split_pinned',sha(SPLIT)==contract['source_refs'][SPLIT])
 check('development_build_pinned',sha('ml/data/manifests/rhythm_development_build_v1.json')==contract['source_refs']['ml/data/manifests/rhythm_development_build_v1.json'])
 implementation_checks={name:sha(name)==expected for name,expected in pre['implementation'].items()}
 check('historical_training_code_unchanged',all(implementation_checks.values()))
 sys.path.insert(0,str(root/'ml/src/rhythm'));sys.path.insert(0,str(root/'ml/src'))
 import mitbih_library as library
 context,grant,authority=library.read_authority(root);catalog=context['catalog'];sha(library.CATALOG_PATH)
 allowed=set(TRAIN+VALIDATION);forbidden=set(split['partitions']['test']['records'])|{r['record_id'] for r in split['excluded_records']}
 by_record={r['record_id']:r for r in catalog['records']};build_records={r['record_id']:r for r in build['records']}
 check('paired_201_202',by_record['201']['group_id']==by_record['202']['group_id']=='mitdb_subject_201_202')
 check('allowlist_excludes_reserved',not allowed&forbidden)
 check('library_full_development_scope',set(r['record_id'] for r in grant['records'])==allowed)
 # Validate EVERY requested record before any source header/annotation/DAT read.
 selected=[]
 for s,ids in [('validation',VALIDATION),('train',TRAIN)]:
  for rid in ids:
   record=by_record[rid]
   check('catalog_split_'+rid,record['split']==s and rid not in forbidden)
   channels=[ch for ch in record['channels'] if ch['name']=='MLII'];check('unique_named_MLII_'+rid,len(channels)==1)
   ch=channels[0];check('channel_units_'+rid,ch['unit']=='mV')
   for start in (0,record['samples_per_channel']-1):library.validate_request({'record_id':rid,'channel':ch['index'],'start_tick':start,'count':1,'annotations':True},grant,catalog)
   selected.append((s,rid,record,ch))
 import wfdb
 from data.audit_mitbih_original import rhythm_episodes
 source_records=[]
 for s,rid,record,ch in selected:
  base=root/catalog['raw_relative_path']/rid
  source_files={}
  for ext in ('hea','dat','atr'):
   path=base.with_suffix('.'+ext);relative=str(path.relative_to(root));actual=sha(relative)
   check('source_'+rid+'_'+ext,actual==record['source_sha256'][ext]==build_records[rid]['source_sha256'][rid+'.'+ext])
   source_files[ext]={'path':relative,'sha256':actual,'bytes':path.stat().st_size}
  header=wfdb.rdheader(str(base));index=header.sig_name.index('MLII')
  check('header_'+rid,header.fs==record['fs_hz']==360 and header.sig_len==record['samples_per_channel'] and index==ch['index'] and header.units[index]=='mV' and header.n_sig==2)
  annotation=wfdb.rdann(str(base),'atr')
  episodes,counters=rhythm_episodes(annotation.sample,annotation.symbol,annotation.aux_note,header.sig_len)
  intervals=[{'start_tick':int(e['start_sample']),'end_tick':int(e['end_sample']),'label':e['label']} for e in episodes]
  check('coverage_'+rid,intervals[0]['start_tick']==0 and intervals[-1]['end_tick']==header.sig_len and all(x['end_tick']==y['start_tick'] for x,y in zip(intervals,intervals[1:])))
  n=int(header.sig_len);fs=int(header.fs);ends=list(range(10*fs,n+1,5*fs));last=ends[-1]
  label_samples=Counter()
  for e in intervals:label_samples[e['label'] or 'UNANNOTATED']+=e['end_tick']-e['start_tick']
  source_records.append({'record_id':rid,'group_id':record['group_id'],'split':s,'fs':fs,'ticks_per_second':fs,'n_samples':n,'channel_index':index,'channel':index,'channel_name':'MLII','unit':'mV','source_files':source_files,'source_sha256':record['source_sha256'],'source_ref':'mitbih_original/1.0.0/'+rid,'source_kind':'mitbih','signal_epoch_id':'mitbih_original/1.0.0/'+rid+'/epoch/0','clock_id':'mitbih_original/1.0.0/'+rid+'/clock/source-index','grid_origin_tick':0,'start_tick':0,'end_tick':n,'source_range_start_tick':0,'source_range_end_tick':n,'annotation_intervals':intervals,'annotation_event_counts':counters,'annotation_label_samples':dict(label_samples),'available_seconds':n/fs,'planned_last_common_end_tick':last,'planned_common_instants':len(ends),'planned_common_jobs':3*len(ends),'planned_initial_5s_jobs':int(n>=5*fs),'trailing_not_classified_seconds':(n-last)/fs,'analyzed_seconds':None,'authorization':{'source':'current explicit E4-C3 user request plus unchanged local development read scope','read_scope_start_tick':0,'read_scope_end_tick':n,'annotations':True,'amplitudes':True}})
 check('authority_unchanged',library.read_authority(root)[2]==authority)
 # Metadata-only comparison of historical train/eval provenance.
 allrows={}
 for key,ref in contract['development_index_refs'].items():
  check('index_hash_'+key,sha(ref['path'])==ref['sha256'])
  allrows[key]=[json.loads(line) for line in (root/ref['path']).read_text().splitlines() if line.strip()]
 rows={s:[r for r in allrows['main_index.jsonl'] if r['split']==s and r['duration_s']==10] for s in ('train','validation')}
 windows={s:json.loads((root/REPORTS/f'prepared-{s}.json').read_text()) for s in ('train','validation')}
 registry=read(REPORTS+'/prepared-registry.json')
 for s in rows:
  check('row_population_'+s,digest(rows[s])==pre['population'][s]['rows_sha256'])
  check('row_groups_'+s,sorted({r['group_id'] for r in rows[s]})==split['partitions'][s]['groups'])
  check('row_records_'+s,sorted({r['record_id'] for r in rows[s]})==split['partitions'][s]['records'])
  check('prepared_metadata_hash_'+s,sha(REPORTS+f'/prepared-{s}.json')==registry[s])
  check('prepared_preregister_'+s,windows[s]['preregistration_sha256']==sha(REPORTS+'/preregistration.json'))
  check('prepared_ids_'+s,[r['window_id'] for r in windows[s]['windows']]==[r['window_id'] for r in rows[s]])
  check('prepared_tensors_source_hash_'+s,sha(REPORTS+f'/prepared-{s}.npy')==windows[s]['data_sha256'])
  check('window_grid_'+s,all(r['end_sample']-r['start_sample']==3600 and r['start_sample']%3600==0 for r in rows[s]))
 train_ids={r['window_id'] for r in rows['train']};val_ids={r['window_id'] for r in rows['validation']}
 check('window_ids_disjoint',not train_ids&val_ids)
 tx={r['tensor_sha256'] for r in windows['train']['windows'] if r['status']=='ready'};vx={r['tensor_sha256'] for r in windows['validation']['windows'] if r['status']=='ready'}
 check('exact_prepared_tensor_duplicates_train_val_absent',not tx&vx)
 # Hash metadata across all canonical records, never open reserved payloads.
 duplicate_dat=[]
 for train in TRAIN:
  for other in VALIDATION+sorted(forbidden):
   if by_record[train].get('source_sha256',{}).get('dat')==by_record[other].get('source_sha256',{}).get('dat'):duplicate_dat.append([train,other])
 check('exact_original_DAT_duplicates_by_catalog_absent',not duplicate_dat)
 members=[]
 for member in campaign['members']:
  seed=member['seed'];rid=f'C1_seed{seed}';execution=read(REPORTS+'/'+rid+'/execution.json');result=read(member['selection_metadata']);curve=read(REPORTS+'/'+rid+'/curve.json')
  check('member_checkpoint_'+rid,sha(member['checkpoint_path'])==member['checkpoint_sha256']==result['checkpoint_sha256'])
  check('member_result_'+rid,sha(member['selection_metadata'])==member['selection_metadata_sha256'])
  check('member_execution_ids_'+rid,execution['train_ids']==[r['window_id'] for r in rows['train']] and execution['evaluation_ids']==[r['window_id'] for r in rows['validation']])
  check('member_config_'+rid,execution['config_sha256']==sha(CONFIG) and execution['preregistration_sha256']==sha(REPORTS+'/preregistration.json') and execution['configuration']=='C1' and execution['seed']==seed)
  best=max(curve,key=lambda r:r['validation']['macro_f1'])
  check('first_best_epoch_'+rid,best['epoch']==member['epoch']==result['checkpoint_epoch'])
  members.append({'run_id':rid,'seed':seed,'checkpoint_epoch':member['epoch'],'epochs_run':len(curve),'checkpoint_path':member['checkpoint_path'],'checkpoint_sha256':member['checkpoint_sha256'],'configuration':'C1','train_windows':len(execution['train_ids']),'evaluation_windows':len(execution['evaluation_ids']),'same_train_evaluation_ids_all_members':True,'selected_on_validation':True,'first_train_weighted_loss':curve[0]['train_weighted_loss'],'selected_train_weighted_loss':best['train_weighted_loss'],'selected_validation_weighted_loss':best['validation_weighted_loss'],'last_train_weighted_loss':curve[-1]['train_weighted_loss'],'last_validation_weighted_loss':curve[-1]['validation_weighted_loss'],'selected_validation_macro_f1_argmax':best['validation']['macro_f1'],'last_validation_macro_f1_argmax':curve[-1]['validation']['macro_f1'],'history_path':REPORTS+'/'+rid+'/curve.json','execution_path':REPORTS+'/'+rid+'/execution.json'})
 selection=read(REPORTS+'/selection.json');v3=read('private/modelo-propio-fp-v3-20261030/ensemble-analysis/summary.json')
 partitions={}
 for s in ('validation','train'):
  selected_rows=[r for r in source_records if r['split']==s]
  partitions[s]={'records':[r['record_id'] for r in selected_rows],'record_count':len(selected_rows),'participants':sorted({r['group_id'] for r in selected_rows}),'participant_count':len({r['group_id'] for r in selected_rows}),'participants_with_N':sorted({r['group_id'] for r in selected_rows if r['annotation_label_samples'].get('(N',0)>0}),'participants_with_AFIB':sorted({r['group_id'] for r in selected_rows if r['annotation_label_samples'].get('(AFIB',0)>0}),'available_seconds':sum(r['available_seconds'] for r in selected_rows),'planned_common_instants':sum(r['planned_common_instants'] for r in selected_rows),'planned_common_jobs':sum(r['planned_common_jobs'] for r in selected_rows),'planned_initial_5s_jobs':sum(r['planned_initial_5s_jobs'] for r in selected_rows),'analyzed_seconds':None}
 metadata_only=[{'record_id':r,'group_id':by_record[r]['group_id'],'split':by_record[r]['split'],'reason':'reserved_test' if r in split['partitions']['test']['records'] else next(x['reason'] for x in split['excluded_records'] if x['record_id']==r),'metadata_only':True,'source_payload_opened':False} for r in sorted(forbidden)]
 inventory={'schema':'e4c3_authorized_inventory/1.0.0','status':'PASS','created_utc':datetime.now(timezone.utc).isoformat(),'dataset':{'id':meta['dataset_id'],'version':meta['version'],'checksums_sha256':meta['integrity']['checksums_sha256']},'scope':'development_only_train_and_validation_separate','records':source_records,'partitions':partitions,'reserved_excluded_metadata_only':metadata_only,'authority_sha256':authority,'wfdb_version':wfdb.__version__,'raw_amplitudes_decoded':False,'reserved_signal_annotation_prediction_files_opened':False,'planned_common_jobs':sum(r['planned_common_jobs'] for r in source_records),'planned_initial_5s_jobs':sum(r['planned_initial_5s_jobs'] for r in source_records),'source_files':{k:v for k,v in files.items() if k.startswith(catalog['raw_relative_path'])}}
 limits=['No semantic/fuzzy comparison against unavailable or forbidden participant payloads; matching filenames alone is never proof. Exact source identity and prepared tensor hashes were checked for authorized training/validation.','Kaggle was used in earlier separate models; these three final C1 runs initialize from scratch and their pinned execution inputs contain only original MIT-BIH development. No Kaggle source arrays or reserved data were opened.','External undeclared copies/derivatives cannot be ruled out beyond the preserved manifests and execution logs. No assertion of universal absence of leakage.','201/202 grouping follows published dataset relationship; no attempt to infer unreported identities.','Validation selected checkpoints, C1/C2 architecture, later operating decision thresholds and ensemble policy, and informed subsequent length study. It remains reused development, not independent test.','Post-selection control models trained on alternate development groups are separate checkpoints and not V3 members. Their results do not constitute unbiased external cross-validation.','Historical training losses and validation losses use class weights from training and are descriptive. Loss trends alone neither prove nor dismiss overfitting.','This audit precedes C3 inference and does not accredit future numerical adapter parity or campaign completion.']
 audit={'schema':'e4c3_provenance_audit/1.0.0','status':'PASS_WITH_DECLARED_LIMITS','blocking_confirmed_leakage':False,'base_head':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),'checks':checks,'members':members,'historical_selection':{'architecture':selection,'v3_threshold_selection':{k:v3[k] for k in ('status','report_tau','report_tau_basis','selected_policy','population','goals_met') if k in v3},'random_window_split':False,'training_seed_set_prefixed':[42,43,44],'original_training_windows':{s:{'n':len(rows[s]),'records':sorted({r['record_id'] for r in rows[s]}),'groups':sorted({r['group_id'] for r in rows[s]}),'class_counts':dict(Counter(str(r['target_class']) for r in rows[s])),'rows_sha256':digest(rows[s])} for s in rows}},'exact_duplicate_train_validation_tensor_hashes':len(tx&vx),'exact_duplicate_train_other_original_files_metadata':duplicate_dat,'original_code_hash_matches_preregistration':implementation_checks,'limits':limits,'trained_forwards':0,'training_calls':0,'checkpoint_loading':False,'checkpoint_hashing_only':True,'source_files':files,'inventory_sha256':digest(inventory),'chronology':'All audit checks and inventory completed before C3 trained forward. C3 plan must be frozen separately.'}
 # Full-file recheck of only files already on this audit's explicit manifest.
 check('files_stable_during_audit',all(sha(name)==expected for name,expected in list(files.items())))
 (out/'inventory.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 (out/'provenance-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 print(json.dumps({'status':audit['status'],'records':len(source_records),'participants':sum(p['participant_count'] for p in partitions.values()),'planned_common_jobs':inventory['planned_common_jobs'],'extra_5s':inventory['planned_initial_5s_jobs'],'checks':len(checks),'members':[{k:r[k] for k in ('seed','checkpoint_epoch','epochs_run')} for r in members],'trained_forwards':0}))
if __name__=='__main__':main()
