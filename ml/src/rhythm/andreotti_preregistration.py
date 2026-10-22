"""#138: proposed recipe and individual authorizations; no campaign on import.

Own adaptation specification under #105. Historical modules remain immutable.
No authorizations are created here, including from --describe.
"""
from copy import deepcopy
import ast
import json
from pathlib import Path
import platform
import re

from evaluation_guards import (SPLIT_SHA, PREPARATION_REF, checked_path,
                               digest_json, sha256_file, assert_ids)

CONFIG_PATH = 'ml/configs/rhythm_v1/andreotti_resnet_v1.json'
SOURCE_PATH = 'ml/configs/rhythm_v1/comparacion_publicada_v1.json'
SOURCE_SHA = 'a52a838f4b67967fcc4e71da84edd89e4aabd6c0741bc01eaaa5a9a673a3d166'
CONTRACT_HASH = '87f5f14668a167211754f4be03ec0173afcca6598b47de5dc2d59840840e6e4c'
FAMILY = 'Andreotti_ResNet'
SHA = re.compile(r'[0-9a-f]{64}')
TRAINING = {'seed': 42, 'batch_size': 16, 'max_epochs': 60, 'patience': 8,
            'optimizer': 'Adam', 'learning_rate': .001, 'betas': [.9, .999],
            'epsilon': 1e-8, 'weight_decay': 0., 'scheduler': None,
            'class_balance': 'effective_train_balanced_weights',
            'checkpoint_metric': 'validation_macro_f1', 'tie_policy': 'first_maximum'}
RESOURCES = {'minimum_available_ram_bytes': 4*1024**3, 'minimum_free_cuda_bytes': 4*1024**3,
             'maximum_wall_seconds': 7200, 'maximum_process_rss_bytes': 10*1024**3,
             'cpu_threads': 4, 'device': 'cuda:0'}
AUTH_KEYS = {'schema','issue','approved','approved_by','family','kind','attempt_id',
             'config_hash','implementation_hash','ledger_sha256','development_access',
             'cost_measurements_approved'}


def config_digest(config):
    return digest_json({k:v for k,v in config.items() if k != 'config_hash'})


def proposed_config():
    from andreotti_model import ARCHITECTURE
    config = {'schema': 'rhythm_andreotti_candidate/1.0.0', 'issue': 138,
        'status': 'PROPOSED_PENDING_OPERATOR', 'family': FAMILY,
        'configuration_id': 'andreotti_resnet_mitbih_10s_v1',
        'source': {'path': SOURCE_PATH, 'sha256': SOURCE_SHA,
                   'snapshot': 'db7a0c08a5a7196febf698cd98839768416704fb'},
        'architecture': deepcopy(ARCHITECTURE),
        'input': {'window_samples': 3600, 'channels': 1, 'dtype': 'float32',
                  'source_unit': 'mV', 'sampling_rate_hz': 360,
                  'preparation': 'identity_then_per_window_zscore_float64_ddof0',
                  'split_sha256': SPLIT_SHA},
        'invalid_windows': {'train': 'record_exclusions_then_fit_effective_train_only',
            'validation': 'unavailable_with_reason_keep_all_denominators',
            'support_gate': {'afib_groups_train': 3, 'afib_groups_validation': 2,
                             'minimum_afib_windows_per_group': 2},
            'reader_integrity_failure': 'STOP_NOT_A_SILENT_EXCLUSION'},
        'training': deepcopy(TRAINING), 'resources': deepcopy(RESOURCES),
        'attempt_ids': {'smoke': 'issue138_andreotti_smoke_01',
                        'screening': 'issue138_andreotti_screening_01'},
        'paths': {'reports': 'ml/reports/rhythm_v1/issue138_andreotti_v1',
                  'models': 'ml/models/rhythm_v1/issue138_andreotti_v1'}}
    config['config_hash'] = config_digest(config)
    return config


def validate_config(config):
    if not isinstance(config, dict) or digest_json(config) != digest_json(proposed_config()):
        raise ValueError('Recipe differs from #138 proposal; no automatic batch or architecture change.')


def load_config(root):
    from fcn_experiment import read_json
    if sha256_file(checked_path(root, SOURCE_PATH)) != SOURCE_SHA:
        raise ValueError('Frozen #105 adaptation modified.')
    config = read_json(checked_path(root, CONFIG_PATH))
    validate_config(config)
    return config


def implementation_identity(root):
    """Pin own sources and transitive local Python imports, no scientific data.

    Includes imports that are only used at runtime. Configs #105/#138 and
    historical sequence configs are explicit authorities, not data reads.
    """
    root = Path(root)
    pending = ['andreotti_model', 'andreotti_preregistration', 'andreotti_training',
               'andreotti_experiment']
    files = {}
    while pending:
        name = pending.pop()
        relative = 'ml/src/rhythm/' + name + '.py'
        if relative in files:
            continue
        path = checked_path(root, relative)
        files[relative] = sha256_file(path)
        source = path.read_text(encoding='utf-8')
        for node in ast.walk(ast.parse(source)):
            names = ([node.module] if isinstance(node, ast.ImportFrom) and node.module
                     else [x.name for x in node.names] if isinstance(node, ast.Import) else [])
            for module in names:
                local = module.split('.')[0]
                if (root / 'ml/src/rhythm' / (local + '.py')).is_file():
                    pending.append(local)
    for relative in (CONFIG_PATH, SOURCE_PATH,
                     'ml/configs/rhythm_v1/bilstm_inicial_v1.json',
                     'ml/configs/rhythm_v1/tcn_inicial_v1.json'):
        files[relative] = sha256_file(checked_path(root, relative))
    return {'files': dict(sorted(files.items())), 'sha256': digest_json(files)}


def validate_authorization(auth, config, impl, kind):
    validate_config(config)
    if kind not in ('smoke','screening') or not isinstance(auth,dict) or set(auth)!=AUTH_KEYS:
        raise PermissionError('Individual external authorization required.')
    exact = {'schema':'rhythm_andreotti_authorization/1.0.0','issue':138,
        'approved':True,'family':FAMILY,'kind':kind,'attempt_id':config['attempt_ids'][kind],
        'config_hash':config['config_hash'],'implementation_hash':impl.get('sha256'),
        'development_access':True, 'cost_measurements_approved': kind=='screening'}
    if (any(type(auth[k]) is not type(v) or auth[k]!=v for k,v in exact.items())
        or any(not isinstance(auth[k],str) or not SHA.fullmatch(auth[k])
               for k in ('config_hash','implementation_hash','ledger_sha256'))):
        raise PermissionError('GO identity, access or cost scope mismatch.')
    who=auth['approved_by']
    if not isinstance(who,str) or not who.strip() or who!=who.strip() or any(ord(c)<32 for c in who):
        raise PermissionError('Named operator required.')


def build_preregistration(config, contract, rows, impl, environment, kind):
    validate_config(config)
    if (kind not in ('smoke','screening') or contract.get('config_hash')!=CONTRACT_HASH
        or contract.get('evaluation_identity',{}).get('split_sha256')!=SPLIT_SHA
        or contract['evaluation_identity'].get('preparation_ref')!=PREPARATION_REF):
        raise ValueError('Frozen #120 contract/split/identity mismatch.')
    if not isinstance(impl,dict) or not SHA.fullmatch(impl.get('sha256','')):
        raise ValueError('Runtime identity required.')
    if not isinstance(rows,dict) or set(rows)!={'train','validation'}:
        raise ValueError('Development populations only.')
    population, ids, groups = {}, {}, {}
    for split in ('train','validation'):
        part=rows[split]
        if (not isinstance(part,list) or not part or any(not isinstance(r,dict)
            or type(r.get('target_class')) is not int or r['target_class'] not in (0,1)
            or not isinstance(r.get('group_id'),str) or not r['group_id'].strip() for r in part)):
            raise ValueError('Invalid population metadata.')
        ids[split]=assert_ids([r.get('window_id') for r in part])
        groups[split]={r['group_id'] for r in part}
        population[split]=[{k:r[k] for k in ('window_id','target_class','group_id')} for r in part]
    if set(ids['train']) & set(ids['validation']) or groups['train'] & groups['validation']:
        raise ValueError('Overlapping subjects/IDs forbidden.')
    if {r['target_class'] for r in rows['train']} != {0,1}:
        raise ValueError('Both train classes required.')
    if (environment.get('cuda_available') is not True or not environment.get('gpu_model')
        or not environment.get('python_version') or not environment.get('libraries')):
        raise ValueError('CUDA environment required; no CPU fallback.')
    result={'category':'technical_smoke' if kind=='smoke' else 'screening',
        'family':FAMILY,'configuration_id':config['configuration_id'],
        'representation':'identity_then_window_zscore_3600x1', 'seed':42,
        'protocol_ref':'issue138_andreotti_v1','split_sha256':SPLIT_SHA,
        'recipe_ref':PREPARATION_REF,'configuration_sha256':config['config_hash'],
        'population_sha256':digest_json(population),'code_sha256':impl['sha256'],
        'parameters':deepcopy(config),
        'environment':{'python_version':environment['python_version'],'platform':platform.platform(),
            'libraries':deepcopy(environment['libraries']),
            'dependencies_sha256':digest_json(environment['libraries'])},
        'resources':{'compute_backend':'cuda','gpu_device':environment['gpu_model'],
            'cpu_threads':4,'maximum_wall_seconds':7200,'maximum_process_rss_bytes':10*1024**3}}
    if kind=='smoke':
        result['smoke_kind']='initial'
    return result
