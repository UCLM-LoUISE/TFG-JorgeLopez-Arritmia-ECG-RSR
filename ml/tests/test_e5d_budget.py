"""Budget persistence with fictional hashes only; never calls a trained model."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from rhythm.e5d_budget import DeviceBudget


class DeviceBudgetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.directory = self.root / 'private/e5d-unit'; self.directory.mkdir(parents=True)
        self.checkpoints = [hashlib.sha256(str(i).encode()).hexdigest() for i in range(6)]
        self.support = {'source_ref': 'synthetic', 'signal_epoch_id': 'epoch', 'clock_id': 'clock', 'channel_ref': 'A0',
            'start_tick': 0, 'end_tick': 10000, 'raw_sha256': 'a' * 64, 'profile_sha256': 'b' * 64,
            'policy_sha256': 'c' * 64, 'data_partition': 'private_development', 'origin_evidence_sha256': 'd' * 64}
        self.protocol = {'schema': 'e5d-technical-protocol/1', 'frozen': True, 'physical_admission_verified': True,
                         'max_checkpoint_calls': 24, 'checkpoint_sha256s': self.checkpoints, 'supports': [self.support]}

    def create(self):
        content = json.dumps(self.protocol).encode(); (self.directory / 'protocol.json').write_bytes(content)
        return DeviceBudget(self.root, 'private/e5d-unit/ledger.sqlite', 'private/e5d-unit/protocol.json', hashlib.sha256(content).hexdigest())

    def test_limit_24_persists_and_is_independent(self):
        budget = self.create()
        for i in range(4):
            budget.reserve(str(i), self.support, self.checkpoints)
            for checkpoint in self.checkpoints:
                budget.invoking_member(str(i), checkpoint)
            budget.finish(str(i), 'COMPLETED')
        self.assertEqual(budget.snapshot()['invoked_calls'], 24)
        other = self.create()
        with self.assertRaisesRegex(ValueError, 'exhausted'):
            other.reserve('five', self.support, self.checkpoints)
        self.assertEqual(other.snapshot()['remaining_reservations'], 0)

    def test_failure_does_not_refund_reserved_capacity(self):
        budget = self.create(); budget.reserve('one', self.support, self.checkpoints)
        budget.invoking_member('one', self.checkpoints[0]); budget.finish('one', 'FAILED')
        snapshot = budget.snapshot()
        self.assertEqual(snapshot['reserved_calls'], 6); self.assertEqual(snapshot['invoked_calls'], 1)
        self.assertEqual(snapshot['remaining_reservations'], 18)

    def test_duplicate_support_invocation_id_rejected(self):
        budget = self.create(); budget.reserve('same', self.support, self.checkpoints)
        with self.assertRaisesRegex(ValueError, 'duplicate_operation'):
            budget.reserve('same', self.support, self.checkpoints)

    def test_changed_original_signal_or_profile_denied_before_forward(self):
        budget = self.create()
        for field in ('raw_sha256', 'profile_sha256', 'policy_sha256', 'source_ref', 'clock_id'):
            changed = dict(self.support, **{field: 'e' * 64})
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'not_frozen'):
                budget.reserve(field, changed, self.checkpoints)
        self.assertEqual(budget.snapshot()['invoked_calls'], 0)

    def test_changed_protocol_file_rejected(self):
        budget = self.create(); (self.directory / 'protocol.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'artifact_hash'):
            budget.reserve('one', self.support, self.checkpoints)

    def test_replaced_ledger_rejected_on_existing_guard(self):
        budget = self.create(); (self.directory / 'ledger.sqlite').rename(self.directory / 'archived.sqlite'); (self.directory / 'ledger.sqlite').write_text('')
        with self.assertRaisesRegex(ValueError, 'file_replaced'):
            budget.snapshot()

    def test_counter_cannot_be_reopened_under_another_protocol(self):
        self.create(); self.protocol['supports'][0]['raw_sha256'] = 'e' * 64
        with self.assertRaisesRegex(ValueError, 'protocol_changed'):
            self.create()

    def test_unfrozen_or_unadmitted_protocol_rejected(self):
        for field in ('frozen', 'physical_admission_verified'):
            self.protocol[field] = False
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'protocol'):
                self.create()
            self.protocol[field] = True

    def test_checkpoint_order_and_population_fixed(self):
        budget = self.create()
        with self.assertRaisesRegex(ValueError, 'checkpoints_changed'):
            budget.reserve('one', self.support, self.checkpoints[::-1])
        self.assertEqual(budget.snapshot()['reserved_calls'], 0)

    def test_no_claim_of_completion_after_partial_calls(self):
        budget = self.create(); budget.reserve('one', self.support, self.checkpoints)
        budget.invoking_member('one', self.checkpoints[0])
        with self.assertRaisesRegex(ValueError, 'incomplete_calls'):
            budget.finish('one', 'COMPLETED')

    def test_wrong_member_cannot_consume_next_reservation(self):
        budget = self.create(); budget.reserve('one', self.support, self.checkpoints)
        with self.assertRaisesRegex(ValueError, 'not_reserved'):
            budget.invoking_member('one', self.checkpoints[-1])


if __name__ == '__main__':
    unittest.main()
