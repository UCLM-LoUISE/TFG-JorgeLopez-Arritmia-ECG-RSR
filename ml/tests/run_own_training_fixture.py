"""Explicit artificial CUDA integration of the NEW training runner, no datasets.

Run only with --cuda-artificial; temporary identities/ledgers are never the
production campaign files. Exercises real fit, checkpoint, reload, and failure
accounting plumbing under dependency injection. No historic model is loaded.
"""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src/rhythm'))
import own_campaign as campaign

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--cuda-artificial',action='store_true',required=True)
    parser.parse_args()
    import numpy as np
    source_root=Path(__file__).resolve().parents[2]
    config=campaign.read(source_root/campaign.CONFIG)
    config['training']['max_epochs']=2
    summaries=[]
    with tempfile.TemporaryDirectory(prefix='own-nafib-fixture-') as temp:
        root=Path(temp)
        for relative in campaign.MODEL_FILES:
            target=root/relative;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes((source_root/relative).read_bytes())
        campaign.write(root/campaign.CONFIG,config)
        reports,models=root/'reports',root/'models'
        prereg={'fixture_only':True}
        campaign.write(reports/'preregistration.json',prereg)
        ledger=campaign.CampaignLedger(reports,campaign.sha(reports/'preregistration.json'),campaign.allowed_ids(config))
        with ledger.lock():ledger.initialize()
        rows={s:[{'target_class':i%2,'group_id':s+'-'+str(i),'record_id':str(i),
                  'window_id':s+'-fixture-'+str(i)} for i in range(16)] for s in ('train','validation')}
        x=np.random.default_rng(555).normal(size=(16,3600,1)).astype(np.float32)
        arrays={s:x.copy() for s in rows};valid={s:np.ones(16,dtype=bool) for s in rows}
        with patch.object(campaign,'context',return_value=(root,config,reports,models,prereg)), patch.object(campaign,'_prepared',return_value=(arrays,valid,rows)):
            for configuration in ('C1','C2'):
                run=configuration+'_seed42'
                campaign.train(root,run)
                result=campaign.read(reports/run/'result.json')
                assert result['reload_equal'] and result['cpu_gpu_equivalent']
                assert result['epochs']==2
                assert ledger.state()['attempts'][run]['state']=='COMPLETED'
                try:campaign.train(root,run)
                except PermissionError:pass
                else:raise AssertionError('Consumed fixture attempt reused')
                summaries.append({'configuration':configuration,'epochs':2,'reload_equal':True,'cpu_gpu_equivalent':True,'reuse_rejected':True})
    print(json.dumps({'scope':'ARTIFICIAL_CUDA_RUNNER_ONLY','results':summaries}))

if __name__=='__main__':main()
