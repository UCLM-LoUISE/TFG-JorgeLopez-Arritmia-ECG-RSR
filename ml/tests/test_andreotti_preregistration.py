"""#138 recipes/ledger gates using fabricated metadata and private TMP only."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from attempt_ledger import AttemptLedger
from evaluation_guards import digest_json
import andreotti_preregistration as p
from test_attempt_ledger import fixture_history


def inputs():
    contract={'config_hash':p.CONTRACT_HASH,
              'evaluation_identity':{'split_sha256':p.SPLIT_SHA,'preparation_ref':p.PREPARATION_REF}}
    rows={split:[{'window_id':f'fixture_{split}_{i}','target_class':i%2,
                  'group_id':f'fixture_{split}_{i}'} for i in range(2)]
          for split in ('train','validation')}
    impl={'sha256':'a'*64,'files':{'fixture.py':'b'*64}}
    env={'cuda_available':True,'gpu_model':'FABRICATED_NOT_PROBED','python_version':'3.12.3',
         'libraries':{'fabricated_backend':'1.0'}}
    return contract,rows,impl,env


def authorization(config,kind='smoke',ledger_sha='b'*64):
    return {'schema':'rhythm_andreotti_authorization/1.0.0','issue':138,'approved':True,
        'approved_by':'fixture_operator_not_real_GO','family':p.FAMILY,'kind':kind,
        'attempt_id':config['attempt_ids'][kind],'config_hash':config['config_hash'],
        'implementation_hash':'a'*64,'ledger_sha256':ledger_sha,
        'development_access':True,'cost_measurements_approved':kind=='screening'}


class ProposalTests(unittest.TestCase):
    def test_persisted_config_identical_to_proposal_and_source105(self):
        config=p.load_config(Path(__file__).resolve().parents[2])
        self.assertEqual(config,p.proposed_config())
        self.assertEqual(config['config_hash'],p.config_digest(config))
        self.assertEqual(config['status'],'PROPOSED_PENDING_OPERATOR')

    def test_mutations_cannot_be_legitimized_by_rehashing(self):
        mutations=[('training','batch_size',8),('training','seed',43),
            ('training','learning_rate',.002),('resources','maximum_wall_seconds',7201),
            ('architecture','flatten_features',64),('input','source_unit','ADC')]
        for section,key,value in mutations:
            config=p.proposed_config();config[section][key]=value
            config['config_hash']=p.config_digest(config)
            with self.subTest(key=key),self.assertRaises(ValueError):p.validate_config(config)

    def test_calls_do_not_share_mutable_scientific_objects(self):
        a=p.proposed_config();a['training']['betas'][0]=0.;a['architecture']['residual_channels'][0]=99
        self.assertEqual(p.proposed_config()['training']['betas'],[.9,.999])
        self.assertEqual(p.proposed_config()['architecture']['residual_channels'][0],16)

    def test_source_modified_blocks_before_config_read(self):
        with patch.object(p,'sha256_file',return_value='e'*64):
            with self.assertRaises(ValueError):p.load_config(Path(__file__).resolve().parents[2])

    def test_individual_go_cannot_authorize_other_attempt(self):
        config=p.proposed_config()
        for kind in ('smoke','screening'):
            auth=authorization(config,kind)
            p.validate_authorization(auth,config,{'sha256':'a'*64},kind)
            with self.assertRaises(PermissionError):
                p.validate_authorization(auth,config,{'sha256':'a'*64},'screening' if kind=='smoke' else 'smoke')

    def test_malformed_or_extra_authority_rejected(self):
        config=p.proposed_config()
        mutations={'approved':False,'issue':True,'implementation_hash':'c'*64,
                   'approved_by':' operator\n','development_access':False,'cost_measurements_approved':False,
                   'family':'BiLSTM','ledger_sha256':None,'attempt_id':'reused_name'}
        for key,value in mutations.items():
            auth=authorization(config,'screening');auth[key]=value
            with self.subTest(key=key),self.assertRaises(PermissionError):
                p.validate_authorization(auth,config,{'sha256':'a'*64},'screening')
        auth=authorization(config);auth['retry']=True
        with self.assertRaises(PermissionError):p.validate_authorization(auth,config,{'sha256':'a'*64},'smoke')

    def test_metadata_is_never_part_of_predictor_representation(self):
        config=p.proposed_config();contract,rows,impl,env=inputs()
        before=deepcopy(rows)
        reg=p.build_preregistration(config,contract,rows,impl,env,'screening')
        self.assertEqual(rows,before)
        self.assertEqual(reg['family'],'Andreotti_ResNet')
        self.assertEqual(reg['representation'],'identity_then_window_zscore_3600x1')
        self.assertEqual(reg['parameters'],config)

    def test_overlap_subject_or_id_rejected(self):
        for key in ('group_id','window_id'):
            contract,rows,impl,env=inputs()
            rows['validation'][0][key]=rows['train'][0][key]
            with self.subTest(key=key),self.assertRaises(ValueError):
                p.build_preregistration(p.proposed_config(),contract,rows,impl,env,'smoke')

    def test_invalid_data_contract_or_cpu_environment_rejected(self):
        for variant in ('contract','split','cpu','test'):
            contract,rows,impl,env=inputs()
            if variant=='contract':contract['config_hash']='b'*64
            elif variant=='split':contract['evaluation_identity']['split_sha256']='b'*64
            elif variant=='cpu':env['cuda_available']=False
            else:rows['test']=rows.pop('validation')
            with self.subTest(variant=variant),self.assertRaises(ValueError):
                p.build_preregistration(p.proposed_config(),contract,rows,impl,env,'screening')

    def test_existing_ledger_accepts_only_one_initial_and_one_screening(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);history,_=fixture_history(root)
            ledger=AttemptLedger(root/'fixture_attempts.json',history)
            config=p.proposed_config();contract,rows,impl,env=inputs()
            smoke=p.build_preregistration(config,contract,rows,impl,env,'smoke')
            fit=p.build_preregistration(config,contract,rows,impl,env,'screening')
            ledger.reserve(config['attempt_ids']['smoke'],smoke)
            with self.assertRaises(ValueError):ledger.reserve(config['attempt_ids']['smoke'],smoke)
            with self.assertRaises(ValueError):ledger.reserve('fixture_second_initial',smoke)
            ledger.reserve(config['attempt_ids']['screening'],fit)
            with self.assertRaises(ValueError):ledger.reserve('fixture_second_screening',fit)
            budget=ledger.budget()
            self.assertEqual(budget['categories']['screening']['used'],2)
            self.assertEqual(budget['categories']['technical_smoke']['used'],1)

    def test_runtime_identity_pins_shared_cost_and_supervisor_modules(self):
        root=Path(__file__).resolve().parents[2]
        identity=p.implementation_identity(root)
        for name in ('classical_g2_workflow','fcn_costs','cost_protocol','attempt_ledger',
                     'sequence_experiment','sequence_training','andreotti_model','andreotti_training'):
            self.assertIn('ml/src/rhythm/'+name+'.py',identity['files'])
        self.assertEqual(identity['sha256'],digest_json(identity['files']))
        self.assertIn(p.SOURCE_PATH,identity['files'])
