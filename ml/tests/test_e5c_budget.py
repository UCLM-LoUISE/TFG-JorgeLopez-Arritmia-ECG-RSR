"""Artificial budget tests; never load trained weights or ECG data."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rhythm.e5c_budget import VerificationBudget, from_environment


class VerificationBudgetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.protocol = self.root / 'protocol.json'
        self.sha = 'a' * 64
        self.metadata = {'record_id': '203', 'start_tick': 0, 'end_tick': 3600}
        self.body = {'schema': 'e5c-technical-protocol/1', 'max_checkpoint_calls': 300,
                     'frozen': True, 'supports': [self.metadata], 'checkpoint_sha256s': [self.sha]}
        self.protocol.write_text(json.dumps(self.body))
        self.ledger = self.root / 'ledger.sqlite'
        self.budget = VerificationBudget(self.ledger, self.protocol)

    def test_calls_and_failures_are_persisted_without_refunds(self):
        self.budget.reserve('first', self.metadata, [self.sha] * 6)
        self.budget.invoking_member('first', self.sha)
        self.budget.finish('first', 'FAILED')
        restored = VerificationBudget(self.ledger, self.protocol).snapshot()
        self.assertEqual((restored['reserved_calls'], restored['invoked_calls']), (6, 1))
        self.assertEqual(restored['operations'][0]['status'], 'FAILED')

    def test_duplicate_cannot_rerun_even_after_failure(self):
        self.budget.reserve('first', self.metadata, [self.sha])
        self.budget.finish('first', 'FAILED')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.budget.reserve('first', self.metadata, [self.sha])
        self.assertEqual(self.budget.snapshot()['reserved_calls'], 1)

    def test_unknown_support_and_checkpoint_are_rejected_before_counting(self):
        for data, shas in [({**self.metadata, 'record_id': '999'}, [self.sha]),
                           ({**self.metadata, 'start_tick': False}, [self.sha]),
                           (self.metadata, ['b' * 64]), (self.metadata, [])]:
            with self.assertRaises(ValueError):
                self.budget.reserve('invalid', data, shas)
        self.assertEqual(self.budget.snapshot()['reserved_calls'], 0)

    def test_completion_requires_every_reserved_checkpoint_invoked(self):
        self.budget.reserve('run', self.metadata, [self.sha] * 2)
        self.budget.invoking_member('run', self.sha)
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            self.budget.finish('run', 'COMPLETED')
        self.budget.invoking_member('run', self.sha)
        self.budget.finish('run', 'COMPLETED')
        with self.assertRaises(ValueError):
            self.budget.invoking_member('run', self.sha)
        with self.assertRaises(ValueError):
            self.budget.finish('run', 'FAILED')

    def test_unreserved_or_wrong_checkpoint_never_invokes(self):
        with self.assertRaises(ValueError):
            self.budget.invoking_member('none', self.sha)
        self.budget.reserve('run', self.metadata, [self.sha])
        with self.assertRaises(ValueError):
            self.budget.invoking_member('run', 'b' * 64)
        self.assertEqual(self.budget.snapshot()['invoked_calls'], 0)

    def test_concurrent_reservations_cannot_exceed_cap(self):
        def reserve(index):
            try:
                self.budget.reserve(str(index), self.metadata, [self.sha] * 6)
                return True
            except ValueError as error:
                self.assertIn('exhausted', str(error))
                return False
        with ThreadPoolExecutor(max_workers=8) as pool:
            successes = list(pool.map(reserve, range(60)))
        self.assertEqual(sum(successes), 50)
        self.assertEqual(self.budget.snapshot()['reserved_calls'], 300)

    def test_protocol_mutation_rejected_on_new_and_existing_client(self):
        self.protocol.write_text(json.dumps({**self.body, 'comment': 'changed'}))
        with self.assertRaisesRegex(ValueError, 'protocol_changed'):
            self.budget.reserve('run', self.metadata, [self.sha])
        with self.assertRaisesRegex(ValueError, 'protocol_changed'):
            VerificationBudget(self.ledger, self.protocol)

    def test_unfrozen_protocol_and_noncanonical_cap_rejected(self):
        for updates in ({'frozen': False}, {'max_checkpoint_calls': 301}):
            self.protocol.write_text(json.dumps({**self.body, **updates}))
            with self.assertRaises(ValueError):
                VerificationBudget(self.ledger, self.protocol)

    def test_environment_is_explicit_and_complete(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(from_environment())
            os.environ['E5C_VERIFICATION_LEDGER'] = str(self.ledger)
            with self.assertRaisesRegex(ValueError, 'environment_incomplete'):
                from_environment()
            os.environ['E5C_VERIFICATION_PROTOCOL'] = str(self.protocol)
            self.assertEqual(from_environment().snapshot()['reserved_calls'], 0)

    def test_symlink_and_hardlink_database_rejected(self):
        for name, method in [('link', os.symlink), ('hardlink', os.link)]:
            other = self.root / name
            method(self.ledger, other)
            try:
                with self.assertRaises(ValueError):
                    VerificationBudget(other, self.protocol)
            finally:
                other.unlink()

    def test_database_replacement_after_open_cannot_reset_budget(self):
        self.budget.reserve('first', self.metadata, [self.sha] * 6)
        original = self.root / 'original.sqlite'
        self.ledger.rename(original)
        self.ledger.write_bytes(original.read_bytes())
        with self.assertRaisesRegex(ValueError, 'file_replaced'):
            self.budget.reserve('after-replacement', self.metadata, [self.sha])
        with self.assertRaisesRegex(ValueError, 'file_replaced'):
            self.budget.snapshot()

    def test_symlink_replacement_after_open_is_rejected(self):
        original = self.root / 'original.sqlite'
        self.ledger.rename(original)
        self.ledger.symlink_to(original)
        with self.assertRaises((OSError, ValueError)):
            self.budget.snapshot()


if __name__ == '__main__':
    unittest.main()
