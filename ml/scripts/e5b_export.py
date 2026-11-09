"""Export independently audited archived decisions for the read-only web viewer."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from pathlib import Path
from ml.scripts.e5b_run import read,sha
from ml.src.rhythm.e5b_data import digest,require
from ml.src.rhythm.e5b_ledger import write_new
from ml.src.rhythm.e5b_math import apply_calibrator,classify,metrics

LABELS={'V3':'V3 · ensemble de tres CNN C1','TCN':'TCN','TST':'Transformer TST','SVM':'SVM-RBF · G2','LGBM':'LightGBM · G2'}
METHODS={'uniform':'Pesos iguales','macro_f1':'Pesos proporcionales a Macro-F1','joint':'Rendimiento conjunto'}
LEVELS={'A':'A · V3 + CNN C2','B':'B · siete familias','C_flat':'C plano · trece checkpoints','C_hier':'C jerárquico · siete familias'}
EXPLANATIONS={'uniform':'Los bloques participantes reciben pesos iguales según la regla seleccionada.',
 'macro_f1':'Los pesos proceden de la Macro-F1 individual calibrada en la población de ajuste, sin usar las referencias de evaluación.',
 'joint':'Vector seleccionado en ajuste mediante la rejilla finita: Macro-F1 racional, menos FN, FP y pesos positivos, después orden lexicográfico.'}
AUDITED_FILES = frozenset({'manifest.json', 'cohort.json', 'calibrators.json', 'evaluations.json',
                           'candidates.json', 'ledger.json', 'audit.json'})
PARTICIPANTS = frozenset({'108','116','118','203','209','212','217','233'})


def _finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def _validate_decision_inputs(row, index, support, manifest, calibrators, weighting):
    """Check provenance before formatting; never silently zip mismatched vectors."""
    require(row['method'] in METHODS and row['level'] in LEVELS, 'unknown export method or level')
    require(row['rep_id'] in ('P_to_Q', 'Q_to_P') and not row['sensitivity'], 'not a principal archived comparison')
    require(row['id'] == '/'.join((row['rep_id'], row['level'], row['method'])), 'configuration identity mismatch')
    require(row['status'] == 'completed', 'only completed configurations have weights to export')
    require(type(index) is int and 0 <= index < len(row['ids']) and row['ids'][index] == support['id'], 'window identity mismatch')
    require(support['dataset'] == 'mitbih_original' and support['version'] == '1.0.0'
            and support['record_id'] in PARTICIPANTS and support['participant'] == support['record_id']
            and support['split'] == 'validation' and support['channel'] == 'MLII' and support['unit'] == 'mV'
            and support['fs'] == 360 and support['end_tick'] - support['start_tick'] == 3600, 'unsupported archive source')
    require(type(support['start_tick']) is int and type(support['end_tick']) is int and support['start_tick'] >= 0,
            'invalid physical ticks')
    require(support['participant'] not in row['fit_participants']
            and support['participant'] in row['evaluation_participants'], 'adjustment/evaluation overlap')
    require(set(row['block_order']) == set(row['blocks']) and len(row['block_order']) == len(row['blocks'])
            and len(row['weights']) == len(row['block_order']), 'block or weight dimensions')
    spec = manifest['sets'][row['level']]
    require(row['blocks'] == spec['blocks'] and row['block_order'] == spec['block_order'], 'manifest block order or members mismatch')
    require(all(_finite(weight) and 0 <= weight <= 1 for weight in row['weights'])
            and abs(math.fsum(row['weights']) - 1) <= 1e-12, 'invalid effective weights')
    members = [expert for block in row['block_order'] for expert in row['blocks'][block]]
    require(members and len(members) == len(set(members)) and set(members) == set(row['calibrator_ids']), 'duplicate or missing expert')
    hashes = []
    for expert in members:
        info = manifest['experts'][expert]
        hashes.extend(info['checkpoint_hashes'])
        calibrator = calibrators[row['calibrator_ids'][expert]]
        require(calibrator['id'] == row['calibrator_ids'][expert] and calibrator['expert'] == expert,
                'calibrator expert mismatch')
        require(calibrator['fit_participants'] == row['fit_participants'] and calibrator['kind'] == info['score_kind'],
                'calibrator population or transform mismatch')
    require(len(hashes) == len(set(hashes)), 'duplicate checkpoint influence')
    require(weighting['method'] == row['method'] and weighting['adjustment_participants'] == row['fit_participants'],
            'weight provenance mismatch')


def agreement(experts):
    require(bool(experts), 'agreement requires experts')
    counts={k:0 for k in ('N','AFIB','unavailable')}
    for e in experts:
        require(e['status'] in ('available', 'unavailable') and
                (e['vote'] in ('N', 'AFIB') if e['status'] == 'available' else e['vote'] is None), 'invalid descriptive vote')
        counts[e['vote'] if e['status']=='available' else 'unavailable']+=1
    status='not_estimable' if counts['unavailable'] else 'unanimous_N' if counts['N']==len(experts) else 'unanimous_AFIB' if counts['AFIB']==len(experts) else 'tie' if counts['N']==counts['AFIB'] else 'majority_N' if counts['N']>counts['AFIB'] else 'majority_AFIB'
    return {'status':status,'counts':counts,'weight_mass':{label:math.fsum(e['effective_weight'] for e in experts if e['vote']==label) for label in ('N','AFIB')}}


def make_decision(row,index,support,manifest,cohort,calibrators,transformed,weighting,hashes):
    """Reference is attached after arithmetic. No reference determines a vote."""
    _validate_decision_inputs(row, index, support, manifest, calibrators, weighting)
    sid=support['id'];experts=[]
    def leaf(expert,nominal,effective):
        info=manifest['experts'][expert];cal=calibrators[row['calibrator_ids'][expert]];score=transformed[expert][sid]
        native = cohort['native_scores'][expert][sid]
        reconstructed = apply_calibrator(cal, [native])[0]
        require(score is None and reconstructed is None or score is not None and reconstructed is not None
                and abs(score - reconstructed) <= 1e-10, 'transformed score does not match calibrator')
        return {'id':expert,'label':LABELS.get(expert,expert.replace('_',' · semilla ')), 'family':info['family'],
                'checkpoint_sha256':info['checkpoint_hashes'][0] if len(info['checkpoint_hashes'])==1 else None,
                'checkpoint_sha256s':info['checkpoint_hashes'],'preparation':json.dumps(info['preparation'],ensure_ascii=False,sort_keys=True),
                'calibrator':{'id':cal['id'],'sha256':digest(cal),'kind':cal['kind'],'adjustment_participants':cal['fit_participants'],
                              'slope':cal.get('coef'),'intercept':cal.get('intercept'),'parameters':cal['parameters'],'clip':cal['clip'],
                              'negative_slope':cal.get('negative_slope'),'version':cal['schema']},
                'native_score':native,'native_kind':info['score_kind'],
                'native_prediction':cohort['native_predictions'][expert][sid],
                'transformed_score':score,'vote':classify(score),'nominal_weight':nominal,'effective_weight':effective,
                'contribution':effective*score if score is not None else None,'status':'available' if score is not None else 'unavailable'}
    for block,weight in zip(row['block_order'],row['weights']):
        members=row['blocks'][block]
        if len(members)==1:experts.append(leaf(members[0],weight,weight));continue
        leaves=[leaf(e,1/len(members),weight/len(members)) for e in members]
        available=all(e['status']=='available' for e in leaves)
        value=math.fsum(e['transformed_score'] for e in leaves)/len(leaves) if available else None
        experts.append({'id':'family:'+block,'label':f'Familia {block} · media de {len(leaves)} semillas','family':block,
                        'native_score':None,'native_kind':'family_mean_of_calibrated_scores','calibrator':None,
                        'preparation':'Preparación individual conservada; media interna fija de scores calibrados.',
                        'checkpoint_sha256s':[h for e in leaves for h in e['checkpoint_sha256s']],
                        'transformed_score':value,'vote':classify(value),'nominal_weight':weight,'effective_weight':weight,
                        'contribution':weight*value if value is not None else None,
                        'status':'available' if available else 'unavailable','leaves':leaves})
    missing=[e['id'] for e in experts if e['status']!='available']
    value=math.fsum(e['contribution'] for e in experts) if not missing else None
    require(value is None and row['reported_scores'][index] is None or value is not None and abs(value-row['reported_scores'][index])<=1e-10,'export score disagreement')
    decision=classify(value);require(decision==row['decisions'][index],'export decision disagreement')
    identity={'dataset':'mitbih','dataset_original':'mitbih_original','version':support['version'],
              'record_id':support['record_id'],'participant_id':support['record_id'],'participant_group_id':support['participant_id'],
              'split':'validation','channel':'MLII','unit':'mV','source_ref':support['source_ref'],'clock_id':support['clock_id'],
              'signal_epoch_id':support['clock_id'],'execution_id':'e5b:'+hashes['manifest'],
              'session_id':'archived:'+row['rep_id'],'window_id':sid,'start_tick':support['start_tick'],'end_tick':support['end_tick'],
              'sample_rate':360,'duration_seconds':10,'stride_seconds':10}
    output = {'id':sid,'configuration_id':row['id'],'identity':identity,'reference':{'label':support['truth']},
            'result':{'status':'unavailable' if missing else 'available','decision':decision,'score':value,'threshold':.5,'operator':'>','missing':missing},
            'weighting':weighting,'experts':experts,'agreement':agreement(experts),
            'explanation':{'signal_attribution':'not_calculated','expert_review':'pending'},
            'timings':{'base_inference':'not_measured','source':'historical archived model outputs; no current acquisition'},
            'provenance':{'manifest_sha256':hashes['manifest'],'cohort_sha256':hashes['cohort'],'model_execution_context':cohort['execution_context'],
                          'kind':'archived_experimental','calibrator_ids':row['calibrator_ids']}}
    # Flat checkpoints are not families. Only an actual hierarchy has two vote
    # granularities to present; V3 remains one calibrated block in A and B.
    if any('leaves' in expert for expert in experts):
        output['leaf_agreement'] = agreement([member for expert in experts for member in expert.get('leaves', [expert])])
    return output


def export(directory):
    directory=Path(directory).resolve();manifest=read(directory/'manifest.json');cohort=read(directory/'cohort.json')
    audit=read(directory/'audit.json');require(audit['status']=='passed','independent audit required')
    seal=read(directory/'freeze-receipt.json');require(digest(manifest)==seal['manifest_hash'] and digest(cohort)==manifest['cohort_hash'],'changed frozen input')
    # An audit receipt must be bound to the exact reconstructed files, not only say passed.
    receipt=read(directory/'audit-receipt.json')
    require(AUDITED_FILES <= set(receipt['inputs']), 'audit receipt lacks required artifact hashes')
    for file,h in receipt['inputs'].items():
        require(Path(file).name == file and not Path(file).is_absolute(), 'unsafe audit receipt path')
        require((directory/file).is_file() and not (directory/file).is_symlink(), 'missing or symlinked audited artifact')
        require(sha(directory/file)==h,'audited artifact changed: '+file)
    calibrators=read(directory/'calibrators.json');evaluations=read(directory/'evaluations.json');candidates=read(directory/'candidates.json')
    output=directory/'web';output.mkdir(exist_ok=False)
    supports={s['id']:s for s in cohort['supports']};configs=[];unavailable=[]
    hashes={'manifest':digest(manifest),'cohort':digest(cohort)}
    for row in evaluations:
        if row['sensitivity'] or row['method']=='individual':continue
        if row['weights'] is None:unavailable.append({'id':row['id'],'reason':'configuration not estimable; no invented weights'});continue
        require(row['level'] in LEVELS and row['method'] in METHODS
                and row['rep_id'] in ('P_to_Q', 'Q_to_P')
                and row['id'] == '/'.join((row['rep_id'], row['level'], row['method'])), 'unsafe configuration identity')
        transformed={e:dict(zip(supports,apply_calibrator(calibrators[cid],[cohort['native_scores'][e][i] for i in supports]))) for e,cid in row['calibrator_ids'].items()}
        fit=[i for i,s in supports.items() if s['participant'] in row['fit_participants']]
        block_metrics={}
        for block in row['block_order']:
            values=[math.fsum(transformed[e][i] for e in row['blocks'][block])/len(row['blocks'][block]) for i in fit]
            block_metrics[block]=metrics([supports[i]['truth'] for i in fit],[classify(v) for v in values])
        chosen=next((c for c in candidates[row['rep_id']][row['level']] if c['id']==row['selected_candidate_id']),None)
        weighting={'method':row['method'],'explanation':EXPLANATIONS[row['method']],
                   'vector_id':row['selected_candidate_id'] or row['method'],'adjustment_participants':row['fit_participants'],
                   'individual_adjustment_metrics':block_metrics,'selection_metric':chosen['metrics'] if chosen else None,
                   'evaluation_metrics':row['metrics'],'evaluation_participants':row['evaluation_participants']}
        decisions=[make_decision(row,j,supports[i],manifest,cohort,calibrators,transformed,weighting,hashes) for j,i in enumerate(row['ids'])]
        filename=row['id'].replace('/','__')+'.json';write_new(output/filename,{'schema':'e5b-archive-decisions/1.0','configuration_id':row['id'],'decisions':decisions})
        configs.append({'id':row['id'],'label':LEVELS[row['level']]+' · '+METHODS[row['method']]+' · '+row['rep_id'],
                        'level':row['level'],'weighting':row['method'],'fold':row['rep_id'],'count':len(decisions),
                        'decisions_file':filename,'decisions_sha256':sha(output/filename)})
    write_new(output/'index.json',{'schema':'e5b-archive-index/1.0','archive_id':'e5b-'+digest(manifest)[:16],
        'title':'Comité de expertos · revisión experimental archivada','manifest_sha256':digest(manifest),
        'provenance':{'kind':'archived_experimental','cohort_n':len(supports),'audit_sha256':sha(directory/'audit.json'),
                      'unavailable_configurations':unavailable,'source':'MIT-BIH · validación reutilizada · 10/10',
                      'signal_attribution':'not_calculated','expert_review':'pending'},'configurations':configs})
    return {'index':str(output/'index.json'),'configurations':len(configs),'decisions':sum(c['count'] for c in configs)}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--campaign',required=True)
    print(json.dumps(export(parser.parse_args().campaign),ensure_ascii=False))
