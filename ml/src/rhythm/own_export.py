"""Seal the representative deployment manifest without loading weights or data.

Training/selection evidence is revalidated; this does not promote a scientific
freeze, renew C142, or authorize another fit. Existing manifests are immutable.
"""
import argparse
from pathlib import Path

try:
    from .own_campaign import CONFIG, CAMPAIGN, CampaignLedger, allowed_ids, context, compute_selection, digest, read, sha, write
except ImportError:
    from own_campaign import CONFIG, CAMPAIGN, CampaignLedger, allowed_ids, context, compute_selection, digest, read, sha, write


def export(root):
    root, config, reports, models, prereg = context(root)
    ledger = CampaignLedger(reports, sha(reports / 'preregistration.json'), allowed_ids(config))
    with ledger.lock():
        selection = compute_selection(reports, config, ledger)
        if selection != read(reports / 'selection.json'):
            raise ValueError('Selection changed')
        if any(row['state'] == 'RUNNING' for row in ledger.state()['attempts'].values()):
            raise ValueError('Campaign still active')
        configuration = selection['configuration']
        result = read(reports / f'{configuration}_seed42/result.json')
        checkpoint = models / f'{configuration}_seed42/checkpoint.pt'
        if (result['configuration'] != configuration or result['seed'] != 42
                or result['status'] != 'COMPLETED' or result['test_executed'] is not False
                or result['checkpoint_sha256'] != sha(checkpoint)):
            raise ValueError('Representative checkpoint identity/integrity mismatch')
        manifest = {
            'schema': 'own_nafib_selected/1.0.0', 'campaign_id': CAMPAIGN,
            'model_id': config['model_id'], 'model_version': config['model_version'],
            'configuration': configuration, 'seed': 42,
            'checkpoint_epoch': result['checkpoint_epoch'],
            'checkpoint_path': str(checkpoint.relative_to(root)), 'checkpoint_sha256': sha(checkpoint),
            'protocol_path': CONFIG, 'protocol_sha256': sha(root / CONFIG),
            'preregistration_sha256': ledger.prereg_hash,
            'selection_sha256': sha(reports / 'selection.json'),
            'preparation': {'version': result['preparation']['version'], 'sha256': digest(result['preparation'])},
            'implementation': {name: sha(root / name) for name in (
                'ml/src/rhythm/own_model.py', 'ml/src/rhythm/own_preparation.py', 'ml/src/rhythm/own_worker.py')},
            'authorized': True, 'authorization_sha256': prereg['authorization_sha256'],
            'experimental': True, 'clinical_validated': False, 'test_executed': False,
            'device_efficacy': 'NOT_EVALUABLE', 'source_profiles': ['mitbih_mlii', 'device_adc'],
            'scientific_freeze': 'FREEZE_BLOCKED', 'academic_D02': 'PENDING_ACADEMIC_SCOPE_RESOLUTION',
        }
        destination = models / 'selected.json'
        write(destination, manifest)
        return {'path': str(destination), 'sha256': sha(destination), 'configuration': configuration, 'seed': 42}


if __name__ == '__main__':
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', default=str(Path(__file__).resolve().parents[3]))
    print(json.dumps(export(parser.parse_args().root)))
