"""Derived-report provenance using artificial receipts only; no E4/model files."""
import json
from pathlib import Path
import tempfile
import unittest

from ml.scripts.e5a_report import derive_report
from ml.src.rhythm.e5a_trace import sha256
from ml.tests.test_e5a_report import report_fixture, card_bundle


def source_revision(root, *, change_diagnostics=None, change_verification=None, change_cards=None):
    private = root / 'private/e5a-auditoria-ensemble/artificial-original'
    public = root / 'artifacts/tfg/e5a_ensemble_explicabilidad/artificial-original'
    (private / 'trace').mkdir(parents=True)
    public.mkdir(parents=True)
    written = {}

    def write(name, data):
        path = private / name
        path.write_text(json.dumps(data, sort_keys=True) + '\n')
        written[str(path.relative_to(root))] = sha256(path)
        return path

    diagnostics, base, inventory = report_fixture()
    sources = {'private/e4c3-mitbih-completo/protocol.json': 'f' * 64,
               'private/e4c3-mitbih-completo/results.jsonl': 'e' * 64}
    # Only strings referring to nonexistent E4 paths: a successful derivation proves
    # that it does not need to reopen the original campaign or any model artifact.
    base['protected_files'] = sources
    diagnostics['inputs'] = {name: {'sha256': digest} for name, digest in sources.items()}
    inventory['source_files'] = []
    bundle = card_bundle(emulate_real_contract=True)
    bundle.update(source_files=sources, scanned_receipts=99, eligible_receipts=12)
    if change_diagnostics:
        change_diagnostics(diagnostics)
    if change_cards:
        change_cards(bundle)
    write('base-and-preservation.json', base)
    inventory_path = write('inventory.json', inventory)
    verification = {'inventory_sha256': sha256(inventory_path),
                    'entries': len(inventory['candidate_records']), 'source_hashes_verified': 0}
    if change_verification:
        change_verification(verification)
    write('inventory-verification.json', verification)
    diagnostic_path = write('diagnostics-final2.json', diagnostics)
    cards_path = write('trace/trace-cards.json', bundle)
    for name in ('informe_e5a.html', 'fichas_trazabilidad.html'):
        (public / name).write_text('<html lang="es"><p>Artificial original evidence</p></html>')
    cards_name = str(cards_path.relative_to(root))
    original = {'schema': 'e5a_trace_receipt/1', 'source_files': sources,
                'script_sha256': 'a' * 64, 'module_sha256': 'b' * 64,
                'outputs': {cards_name: sha256(cards_path),
                            str((public / 'fichas_trazabilidad.html').relative_to(root)):
                            sha256(public / 'fichas_trazabilidad.html')},
                'selected_jobs': {k: c['identity']['job_id'] for k, c in bundle['cards'].items()},
                'eligible_receipts': 12, 'scanned_receipts': 99}
    original_path = write('trace/receipt.json', original)
    previous = {'schema': 'e5a_report_final_receipt/1',
                'inputs': {cards_name: sha256(cards_path),
                           str(diagnostic_path.relative_to(root)): sha256(diagnostic_path),
                           str(original_path.relative_to(root)): sha256(original_path)},
                'outputs': {str(p.relative_to(root)): sha256(p) for p in public.iterdir()},
                'final_code': {'ml/scripts/e5a_report.py': 'c' * 64}}
    write('report-final-receipt.json', previous)
    write('closure-verification.json', {'schema': 'e5a_closure_verification/1',
                                       'evidence_files': dict(written)})
    return private, public


class DerivedReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def derive(self, destination='artificial-derived'):
        return derive_report(self.root, 'artificial-original', destination)

    def assert_no_destination(self):
        self.assertFalse((self.root / 'private/e5a-auditoria-ensemble/artificial-derived').exists())
        self.assertFalse((self.root / 'artifacts/tfg/e5a_ensemble_explicabilidad/artificial-derived').exists())

    def test_new_revision_preserves_original_bytes_and_both_provenance_stages(self):
        source_revision(self.root)
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        receipt = self.derive()
        self.assertTrue(receipt['trace_cards_byte_identical'])
        self.assertEqual(receipt['original_generation_receipt']['script_sha256'], 'a' * 64)
        self.assertEqual(receipt['previous_revalidation_receipt']['code']['ml/scripts/e5a_report.py'], 'c' * 64)
        self.assertNotEqual(receipt['current_revalidation_code']['ml/scripts/e5a_report.py'], 'a' * 64)
        self.assertEqual(receipt['metadata']['common']['windows'], 6)
        self.assertEqual(receipt['metadata']['baseline_full']['n'], 12)
        for path, content in before.items():
            self.assertEqual(path.read_bytes(), content)
        for name, digest in receipt['outputs'].items():
            self.assertEqual(sha256(self.root / name), digest)
        self.assertEqual(receipt['new_trained_forwards'], 0)

    def test_tampered_original_receipt_is_rejected_without_outputs(self):
        private, _ = source_revision(self.root)
        with (private / 'trace/receipt.json').open('a') as handle:
            handle.write(' ')
        with self.assertRaisesRegex(ValueError, 'closure evidence changed'):
            self.derive()
        self.assert_no_destination()

    def test_inventory_verification_mismatch_is_rejected(self):
        source_revision(self.root, change_verification=lambda v: v.update(inventory_sha256='0' * 64))
        with self.assertRaisesRegex(ValueError, 'inventory verification mismatch'):
            self.derive()
        self.assert_no_destination()

    def test_sealed_inconsistent_population_is_rejected(self):
        def alter(diagnostics):
            diagnostics['comparisons'][1]['intersection']['by_class'] = {'N': 3, 'AFIB': 3}
        source_revision(self.root, change_diagnostics=alter)
        with self.assertRaisesRegex(ValueError, 'inconsistent population'):
            self.derive()
        self.assert_no_destination()

    def test_sealed_card_cannot_claim_a_calculated_attribution(self):
        def alter(bundle):
            bundle['cards']['TN']['ecg_attribution']['status'] = 'disponible'
        source_revision(self.root, change_cards=alter)
        with self.assertRaisesRegex(ValueError, 'cannot claim ECG attribution'):
            self.derive()
        self.assert_no_destination()

    def test_existing_destination_and_escape_are_rejected(self):
        source_revision(self.root)
        before = {p: p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        for destination in ('artificial-original', '../escape', '/tmp/escape'):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                self.derive(destination)
        for path, content in before.items():
            self.assertEqual(path.read_bytes(), content)
        self.assert_no_destination()


if __name__ == '__main__':
    unittest.main()
