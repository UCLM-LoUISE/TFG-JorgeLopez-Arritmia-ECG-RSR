"""Shared committee loop under E5-D, using six artificial constant models only."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rhythm import e5c_worker as worker
from rhythm import e5d_device as adapter
from test_e5c_worker import artificial_resident, FakeBudget
from test_e5d_device import window, admission


class DeviceWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.resident = artificial_resident(self.root)
        native_prepare = self.resident.prepare
        self.resident.prepare = lambda raw, request, physical_metadata=None: native_prepare(raw, request)
        self.resident.device_budget = FakeBudget()
        self.w = window(); self.a = admission(self.w)
        self.patches = [patch.object(worker, 'read_pinned', return_value=b''), patch.object(adapter, 'read_admission', return_value=self.a)]
        for mock in self.patches:
            mock.start(); self.addCleanup(mock.stop)

    def run_device(self):
        return self.resident.predict(self.w, 'synthetic-session', 'synthetic-request', device=True)

    def test_same_six_model_loop_and_four_experts_different_domain(self):
        result = self.run_device()
        self.assertEqual(sum(m.calls for m in self.resident.models.values()), 6)
        self.assertEqual(len(result['experts']), 4)
        self.assertEqual(result['policy_id'], adapter.POLICY_ID)
        self.assertEqual(result['execution_receipt']['source']['unit'], 'mV')
        self.assertEqual(self.resident.budget.events, [])
        self.assertEqual(self.resident.device_budget.events[0], ('reserve', 6))
        receipt = self.root / result['execution_receipt']['receipt_ref']
        self.assertIn('e5d_execution_receipt/1', receipt.read_text())
        self.assertEqual(result['attribution'], 'atribución no calculada')
        self.assertEqual(result['expert_review'], 'revisión experta pendiente')

    def test_profile_failure_never_invokes_models(self):
        self.w['device_identity']['firmware_build_id'] = 'other'
        with self.assertRaisesRegex(ValueError, 'identity'):
            self.run_device()
        self.assertEqual(sum(m.calls for m in self.resident.models.values()), 0)

    def test_unfrozen_original_support_denied_before_models(self):
        self.resident.device_budget.reserve = lambda *_: (_ for _ in ()).throw(ValueError('e5d_budget_support_not_frozen'))
        with self.assertRaisesRegex(ValueError, 'not_frozen'):
            self.run_device()
        self.assertEqual(sum(m.calls for m in self.resident.models.values()), 0)

    def test_missing_expert_does_not_renormalize(self):
        self.resident.models['TCN'].action = lambda _: (_ for _ in ()).throw(RuntimeError('synthetic member failure'))
        result = self.run_device()
        self.assertEqual(result['status'], 'UNAVAILABLE')
        self.assertIsNone(result['result']['predicted_class'])
        self.assertEqual(result['experts'][-1]['weight'], .1)
        self.assertEqual(result['opinions']['unavailable'], 1)
        self.assertEqual(self.resident.device_budget.events[-1], ('finish', 'FAILED'))

    def test_changed_authority_after_last_call_invalidates_publication(self):
        changed = copy.deepcopy(self.a); changed['policy_sha256'] = 'f' * 64
        with patch.object(adapter, 'read_admission', side_effect=[self.a, changed]):
            result = self.run_device()
        self.assertEqual(result['status'], 'UNAVAILABLE')
        self.assertIsNone(result['result']['predicted_class'])
        self.assertEqual(result['opinions']['unavailable'], 4)

    def test_stop_before_first_call_preserves_manual_latch_contract(self):
        target = self.root / worker.STOP_DIRECTORY / 'synthetic-session/STOP'; target.parent.mkdir(parents=True); target.touch()
        with self.assertRaises(InterruptedError):
            self.run_device()
        self.assertEqual(sum(m.calls for m in self.resident.models.values()), 0)

    def test_partial_output_after_stop_never_publishes(self):
        def stop(_):
            target = self.root / worker.STOP_DIRECTORY / 'synthetic-session/STOP'; target.parent.mkdir(parents=True); target.touch()
        self.resident.models['C1_42'].action = stop
        result = self.run_device()
        self.assertEqual(result['status'], 'UNAVAILABLE')
        self.assertIsNone(result['result']['predicted_class'])
        self.assertEqual(result['execution_receipt']['checkpoint_forwards'], 1)


if __name__ == '__main__':
    unittest.main()
