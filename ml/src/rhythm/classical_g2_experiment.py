"""#127 Fase A: ingeniería DRAFT. Ejecución real denegada sin autorización B.

No carga datos/modelos ni reserva al importar. Las rutas y parámetros de
producción están fijados; --dry-run solo inspecciona metadata autorizada.
"""
import argparse
from copy import deepcopy
from importlib.metadata import version
from functools import partial
import hashlib
import json
import math
from pathlib import Path
import platform
import time

from evaluation_guards import checked_path, digest_json, sha256_file
from attempt_ledger import AttemptLedger, load_historical_consumption
from classical_g2_workflow import (read_json, create_json, create_bytes, campaign_lock, attempt_state,
                                  resource_preflight, run_attempt, reconcile)

ROOT=Path(__file__).resolve().parents[3]
REPORTS='ml/reports/rhythm_v1/issue127_classical_v1'
MODELS='ml/models/rhythm_v1/issue127_classical_v1'
LEDGER='ml/reports/rhythm_v1/sprint09/attempts.json'
MANIFEST='ml/configs/rhythm_v1/classical_g2_phase_b_manifest_v1.json'
AUTHORIZATION=REPORTS+'/phase_b_authorization.json'
CONFIGS={'svm':'ml/configs/rhythm_v1/svm_rbf_g2_v1.json',
         'lightgbm':'ml/configs/rhythm_v1/lightgbm_g2_v1.json'}
IMPLEMENTATION=tuple('ml/src/rhythm/'+name+'.py' for name in
                    ('classical_g2_data','classical_g2_models','classical_g2_workflow','classical_g2_experiment',
                     'classical_g2_authorization','classical_g2_integral_validation'))
VERSIONS=('joblib','lightgbm','numpy','psutil','scikit-learn','scipy','threadpoolctl')
INITIAL_LEDGER_SHA='b3f7d27ed5123ef273aa6e153f85ecb4e99110871e49f6facc7fd0e08f52f4c5'


def runtime_environment():
    libraries={name:version(name) for name in VERSIONS}
    return {'python_version':platform.python_version(),'platform':platform.platform(),
            'libraries':libraries,'dependencies_sha256':digest_json(libraries)}


def implementation(root):
    manifest=read_json(checked_path(root,MANIFEST))
    if (manifest.get('status')!='DRAFT' or manifest.get('sealed') is not False
            or manifest.get('manifest_hash')!=digest_json({k:v for k,v in manifest.items() if k!='manifest_hash'})
            or set(manifest.get('implementation',{}))!=set(IMPLEMENTATION)
            or set(manifest.get('configs',{}))!=set(CONFIGS.values())):
        raise ValueError('Manifiesto DRAFT incompatible')
    for relative,expected in {**manifest['implementation'],**manifest['configs']}.items():
        if sha256_file(checked_path(root,relative))!=expected:
            raise ValueError('Fuente/config distinta del manifiesto DRAFT: '+relative)
    return manifest


def load_config(root,family):
    if family not in CONFIGS:
        raise PermissionError('Familia fuera de allowlist')
    config=read_json(checked_path(root,CONFIGS[family]))
    if (config.get('config_hash')!=digest_json({k:v for k,v in config.items() if k!='config_hash'})
            or config.get('issue')!=127 or config.get('status')!='DRAFT'
            or config.get('sealed') is not False or config.get('cli_family')!=family):
        raise ValueError('Configuración DRAFT inválida')
    from classical_g2_models import SVM_PARAMETERS,LIGHTGBM_PARAMETERS,SCALER_PARAMETERS
    expected=SVM_PARAMETERS if family=='svm' else LIGHTGBM_PARAMETERS
    if config['model_parameters']!=expected:
        raise ValueError('Adaptador difiere de parámetros propuestos')
    if family=='svm' and config['scaler']['parameters']!=SCALER_PARAMETERS:
        raise ValueError('Escalador distinto')
    actual=runtime_environment()
    if any(config['environment'][k]!=actual[k] for k in ('python_version','platform','libraries')):
        raise ValueError('Entorno distinto de DRAFT; revisar antes de sellar')
    return config


def context(root,family):
    from classical_g2_data import load_metadata,ARRAY_PATHS
    config=load_config(root,family)
    impl=implementation(root)
    metadata=load_metadata(root)
    contract=metadata['contract']
    data=config['data']
    if (contract['config_hash']!=data['contract_config_hash']
            or contract['population']!=data['population']
            or contract['evaluation_identity']!=data['evaluation_identity']
            or metadata['manifest']['g2_ref']!=data['g2_ref']
            or set(data['array_refs'])!=ARRAY_PATHS
            or any(metadata['manifest']['artifacts'].get(path)!=sha for path,sha in data['array_refs'].items())):
        raise ValueError('Configuración y autoridades de datos divergen')
    path=checked_path(root,LEDGER)
    if not path.is_file():
        raise FileNotFoundError('Ledger real ausente; no inicializar')
    ledger=AttemptLedger(path,load_historical_consumption(root,contract['historical_ledger_sources']))
    return config,impl,metadata,ledger


def attempt_id(family,kind):
    if family not in CONFIGS or kind not in ('smoke','fit'):
        raise ValueError('Familia/fase no autorizada')
    return f'issue127_{family}_{kind}_01'


def authorization(root,family,kind,config,impl):
    from classical_g2_authorization import validate_phase_b_authorization
    from classical_g2_data import load_metadata
    path=checked_path(root,AUTHORIZATION)
    if not path.is_file():
        raise PermissionError('PHASE_B_NOT_AUTHORIZED: falta autorización separada del operador')
    before=sha256_file(path)
    auth=read_json(path)
    # No arrays/signals: the same immutable authorization identifies both
    # family methods before the first seal. Never rewrite it between attempts.
    families=auth.get('config_hashes') if isinstance(auth,dict) else None
    if not isinstance(families,dict) or not families or not set(families)<=set(CONFIGS):
        raise PermissionError('Familias de autorización no válidas')
    if (auth.get('implementation_manifest_hash')!=impl['manifest_hash']
            or families.get(family)!=config['config_hash']
            or attempt_id(family,kind) not in auth.get('attempt_ids',[])):
        raise PermissionError('Autorización ajena a implementación/configuración/intento')
    metadata=load_metadata(root)
    expected={name:{'config_hash':(config if name==family else load_config(root,name))['config_hash'],
                    'method_hash':integral_cost_method(metadata,name)['method_hash']} for name in families}
    validate_phase_b_authorization(auth,family,kind,config,impl,expected_methods=expected)
    # The first create-only seal anchors the authorization for the whole
    # campaign, including other approved families and not-yet-reserved IDs.
    for name in CONFIGS:
        for stage in ('smoke','fit'):
            prior=checked_path(root,REPORTS+'/'+attempt_id(name,stage)+'/preregistration.json')
            if prior.is_file() and read_json(prior).get('authorization_sha256')!=before:
                raise PermissionError('Autorización inmutable: SHA distinto del primer preregistro de campaña')
    if before!=sha256_file(path):
        raise PermissionError('Autorización alterada durante su validación')
    return before


def draft_entry(config,impl,metadata,kind):
    family=config['cli_family']
    population=(metadata['smoke_train_ids_sha256'] if kind=='smoke'
                else digest_json({s:config['data']['population'][s]['window_ids_sha256']
                                  for s in ('train','validation')}))
    resources={k:config['resources'][k] for k in
               ('cpu_threads','maximum_wall_seconds','maximum_process_rss_bytes')}
    resources['compute_backend']='cpu'
    entry={'category':'technical_smoke' if kind=='smoke' else 'screening',
           'family':config['family'],'configuration_id':config['config_id'],
           'representation':config['data']['g2_ref'],'seed':42,
           'protocol_ref':'rhythm_evaluation_preregistration_v1/1.0.0/'+config['data']['contract_config_hash'],
           'split_sha256':config['data']['evaluation_identity']['split_sha256'],
           'recipe_ref':config['data']['evaluation_identity']['preparation_ref'],
           'configuration_sha256':config['config_hash'],'population_sha256':population,
           'code_sha256':digest_json(impl['implementation']),'environment':runtime_environment(),
           'resources':resources,'parameters':deepcopy(config['model_parameters']),
           'technical_validation_used':False,'kind':kind}
    if kind=='smoke':
        entry.update(smoke_kind='initial',fixture=config['smoke']['fabricated'],
                     train_subset_ids=metadata['smoke_train_ids'])
    return entry


def validate_seal(seal,config,impl,metadata,family,kind,auth_sha):
    if (seal.get('issue')!=127 or seal.get('state')!='SEALED'
            or seal.get('attempt_id')!=attempt_id(family,kind) or seal.get('family')!=family
            or seal.get('kind')!=kind or seal.get('authorization_sha256')!=auth_sha
            or seal.get('config_hash')!=config['config_hash'] or seal.get('manifest_hash')!=impl['manifest_hash']
            or seal.get('entry')!=draft_entry(config,impl,metadata,kind)
            or seal.get('environment')!=runtime_environment()):
        raise ValueError('Preregistro no coincide con contexto autorizado')


def _json_object(value,name):
    if not isinstance(value,dict):
        raise ValueError(name+' debe ser un objeto JSON')
    return value


def _same_json(left,right):
    return digest_json(left)==digest_json(right)


def _score_rows(value,family,size):
    """Comprueba salidas persistidas; no ejecuta el estimador."""
    value=_json_object(value,'Predicciones de recarga')
    expected=({'kind':'decision_function','calibrated':False,'source':'SVC.decision_function_AFIB'}
              if family=='svm' else {'kind':'probability','calibrated':False,
                                    'source':'LGBMClassifier.predict_proba_AFIB'})
    if (set(value)!={'rows','class_order','labels','scores','score_metadata'}
            or type(value['rows']) is not int or value['rows']!=size
            or not _same_json(value['class_order'],[0,1])
            or not _same_json(value['score_metadata'],expected)
            or not isinstance(value['labels'],list) or len(value['labels'])!=size
            or not isinstance(value['scores'],list) or len(value['scores'])!=size):
        raise ValueError('Población/semántica de recarga inválida')
    for label,score in zip(value['labels'],value['scores']):
        if (type(label) is not int or label not in (0,1) or type(score) not in (int,float)
                or not math.isfinite(score) or (family=='lightgbm' and not 0<=score<=1)
                or label!=int(score>=0 if family=='svm' else score>0.5)):
            raise ValueError('Clase/score de recarga inválidos o invertidos')


def _stage_contract(metadata,kind):
    train=metadata['indices']['train']
    train_ids=[r['window_id'] for r in train]
    validation_ids=[r['window_id'] for r in metadata['indices']['validation']]
    def training(ids,labels,technical):
        return {'rows':len(ids),'ids_sha256':digest_json(ids),
                'class_counts':{str(c):labels.count(c) for c in (0,1)},'technical':technical}
    if kind=='fit':
        return {'fit':{'binary':'model.joblib','diagnostics':'diagnostics.json',
                       'training':training(train_ids,[r['target_class'] for r in train],False),
                       'prediction_ids':validation_ids}}
    selected=set(metadata['smoke_train_ids'])
    rows=[r for r in train if r['window_id'] in selected]
    ids=[r['window_id'] for r in rows]
    if ids!=metadata['smoke_train_ids'] or len(ids)!=32 or len(selected)!=32:
        raise ValueError('Sublote train no corresponde a la autoridad de metadata')
    fabricated_ids=[f'ISSUE127-FABRICATED-G2-64-v1:{i:03d}' for i in range(64)]
    return {'fixture':{'binary':'fixture.joblib','diagnostics':'fixture_diagnostics.json',
                       'training':training(fabricated_ids,[i%2 for i in range(64)],True),
                       'prediction_ids':fabricated_ids},
            'train_smoke':{'binary':'train.joblib','diagnostics':'train_diagnostics.json',
                           'training':training(ids,[r['target_class'] for r in rows],True),
                           'prediction_ids':ids}}


def _validate_completed(directory,payload,*,root=ROOT):
    """Evidencia técnica y métricas desde metadata; jamás carga un pickle.

    La descripción procede del worker confiable y se vincula por hashes. No
    autentica frente a quien pueda falsificar toda la cadena de evidencias.
    """
    try:
        return _completed_checks(Path(directory),payload,Path(root))
    except (TypeError,KeyError,AttributeError,OverflowError,OSError) as error:
        raise ValueError('Evidencia de cierre inválida: '+str(error)) from error


def _completed_checks(directory,payload,root):
    if not isinstance(payload,dict) or payload.get('promotable') is not True:
        raise ValueError('Resultado no promocionable o incompleto')
    if (not isinstance(payload.get('kind'),str) or payload['kind'] not in ('smoke','fit')
            or not isinstance(payload.get('family'),str) or payload['family'] not in CONFIGS):
        raise ValueError('Familia/tipo de resultado inválido')
    seal=_json_object(read_json(checked_path(directory,'preregistration.json')),'Preregistro')
    expected_id=attempt_id(payload['family'],payload['kind'])
    if (seal.get('state')!='SEALED' or seal.get('attempt_id')!=expected_id
            or payload.get('attempt_id')!=expected_id
            or seal.get('kind')!=payload['kind'] or seal.get('family')!=payload['family']
            or payload.get('preregistration_sha256')!=sha256_file(directory/'preregistration.json')):
        raise ValueError('Resultado no pertenece al preregistro sellado')
    files=payload.get('artifacts')
    if not isinstance(files,dict) or not files:
        raise ValueError('Falta inventario de artefactos')
    allowed={'predictions.json','metrics.json','costs.json','integral_costs_v1.json','diagnostics.json',
             'fixture_diagnostics.json','train_diagnostics.json','reload.json',
             'model.joblib','fixture.joblib','train.joblib'}
    for name,expected in files.items():
        if (name not in allowed or not isinstance(expected,str) or len(expected)!=64
                or any(c not in '0123456789abcdef' for c in expected)
                or sha256_file(checked_path(directory,name))!=expected):
            raise ValueError('Artefacto ausente/alterado o ruta no autorizada')
    required=({'model.joblib','diagnostics.json','predictions.json','metrics.json','costs.json','reload.json','integral_costs_v1.json'}
              if payload['kind']=='fit' else {'fixture.joblib','train.joblib','fixture_diagnostics.json',
                                               'train_diagnostics.json','reload.json'})
    if set(files)!=required:
        raise ValueError('Inventario no cubre todos los resultados requeridos')
    reload=_json_object(read_json(checked_path(directory,'reload.json')),'Recarga')
    if (set(reload)!={'schema','family','kind','attempt_id','preregistration_sha256',
                      'config_hash','manifest_hash','classes_identical','max_score_difference','stages'}
            or reload.get('schema')!='issue127_trusted_reload/1.0.0'
            or reload.get('classes_identical') is not True
            or type(reload.get('max_score_difference')) not in (int,float)
            or reload['max_score_difference']!=0.0):
        raise ValueError('Recarga sin evidencia técnica verificable')
    family,kind=payload['family'],payload['kind']
    config,impl,metadata,_=context(root,family)
    auth_sha=authorization(root,family,kind,config,impl)
    validate_seal(seal,config,impl,metadata,family,kind,auth_sha)
    for key,expected in {'family':family,'kind':kind,'attempt_id':expected_id,
                         'preregistration_sha256':payload['preregistration_sha256'],
                         'config_hash':config['config_hash'],'manifest_hash':impl['manifest_hash']}.items():
        if not _same_json(reload.get(key),expected):
            raise ValueError('Procedencia de recarga incompatible: '+key)
    contracts=_stage_contract(metadata,kind)
    stages=_json_object(reload.get('stages'),'Subcomprobaciones')
    if set(stages)!=set(contracts):
        raise ValueError('Subcomprobaciones de recarga incompletas')
    from classical_g2_models import validate_estimator_description
    for stage,expected in contracts.items():
        evidence=_json_object(stages[stage],'Evidencia '+stage)
        if set(evidence)!={'binary','estimator','reloaded_estimator_sha256','predictions',
                           'classes_identical','max_score_difference','training','diagnostics',
                           'prediction_ids_sha256'}:
            raise ValueError('Evidencia técnica de etapa incompleta')
        binary=expected['binary'];diagnostic=expected['diagnostics']
        if (not _same_json(evidence['binary'],{'file':binary,'sha256':files[binary],
                                             'bytes':checked_path(directory,binary).stat().st_size})
                or not _same_json(evidence['diagnostics'],{'file':diagnostic,'sha256':files[diagnostic]})
                or not _same_json(evidence['training'],expected['training'])
                or evidence['prediction_ids_sha256']!=digest_json(expected['prediction_ids'])
                or evidence['classes_identical'] is not True
                or type(evidence['max_score_difference']) not in (int,float)
                or evidence['max_score_difference']!=0.0):
            raise ValueError('Binario/diagnóstico/población de etapa incompatible')
        diagnostic_value=_json_object(read_json(checked_path(directory,diagnostic)),'Diagnósticos')
        if (diagnostic_value.get('technical') is not expected['training']['technical']
                or not _same_json(diagnostic_value.get('training_class_counts'),expected['training']['class_counts'])):
            raise ValueError('Diagnósticos ajenos al train autorizado')
        validate_estimator_description(evidence['estimator'],family,
                                      training_rows=expected['training']['rows'],diagnostics=diagnostic_value)
        if (not _same_json(evidence['estimator'].get('library_versions'),
                          {k:config['environment']['libraries'][k] for k in evidence['estimator']['library_versions']})
                or evidence['reloaded_estimator_sha256']!=digest_json(evidence['estimator'])):
            raise ValueError('Estructura/versión recargada no coincide')
        _score_rows(evidence['predictions'],family,len(expected['prediction_ids']))
    if payload['kind']=='fit':
        from classical_g2_data import validate_persisted_fit
        metrics=read_json(checked_path(directory,'metrics.json'))
        predictions=read_json(checked_path(directory,'predictions.json'))
        validate_persisted_fit(metrics,predictions,metadata,family)
        existing=stages['fit']['predictions']
        if (not _same_json(existing['labels'],predictions['labels'])
                or not _same_json(existing['scores'],predictions['scores'])
                or not _same_json(existing['score_metadata'],predictions['score_metadata'])):
            raise ValueError('Predicciones persistidas distintas de la recarga verificada')
        cost=_json_object(read_json(checked_path(directory,'costs.json')),'Costes')
        _validate_partial_costs(cost,metadata,family,checked_path(directory,'model.joblib'))
        _validate_integral_completion(directory,metadata,family,cost,root=root)


def _validate_integral_completion(directory,metadata,family,partial,*,root=ROOT):
    """Metadata/hash-only completion gate; never reloads or predicts a model."""
    from classical_g2_integral_validation import validate_integral_costs
    value=read_json(checked_path(directory,'integral_costs_v1.json'))
    return validate_integral_costs(value,metadata,family,
        method=integral_cost_method(metadata,family),
        inventory=_integral_inventory(Path(root),family,checked_path(directory,'model.joblib')),
        model_only_costs=partial,require_complete=True)


def _validate_partial_costs(cost,metadata,family,model_path):
    """Contrasta el formato parcial emitido; no mide, infiere ni deserializa.

    Los resúmenes se reconstruyen con las mismas operaciones del productor
    y NumPy fijada. JSON conserva los float64: tolerancia relativa/absoluta 0.
    La coherencia de evidencia no autentica tiempos frente a falsificación
    coordinada de todas las muestras y sus referencias.
    """
    import numpy as np
    from classical_g2_data import make_classical_cost_template
    from cost_protocol import measurement,validate_cost_record

    cost=_json_object(cost,'Costes')
    if set(cost)!={'policy','record','model_only_batch1','full_pipeline'}:
        raise ValueError('Estructura de costes distinta de la emitida por este runner')
    policy,expected_record=make_classical_cost_template(metadata,family)
    if not _same_json(cost['policy'],policy):
        raise ValueError('Política de costes ajena a los 100 IDs autorizados')
    secondary=_json_object(cost['model_only_batch1'],'Latencia secundaria')
    if (set(secondary)!={'scope','warmups','window_ids','samples_seconds','median_seconds','p95_seconds'}
            or secondary['scope']!='MODEL_PLUS_INTRINSIC_TRANSFORM_ONLY'
            or type(secondary['warmups']) is not int or secondary['warmups']!=policy['warmups']
            or not _same_json(secondary['window_ids'],policy['selected_window_ids'])
            or policy['sample_size']!=100 or policy['warmups']!=10):
        raise ValueError('Ámbito, calentamientos o IDs de coste secundarios incompatibles')

    def finite_nonnegative(value):
        # perf_counter puede devolver dos lecturas iguales: cero es medido.
        if type(value) not in (int,float) or not math.isfinite(value) or value<0:
            raise ValueError('Coste requiere números finitos no negativos, nunca bool')
        return value

    samples=secondary['samples_seconds']
    if not isinstance(samples,list) or len(samples)!=100:
        raise ValueError('Se requieren las 100 muestras de coste en orden prefijado')
    for sample in samples:
        finite_nonnegative(sample)
    with np.errstate(over='ignore',invalid='ignore'):
        summaries={'median_seconds':float(np.median(samples)),
                   'p95_seconds':float(np.percentile(samples,95,method='linear'))}
    total=finite_nonnegative(float(sum(samples)))
    for key,expected in summaries.items():
        finite_nonnegative(expected)
        value=finite_nonnegative(secondary[key])
        if not math.isclose(value,expected,rel_tol=0.0,abs_tol=0.0):
            raise ValueError('Resumen secundario no reproduce las 100 muestras: '+key)
    if cost['full_pipeline']!='NOT_MEASURED: requires separately authorized signal reader':
        raise ValueError('Este runner no mide ni acredita el recorrido integral')
    record=_json_object(cost['record'],'Registro de costes')
    validate_cost_record(record,policy)
    expected_record['status']='PARTIALLY_MEASURED'
    measured=(
        ('timings','fit_wall_seconds','seconds','perf_counter around fit adapter'),
        ('timings','model_wall_seconds','seconds','100 batch1 model+intrinsic scaler calls; no RAW preparation/extraction'),
        ('resources','process_peak_RSS_bytes','bytes','Linux getrusage worker process peak'),
        ('resources','model_only_size_bytes','bytes','serialized pipeline includes intrinsic scaler'),
    )
    for section,key,unit,source in measured:
        observation=record[section][key]
        if observation['status']!='MEASURED':
            raise ValueError('Falta la observación parcial emitida: '+key)
        value=finite_nonnegative(observation['value'])
        if unit=='bytes' and type(value) is not int:
            raise ValueError('El tamaño/RSS medido requiere bytes enteros')
        if key=='model_wall_seconds':
            if not math.isclose(value,total,rel_tol=0.0,abs_tol=0.0):
                raise ValueError('El tiempo model-only no reproduce la suma de las 100 muestras')
            value=total
        elif key=='model_only_size_bytes':
            if value!=model_path.stat().st_size:
                raise ValueError('El tamaño model-only difiere del binario identificado')
        expected_record[section][key]=measurement(value,unit=unit,source=source)
    # Conserva campos NM/NA, entorno/contexto, unidades/procedencia y esquema
    # completos. No admite extras ni latencia integral o inventarios inventados.
    if not _same_json(record,expected_record):
        raise ValueError('Registro ajeno al coste parcial efectivamente instrumentado')


def completion_validator(root):
    return partial(_validate_completed,root=root)


def require_smoke(root,ledger,family,config,impl):
    aid=attempt_id(family,'smoke')
    prior=attempt_state(ledger,aid)
    if not prior or prior['state']!='COMPLETED':
        raise RuntimeError('Smoke de esta familia no completado')
    directory=checked_path(root,REPORTS+'/'+aid)
    seal=read_json(directory/'preregistration.json')
    if (seal.get('config_hash')!=config['config_hash']
            or seal.get('manifest_hash')!=impl['manifest_hash']):
        raise ValueError('Smoke de otra configuración/implementación')
    return reconcile(ledger,directory,aid,completion_validator(root))


def verify_array_hashes(root,config,kind):
    # Únicamente B autorizada; no decodifica matrices ni altera artefactos.
    for relative,expected in config['data']['array_refs'].items():
        if kind=='smoke' and 'common_validation' in relative:
            continue
        if sha256_file(checked_path(root,relative))!=expected:
            raise ValueError('Matriz G2 distinta de manifiesto histórico')


def prepare(root,family,kind):
    config,impl,metadata,ledger=context(root,family)
    auth_sha=authorization(root,family,kind,config,impl)
    campaign=checked_path(root,REPORTS)
    aid=attempt_id(family,kind)
    with campaign_lock(campaign):
        if (not _same_json(load_config(root,family),config)
                or not _same_json(implementation(root),impl)):
            raise ValueError('Configuración/implementación cambió antes de sellar bajo lock')
        if authorization(root,family,kind,config,impl)!=auth_sha:
            raise PermissionError('Autorización alterada antes de sellar')
        if attempt_state(ledger,aid):
            raise RuntimeError('ID ya reservado; no se prepara otra vez')
        if kind=='fit':
            require_smoke(root,ledger,family,config,impl)
        resource_preflight(config['resources'])
        # Hash de matrices solo en fase B autorizada, antes de lectura y reserva.
        verify_array_hashes(root,config,kind)
        directory=checked_path(root,REPORTS+'/'+aid)
        directory.mkdir(exist_ok=False)
        sealed={'issue':127,'state':'SEALED','attempt_id':aid,'kind':kind,'family':family,
                'config_hash':config['config_hash'],'manifest_hash':impl['manifest_hash'],
                'authorization_sha256':auth_sha,'ledger_before_sha256':sha256_file(ledger.path),
                'entry':draft_entry(config,impl,metadata,kind),
                'environment':runtime_environment()}
        create_json(directory/'preregistration.json',sealed)
        return {'status':'SEALED_NOT_RESERVED','attempt_id':aid,
                'preregistration_sha256':sha256_file(directory/'preregistration.json')}


def _serialize_and_reload(directory,name,model,family,X):
    import io,joblib,numpy as np
    from classical_g2_models import predict_scores,describe_estimator
    path=directory/name
    if path.exists():
        raise FileExistsError('Modelo técnico/científico ya persistido')
    stream=io.BytesIO()
    joblib.dump(model,stream)
    serialized=stream.getvalue()
    expected=hashlib.sha256(serialized).hexdigest()
    create_bytes(path,serialized)
    description=describe_estimator(family,model)
    before=predict_scores(family,model,X)
    if sha256_file(path)!=expected:
        raise ValueError('Modelo cambió antes de recarga')
    # Solo bytes propios recién serializados, nunca un pickle recuperado del disco.
    reloaded=joblib.load(io.BytesIO(serialized))
    reloaded_description=describe_estimator(family,reloaded)
    after=predict_scores(family,reloaded,X)
    difference=float(np.max(np.abs(before[1]-after[1])))
    if (not np.array_equal(before[0],after[0]) or difference!=0.0
            or not _same_json(description,reloaded_description) or sha256_file(path)!=expected):
        raise ValueError('Recarga difiere en clases o scores')
    return {'classes_identical':True,'max_score_difference':difference,
            'binary':{'file':name,'sha256':expected,'bytes':len(serialized)},
            'estimator':description,'reloaded_estimator_sha256':digest_json(reloaded_description),
            'predictions':{'rows':len(X),'class_order':[0,1],'labels':before[0].tolist(),
                           'scores':before[1].tolist(),'score_metadata':before[2]}}


def _bind_stage(directory,record,diagnostic,training_ids,training_labels,prediction_ids,technical):
    labels=[int(label) for label in training_labels]
    return dict(record,diagnostics={'file':diagnostic,'sha256':sha256_file(directory/diagnostic)},
                training={'rows':len(training_ids),'ids_sha256':digest_json(training_ids),
                          'class_counts':{str(c):labels.count(c) for c in (0,1)},'technical':technical},
                prediction_ids_sha256=digest_json(prediction_ids))


def _write_reload(directory,family,kind,seal,config,impl,stages,seal_sha):
    create_json(directory/'reload.json',{
        'schema':'issue127_trusted_reload/1.0.0','family':family,'kind':kind,
        'attempt_id':seal['attempt_id'],'preregistration_sha256':seal_sha,
        'config_hash':config['config_hash'],'manifest_hash':impl['manifest_hash'],
        'classes_identical':True,'max_score_difference':0.0,'stages':stages})


def _partial_costs(metadata,family,model,X,rows,fit_seconds,model_path):
    import numpy as np,resource
    from classical_g2_data import make_classical_cost_template
    from classical_g2_models import predict_scores
    from cost_protocol import measurement,validate_cost_record
    policy,record=make_classical_cost_template(metadata,family)
    lookup={r['window_id']:i for i,r in enumerate(rows)}
    selected=[lookup[i] for i in policy['selected_window_ids']]
    for window_id in policy['warmup_window_ids']:
        i=lookup[window_id]
        predict_scores(family,model,X[i:i+1])
    durations=[]
    for i in selected:
        start=time.perf_counter();predict_scores(family,model,X[i:i+1])
        durations.append(time.perf_counter()-start)
    record['status']='PARTIALLY_MEASURED'
    record['timings']['fit_wall_seconds']=measurement(fit_seconds,unit='seconds',source='perf_counter around fit adapter')
    record['timings']['model_wall_seconds']=measurement(float(sum(durations)),unit='seconds',source='100 batch1 model+intrinsic scaler calls; no RAW preparation/extraction')
    record['resources']['process_peak_RSS_bytes']=measurement(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,unit='bytes',source='Linux getrusage worker process peak')
    record['resources']['model_only_size_bytes']=measurement(model_path.stat().st_size,unit='bytes',source='serialized pipeline includes intrinsic scaler')
    validate_cost_record(record,policy)
    # This secondary timing cannot populate #120 full-pipeline latency_batch1.
    return {'policy':policy,'record':record,'model_only_batch1':{
        'scope':'MODEL_PLUS_INTRINSIC_TRANSFORM_ONLY','warmups':policy['warmups'],
        'window_ids':policy['selected_window_ids'],'samples_seconds':durations,
        'median_seconds':float(np.median(durations)),
        'p95_seconds':float(np.percentile(durations,95,method='linear'))},
        'full_pipeline':'NOT_MEASURED: requires separately authorized signal reader'}


def integral_cost_method(metadata,family):
    """Método v1 DRAFT, sin E/S de señales, modelos o autorización.

    No sustituye el formato parcial H11. El worker del fit lo mide antes de
    completar el intento, únicamente tras el GO B explícito del operador.
    """
    from classical_g2_data import make_classical_cost_template
    policy,_=make_classical_cost_template(metadata,family)
    dependencies=('fcn_data.py','fcn_costs.py','signal_preparation.py','g2_features.py',
                  'classical_g2_models.py','classical_g2_experiment.py',
                  'classical_g2_authorization.py','classical_g2_integral_validation.py')
    method={'schema':'issue127_integral_cost_method/1.0.0','status':'DRAFT_NOT_EXECUTED',
            'family':family,'policy_sha256':policy['policy_sha256'],
            'window_ids':list(policy['selected_window_ids']),
            'warmup_ids':list(policy['warmup_window_ids']),'batch_size':1,
            'reader':'fcn_data.load_amplitudes -> DevelopmentReader; validation only',
            'signal':'#103 materialized physical MLII/mV/360Hz, not FCN normalized',
            'input_length':3600,'preparation_ref':metadata['contract']['evaluation_identity']['preparation_ref'],
            'g2_ref':metadata['manifest']['g2_ref'],
            'g2_equivalence':{'rtol':0.0,'atol':0.0,'precheck_windows':100,
                              'policy':'reject before predictor; never overwrite official G2'},
            'measured_scope':'resident signal window -> identity #104 -> frozen G2 -> predict_scores',
            'data_access':'load/hash/decode full authorized validation records once; separately timed, excluded from latency',
            'intrinsic_transform':'included in predict_scores; SVM scaler is not separately timed or double-counted',
            'excluded':'disk access, model load, acquisition, training, environment packages',
            'dependency_sha256':{f'ml/src/rhythm/{name}':sha256_file(ROOT/'ml/src/rhythm'/name)
                                 for name in dependencies}}
    method['method_hash']=digest_json(method)
    return method


def _integral_fragment(row,values):
    """Adaptación al contrato #94; sin etiquetas/grupo como entradas numéricas."""
    import numpy as np
    start,end=row['start_sample'],row['end_sample']
    indices=np.arange(start,end,dtype=np.int64)
    rid=row['record_id']
    return {'contract_version':'ecg_signal_inference/1.0.0','representation':'raw','processing_ref':None,
            'identity':{'source_id':f'mitbih_original/1.0.0/{rid}','record_id':rid},
            'signal_epoch_id':'epoch_0','raw_ref':f'ml/data/processed/rhythm_v1/development_build_v1/signals/{rid}.npy',
            'channel':{'name':'MLII','lead':'MLII','unit':'mV','calibration_ref':f'mitbih_original/1.0.0/{rid}/wfdb_dac'},
            'timebase':{'clock_id':row['clock_id'],'ticks_per_second':360,
                        'timestamp_origin':'uniform_source_reconstructed','uniform_period_ticks':1,
                        'resolution_ticks':1,'grid_origin_tick':0},
            'nominal_sampling_rate_hz':360,'provenance':{'dataset_id':'mitbih_original','dataset_version':'1.0.0'},
            'continuity':{'policy_ref':'reference_uniform_v1','status':'continuous','events':[]},
            'samples':{'values':values,'time_ticks':indices,'source_indices':indices}}


def _integral_inventory(root,family,model_path):
    """Inventario explícito, sin alias/hardlinks ni doble conteo del scaler."""
    from cost_protocol import measurement
    dependencies=('classical_g2_data','classical_g2_models','classical_g2_experiment',
                  'classical_g2_workflow','evaluation_guards','attempt_ledger',
                  'operational_evaluation','cost_protocol','signal_preparation','g2_features','fcn_data','fcn_costs',
                  'classical_g2_authorization','classical_g2_integral_validation')
    entries=[(model_path.relative_to(root).as_posix(),'joblib','model'),
             (CONFIGS[family],'JSON','recipe'),
             ('ml/configs/rhythm_v1/g2_features_v1.json','JSON','representation'),
             ('ml/configs/rhythm_v1/preparacion_perfiles_v1.json','JSON','recipe')]
    entries.extend((f'ml/src/rhythm/{name}.py','Python','implementation') for name in dependencies)
    seen_paths=set();seen_files=set();paths=[]
    # Validate the entire path list before hashing any payload.
    for name,format_name,role in entries:
        path=checked_path(root,name)
        stat=path.stat();physical=(stat.st_dev,stat.st_ino)
        if name in seen_paths or physical in seen_files:
            raise ValueError('Inventario integral contiene alias o archivo duplicado')
        seen_paths.add(name);seen_files.add(physical)
        paths.append((name,path,format_name,role,stat.st_size))
    return [{'path':name,'sha256':sha256_file(path),'format':format_name,'role':role,
             'size_bytes':measurement(size,unit='bytes',source='explicit_integral_deployment_inventory')}
            for name,path,format_name,role,size in paths]


def _read_integral_inputs(root,metadata,method,clock):
    """Authorized caller only: read development and check, never predict."""
    import numpy as np
    from classical_g2_data import read_g2
    from fcn_data import load_amplitudes
    from g2_features import load_schema,schema_ref,extract_g2
    from signal_preparation import load_profiles,prepare_fragment,profile_ref
    from cost_protocol import elapsed_seconds
    rows=metadata['indices']['validation'];ids=[row['window_id'] for row in rows]
    if len(ids)!=len(set(ids)) or any(row.get('split')!='validation' for row in rows):
        raise ValueError('Coste integral requiere validation autorizada sin duplicados')
    positions={identifier:i for i,identifier in enumerate(ids)}
    selected=[positions[identifier] for identifier in method['window_ids']]
    profile=load_profiles()['profiles']['mitbih_predictor'];schema=load_schema()
    if (profile_ref(profile)!=method['preparation_ref'] or schema_ref(schema)!=method['g2_ref']):
        raise ValueError('Receta integral distinta de las identidades congeladas')
    started=clock()
    amplitudes=load_amplitudes(root,metadata['contract'],metadata['indices'],'validation')
    access_seconds=elapsed_seconds(started,clock())
    if amplitudes.shape!=(len(rows),3600,1) or amplitudes.dtype!=np.float64:
        raise ValueError('Señal integral requiere amplitudes float64 (N,3600,1)')
    official,_,official_rows=read_g2(root,split='validation',authorized=True)
    if [row['window_id'] for row in official_rows]!=ids or official.shape!=(len(rows),6):
        raise ValueError('G2 oficial no corresponde a los IDs originales')
    for i in selected:
        prepared=prepare_fragment(_integral_fragment(rows[i],amplitudes[i,:,0]),profile)
        expected=extract_g2(prepared.signal['samples']['values'],schema)
        if not np.array_equal(expected,official[i]):
            raise ValueError('G2 desde señal difiere del oficial con rtol=atol=0')
    return amplitudes,rows,positions,profile,schema,access_seconds


def preflight_integral_inputs(root,family):
    """Optional B2 pre-reservation gate after explicit development-access GO.

    No CLI/import/dry-run calls this. No model, fit, prediction, seal or ledger
    write; real development access remains prohibited until operator GO.
    """
    root=Path(root)
    config,impl,metadata,_=context(root,family)
    authorization(root,family,'fit',config,impl)
    resources=resource_preflight(config['resources'])
    verify_array_hashes(root,config,'fit')
    method=integral_cost_method(metadata,family)
    values=_read_integral_inputs(root,metadata,method,time.perf_counter)
    return {'state':'INPUT_PREFLIGHT_PASS_NO_RESERVATION','family':family,
            'method_hash':method['method_hash'],'g2_equivalence':'EXACT_MATCH_100_PREFROZEN_IDS',
            'checked_ids_sha256':digest_json(method['window_ids']),
            'data_access_seconds':values[-1],'resources':resources}


def measure_integral_costs(root,family,model,*,fit_wall_seconds=None,clock=None):
    """Medición protegida; no reserva, escribe, entrena ni carga modelos.

    Exige B, permiso específico del método y fit STARTED. No tiene CLI nueva y
    el worker conserva aparte los costes parciales H11. Las observaciones
    se persisten create-only por su caller dentro del mismo intento STARTED.
    """
    import numpy as np,resource
    from classical_g2_data import make_classical_cost_template,read_g2
    from classical_g2_models import predict_scores,describe_estimator
    from fcn_data import load_amplitudes
    from fcn_costs import collect_environment
    from g2_features import load_schema,schema_ref,extract_g2
    from signal_preparation import load_profiles,prepare_fragment,profile_ref
    from cost_protocol import measurement,validate_cost_record,elapsed_seconds,PREDICTION_STATES

    root=Path(root);clock=time.perf_counter if clock is None else clock
    config,impl,metadata,ledger=context(root,family)
    auth_sha=authorization(root,family,'fit',config,impl)
    method=integral_cost_method(metadata,family)
    auth=read_json(checked_path(root,AUTHORIZATION))
    if (auth.get('integral_cost_measurement_approved') is not True
            or auth.get('integral_cost_method_hashes',{}).get(family)!=method['method_hash']):
        raise PermissionError('Coste integral requiere aprobación separada de su método identificado')
    aid=attempt_id(family,'fit');event=attempt_state(ledger,aid)
    if event is None or event['state']!='STARTED':
        raise PermissionError('Coste integral solo dentro del fit autorizado STARTED')
    directory=checked_path(root,REPORTS+'/'+aid)
    seal=read_json(checked_path(directory,'preregistration.json'))
    validate_seal(seal,config,impl,metadata,family,'fit',auth_sha)
    reservations=[item for item in ledger.read()['events']
                  if item.get('attempt_id')==aid and item.get('state')=='RESERVED']
    if len(reservations)!=1 or not _same_json(reservations[0].get('preregistration'),seal['entry']):
        raise PermissionError('Reserva STARTED no corresponde al preregistro integral')
    require_smoke(root,ledger,family,config,impl)
    model_path=checked_path(directory,'model.joblib')
    reload=read_json(checked_path(directory,'reload.json'))
    expected={'schema':'issue127_trusted_reload/1.0.0','family':family,'kind':'fit',
              'attempt_id':aid,'preregistration_sha256':sha256_file(directory/'preregistration.json'),
              'config_hash':config['config_hash'],'manifest_hash':impl['manifest_hash'],
              'classes_identical':True,'max_score_difference':0.0}
    if any(not _same_json(reload.get(key),value) for key,value in expected.items()):
        raise ValueError('Procedencia de modelo integral no corresponde a la recarga confiable')
    fit_stage=reload.get('stages',{}).get('fit',{})
    if (fit_stage.get('binary')!={'file':'model.joblib','sha256':sha256_file(model_path),'bytes':model_path.stat().st_size}
            or not _same_json(fit_stage.get('estimator'),describe_estimator(family,model))):
        raise ValueError('Modelo integral difiere del binario/estado del worker confiable')
    policy,record=make_classical_cost_template(metadata,family)
    inventory=_integral_inventory(root,family,model_path)
    resource_preflight(config['resources'])
    amplitudes,rows,positions,profile,schema,access_seconds=_read_integral_inputs(root,metadata,method,clock)
    record['environment']=collect_environment(libraries=runtime_environment()['libraries'],threads=4,
        training_batch_size=record['environment']['training_batch_size'],seed=42,
        determinism={'policy':'same frozen CPU environment; four threads; no cross-platform binary guarantee'},
        device_type='cpu')

    def observation(identifier,phase):
        i=positions[identifier];start=clock()
        item={'window_id':identifier,'phase':phase,'prediction_status':'FAILURE',
              'reason':None,'elapsed_seconds':None,'timings':None}
        try:
            fragment=_integral_fragment(rows[i],amplitudes[i,:,0])
            prepared=prepare_fragment(fragment,profile);after_preparation=clock()
            features=extract_g2(prepared.signal['samples']['values'],schema).reshape(1,6)
            after_g2=clock()
            labels,scores,_=predict_scores(family,model,features);after_model=clock()
            item.update(prediction_status='PREDICTION_AVAILABLE',prediction=int(labels[0]),score=float(scores[0]),
                        timings={'preparation_wall_seconds':elapsed_seconds(start,after_preparation),
                                 'g2_extraction_wall_seconds':elapsed_seconds(after_preparation,after_g2),
                                 'model_wall_seconds':elapsed_seconds(after_g2,after_model)})
        except Exception as error:
            item['reason']=type(error).__name__+' during integral cost observation'
        finally:
            item['elapsed_seconds']=elapsed_seconds(start,clock())
        return item

    warmups=[];observations=[]
    for identifier in policy['warmup_window_ids']:
        item=observation(identifier,'warmup');warmups.append(item)
        if item['prediction_status']!='PREDICTION_AVAILABLE':break
    warmup_ok=len(warmups)==10 and all(item['prediction_status']=='PREDICTION_AVAILABLE' for item in warmups)
    stopped=not warmup_ok
    for identifier in policy['selected_window_ids']:
        if stopped:
            item={'window_id':identifier,'phase':'measurement','prediction_status':'NOT_MEASURED',
                  'reason':None,'elapsed_seconds':None,'timings':None}
        else:
            item=observation(identifier,'measurement')
            stopped=item['prediction_status']!='PREDICTION_AVAILABLE'
        observations.append(item)
    record['status']='PARTIALLY_MEASURED'
    complete=warmup_ok and not stopped
    if complete:
        samples=[item['elapsed_seconds'] for item in observations]
        record['latency_batch1'].update(status='MEASURED',samples_seconds=samples,
            warmups_completed=measurement(10,unit='count',source='integral_completed_warmups'),
            median_seconds=measurement(float(np.median(samples)),unit='seconds',source='integral_100_latencies'),
            p95_seconds=measurement(float(np.percentile(samples,95,method='linear')),unit='seconds',source='integral_100_latencies'))
        for key in ('preparation_wall_seconds','g2_extraction_wall_seconds','model_wall_seconds'):
            record['timings'][key]=measurement(float(sum(item['timings'][key] for item in observations)),
                                             unit='seconds',source='integral_observation_stages')
        record['timings']['full_inference_wall_seconds']=measurement(float(sum(samples)),unit='seconds',source='independent_integral_clock')
    if fit_wall_seconds is not None:
        record['timings']['fit_wall_seconds']=measurement(fit_wall_seconds,unit='seconds',source='previously_observed_same_fit')
    record['resources']['process_peak_RSS_bytes']=measurement(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        unit='bytes',source='Linux getrusage process peak; separate from supervisor sampled RSS')
    record['artifacts']=inventory;record['artifact_manifest_status']='MEASURED'
    for key,entries in (('model_only_size_bytes',[entry for entry in inventory if entry['role']=='model']),
                        ('deployment_artifacts_size_bytes',inventory)):
        record['resources'][key]=measurement(sum(entry['size_bytes']['value'] for entry in entries),
                                             unit='bytes',source='unique_integral_deployment_inventory')
    outcomes=record['prediction_outcomes'];outcomes['rows']=[{key:item[key] for key in ('window_id','prediction_status','reason')} for item in observations]
    outcomes['counts']={state:sum(item['prediction_status']==state for item in observations) for state in PREDICTION_STATES}
    missing=outcomes['counts']['NOT_MEASURED']
    outcomes['status']='NOT_MEASURED' if missing==100 else 'PARTIALLY_RECORDED' if missing else 'RECORDED'
    validate_cost_record(record,policy)
    if complete:
        candidate=deepcopy(record);candidate['status']='MEASURED'
        try:validate_cost_record(candidate,policy)
        except ValueError:pass
        else:record=candidate
    return {'schema':'issue127_integral_cost_observations/1.0.0','method':method,'record':record,
            'data_access_seconds':measurement(access_seconds,unit='seconds',source='hash_decode_resident_validation_amplitudes'),
            'g2_equivalence':'EXACT_MATCH_100_PREFROZEN_IDS','warmups':warmups,'measurements':observations,
            'deployment_scope':'explicit local inference and benchmark tooling code/config/model; scaler inside pipeline once; environment packages and input datasets excluded',
            'model_provenance':'trusted worker reload, binary SHA/size and learned-state descriptor; not authentication against coordinated evidence forgery'}


def scientific_worker(directory,root,family,kind,seal_sha):
    """Solo futuro worker B; se revalida el sello antes de cargar X/y."""
    import numpy as np
    from classical_g2_data import read_g2
    from classical_g2_models import fit_model,predict_scores,ModelFitFailure
    from operational_evaluation import evaluate_windows
    root=Path(root);directory=Path(directory)
    config,impl,metadata,ledger=context(root,family)
    seal=read_json(directory/'preregistration.json')
    if sha256_file(directory/'preregistration.json')!=seal_sha:
        raise ValueError('Sello cambiado antes del worker')
    auth_sha=authorization(root,family,kind,config,impl)
    validate_seal(seal,config,impl,metadata,family,kind,auth_sha)
    event=attempt_state(ledger,seal['attempt_id'])
    if event is None or event['state']!='STARTED':
        raise PermissionError('No ejecutar fuera de una reserva STARTED')
    if kind=='fit':
        require_smoke(root,ledger,family,config,impl)
    stage_contracts=_stage_contract(metadata,kind)
    names=[]
    try:
        if kind=='smoke':
            X=(np.arange(384).reshape(64,6)%31-15).astype(np.float64)/16
            y=(np.arange(64)%2).astype(np.int64)
            model,diag=fit_model(family,X,y,technical=True)
            create_json(directory/'fixture_diagnostics.json',diag)
            first=_serialize_and_reload(directory,'fixture.joblib',model,family,X)
            if not diag['promotable']: raise ValueError('Fixture no convergente')
            fixture_ids=stage_contracts['fixture']['prediction_ids']
            first=_bind_stage(directory,first,'fixture_diagnostics.json',fixture_ids,y.tolist(),fixture_ids,True)
            X,y,rows=read_g2(root,split='train',authorized=True)
            selected=set(metadata['smoke_train_ids'])
            positions=[i for i,r in enumerate(rows) if r['window_id'] in selected]
            if len(positions)!=32: raise ValueError('Sublote train distinto')
            model,diag=fit_model(family,X[positions],y[positions],technical=True)
            create_json(directory/'train_diagnostics.json',diag)
            second=_serialize_and_reload(directory,'train.joblib',model,family,X[positions])
            if not diag['promotable']: raise ValueError('Smoke train no convergente')
            train_ids=[rows[i]['window_id'] for i in positions]
            second=_bind_stage(directory,second,'train_diagnostics.json',train_ids,y[positions].tolist(),train_ids,True)
            _write_reload(directory,family,kind,seal,config,impl,{'fixture':first,'train_smoke':second},seal_sha)
            names=['fixture_diagnostics.json','train_diagnostics.json','fixture.joblib','train.joblib','reload.json']
        else:
            X,y,train_rows=read_g2(root,split='train',authorized=True)
            V,z,rows=read_g2(root,split='validation',authorized=True)
            start=time.perf_counter()
            model,diag=fit_model(family,X,y,V,z)
            elapsed=time.perf_counter()-start
            create_json(directory/'diagnostics.json',diag)
            reloaded=_serialize_and_reload(directory,'model.joblib',model,family,V)
            if not diag['promotable']: raise ValueError('Fit no convergente; no se promociona ni reentrena')
            train_ids=[r['window_id'] for r in train_rows]
            validation_ids=[r['window_id'] for r in rows]
            stage=_bind_stage(directory,reloaded,'diagnostics.json',train_ids,y.tolist(),validation_ids,False)
            _write_reload(directory,family,kind,seal,config,impl,{'fit':stage},seal_sha)
            labels,scores,score_metadata=predict_scores(family,model,V)
            ids=[r['window_id'] for r in rows]
            identity=metadata['contract']['evaluation_identity']
            metrics=evaluate_windows(authorized_ids=ids,window_ids=ids,y_true=z.tolist(),
                group_ids=[r['group_id'] for r in rows],predicted_ids=ids,y_pred=labels.tolist(),
                identity=identity,expected_identity=identity,scores=scores.tolist(),score_metadata=score_metadata)
            create_json(directory/'metrics.json',metrics)
            create_json(directory/'predictions.json',{'window_ids':ids,'labels':labels.tolist(),
                        'scores':scores.tolist(),'score_metadata':score_metadata})
            create_json(directory/'costs.json',_partial_costs(metadata,family,model,V,rows,elapsed,directory/'model.joblib'))
            # Still STARTED, same worker/estimator/fit: a failure preserves the
            # valid fit evidence and consumes its reservation without refitting.
            try:
                integral=measure_integral_costs(root,family,model,fit_wall_seconds=elapsed)
                create_json(directory/'integral_costs_v1.json',integral)
                _validate_integral_completion(directory,metadata,family,
                    read_json(directory/'costs.json'),root=root)
            except Exception as error:
                existing=('model.joblib','diagnostics.json','reload.json','metrics.json',
                          'predictions.json','costs.json','integral_costs_v1.json')
                create_json(directory/'integral_cost_failure_v1.json',{
                    'schema':'issue127_integral_cost_failure/1.0.0',
                    'attempt_id':seal['attempt_id'],'family':family,
                    'state':'FAILED','stage':'INTEGRAL_COSTS_AFTER_FIT',
                    'cause':type(error).__name__,
                    'scope':'preserved fitted model; no retry, reload or new prediction on recovery',
                    'preserved_artifacts':{name:sha256_file(directory/name) for name in existing
                                           if (directory/name).is_file()}})
                raise
            names=['diagnostics.json','model.joblib','reload.json','metrics.json','predictions.json','costs.json',
                   'integral_costs_v1.json']
    except ModelFitFailure as error:
        create_json(directory/'fit_failure_diagnostics.json',error.diagnostics)
        if error.estimator is not None:
            import io,joblib
            stream=io.BytesIO()
            joblib.dump(error.estimator,stream)
            path=directory/'failed_model.joblib'
            create_bytes(path,stream.getvalue())
            create_json(directory/'failed_model_identity.json',{'sha256':sha256_file(path),
                        'promotable':False,'scope':'partial estimator; no recovery prediction'})
        raise
    return {'family':family,'kind':kind,'promotable':True,'attempt_id':seal['attempt_id'],
            'preregistration_sha256':seal_sha,
            'artifacts':{name:sha256_file(directory/name) for name in names}}


def execute(root,family,kind):
    config,impl,metadata,ledger=context(root,family)
    auth_sha=authorization(root,family,kind,config,impl)
    aid=attempt_id(family,kind)
    directory=checked_path(root,REPORTS+'/'+aid)
    seal=read_json(directory/'preregistration.json')
    validate_seal(seal,config,impl,metadata,family,kind,auth_sha)
    def prerequisite():
        if (not _same_json(load_config(root,family),config)
                or not _same_json(implementation(root),impl)):
            raise ValueError('Configuración/implementación cambió antes de reservar bajo lock')
        current_auth=authorization(root,family,kind,config,impl)
        validate_seal(seal,config,impl,metadata,family,kind,current_auth)
        if kind=='fit':
            require_smoke(root,ledger,family,config,impl)
        verify_array_hashes(root,config,kind)
    return run_attempt(ledger,checked_path(root,REPORTS),directory,aid,seal['entry'],scientific_worker,
                       (str(root),family,kind,sha256_file(directory/'preregistration.json')),
                       completion_validator(root),limits=config['resources'],expected_ledger_sha=seal['ledger_before_sha256'],
                       prerequisite=prerequisite)


def dry_run(root):
    from classical_g2_data import make_classical_cost_template
    results={}
    for family in CONFIGS:
        config,impl,metadata,ledger=context(root,family)
        if sha256_file(ledger.path)!=INITIAL_LEDGER_SHA:
            raise RuntimeError('Saldo/historial distinto del previo a Fase A; revisar')
        policy,record=make_classical_cost_template(metadata,family)
        results[family]={'config_hash':config['config_hash'],'status':'DRAFT','sealed':False,
                         'entries':{k:draft_entry(config,impl,metadata,k) for k in ('smoke','fit')},
                         'cost_policy_sha256':policy['policy_sha256'],'cost_status':record['status']}
    return {'state':'ISSUE127_PHASE_A_DRAFT','real_execution':'NOT_AUTHORIZED',
            'budget':ledger.budget(),'ledger_sha256':sha256_file(ledger.path),
            'implementation_manifest_hash':impl['manifest_hash'],'drafts':results}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--dry-run',action='store_true')
    action.add_argument('--validate-fixtures',action='store_true')
    for name in ('prepare','smoke','fit','reconcile'):
        action.add_argument('--'+name,choices=tuple(CONFIGS))
    parser.add_argument('--kind',choices=('smoke','fit'),default='smoke')
    args=parser.parse_args()
    try:
        if args.validate_fixtures:
            import subprocess,sys
            return subprocess.run([sys.executable,'-B',str(ROOT/'ml/tests/run_issue127_safe_tests.py')],check=False).returncode
        if args.prepare: result=prepare(ROOT,args.prepare,args.kind)
        elif args.smoke or args.fit: result=execute(ROOT,args.smoke or args.fit,'smoke' if args.smoke else 'fit')
        elif args.reconcile:
            family=args.reconcile
            config,impl,metadata,ledger=context(ROOT,family)
            authorization(ROOT,family,args.kind,config,impl)
            aid=attempt_id(family,args.kind)
            with campaign_lock(checked_path(ROOT,REPORTS)):
                result=reconcile(ledger,checked_path(ROOT,REPORTS+'/'+aid),aid,completion_validator(ROOT))
        elif args.dry_run: result=dry_run(ROOT)
        else: result={'state':'PHASE_A_ONLY','real_execution':'NOT_AUTHORIZED','hint':'--dry-run or --validate-fixtures'}
        print(json.dumps(result,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2))
        return 0
    except (ValueError,RuntimeError,OSError,KeyError) as error:
        print(json.dumps({'state':'BLOCKED','reason':type(error).__name__+': '+str(error)},ensure_ascii=False))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
