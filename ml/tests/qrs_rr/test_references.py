"""Regresiones de software #121 con datos inventados, nunca ECG real.

Los arrays y bytes se construyen en memoria o directorios temporales de prueba.
Los métodos XQRS de arrays artificiales no son pilotos ni intentos científicos.
"""
from __future__ import annotations
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ml/src/rhythm"))

from contextlib import ExitStack
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch
import numpy as np
from qrs_rr import references as candidate
from qrs_rr import references as adapter
EOF = b'\x00\x00'

def decoder_word(code, data=0):
    return struct.pack('<H', code << 10 | data)

def decoder_signed_extra(code, value, author):
    if author == 'C':
        return decoder_word(code, value & 1023)
    field = {60: 'num', 61: 'subtype'}[code]
    emitted = candidate.annotation.field2bytes(field, value, {})
    return bytes((int(value) & 255 for value in emitted))

def decoder_aux(value):
    payload = value.encode('latin-1') if isinstance(value, str) else value
    return decoder_word(63, len(payload)) + payload + (b'\x00' if len(payload) % 2 else b'')

def decoder_note(value):
    return decoder_word(22) + decoder_aux(value)

def decoder_skip(delta):
    encoded = delta & 4294967295
    return decoder_word(59) + struct.pack('<H', encoded >> 16) + struct.pack('<H', encoded & 65535)

def decoder_official(payload):
    return candidate.annotation.proc_ann_bytes(np.frombuffer(payload, dtype=np.uint8).reshape(-1, 2), None)

def decoder_row(**changes):
    value = {'record_id': '100', 'split': 'train', 'window_id': 'fabricated/100/0', 'start_sample': 0, 'end_sample': 3600, 'fs_hz': 360, 'clock_id': 'mitbih_original/1.0.0/100/epoch_0'}
    value.update(changes)
    return value

class CandidateAnnotationBytesTests(unittest.TestCase):

    def setUp(self):
        guards = ExitStack()
        self.addCleanup(guards.close)
        for target in ('builtins.open', 'io.open', 'os.open', 'numpy.load', 'wfdb.rdann', 'wfdb.rdheader', 'wfdb.rdrecord', 'wfdb.rdsamp', 'wfdb.io.annotation.interpret_defintion_annotations'):
            guards.enter_context(patch(target, side_effect=AssertionError('Solo bytes ficticios')))

    def decode(self, payload):
        return candidate.decode_reference_bytes(payload, 'fabricated_record')

    def test_all_signed_values_and_both_official_author_encodings(self):
        for code in (60, 61):
            for value in range(-128, 128):
                for author in ('C', 'Python'):
                    with self.subTest(code=code, value=value, author=author):
                        payload = decoder_word(1) + decoder_signed_extra(code, value, author) + decoder_word(5, 360) + EOF
                        decoded = self.decode(payload)
                        fields = decoder_official(payload)
                        self.assertEqual(decoded['samples'], [0, 360])
                        self.assertEqual(decoded['symbols'], ['N', 'V'])
                        self.assertEqual(fields[0], [0, 360])
                        self.assertEqual(fields[1], [1, 5])
                        actual = fields[4] if code == 60 else fields[2]
                        self.assertEqual(actual, [value, value if code == 60 else 0])

    def test_all_ten_bit_extra_words_keep_only_two_supported_signed_encodings(self):
        accepted = rejected = 0
        for code in (60, 61):
            for data in range(1024):
                with self.subTest(code=code, data=data):
                    payload = decoder_word(1) + decoder_word(code, data) + decoder_word(1, 360) + EOF
                    allowed = data in set(range(256)) | set(range(896, 1024))
                    if allowed:
                        self.assertEqual(self.decode(payload)['samples'], [0, 360])
                        accepted += 1
                    else:
                        with self.assertRaisesRegex(ValueError, 'Framing'):
                            self.decode(payload)
                        rejected += 1
        self.assertEqual((accepted, rejected), (768, 1280))

    def test_signed_extension_and_zero_extension_have_identical_events(self):
        for code in (60, 61):
            for value in (-128, -1, 0, 127):
                with self.subTest(code=code, value=value):
                    c_payload = decoder_word(1) + decoder_signed_extra(code, value, 'C') + EOF
                    python_payload = decoder_word(1) + decoder_signed_extra(code, value, 'Python') + EOF
                    self.assertEqual(self.decode(c_payload), self.decode(python_payload))
                    self.assertEqual(self.decode(c_payload)['samples'], [0])
                    self.assertEqual(self.decode(c_payload)['symbols'], ['N'])

    def test_num_persists_and_sub_resets_without_changing_samples_or_symbols(self):
        payload = decoder_word(1) + decoder_signed_extra(60, -128, 'C') + decoder_signed_extra(61, -1, 'C') + decoder_word(5, 360) + decoder_word(1, 360) + decoder_signed_extra(60, 127, 'Python') + decoder_signed_extra(61, -128, 'Python') + decoder_word(1, 360) + EOF
        samples, codes, subtype, _, numbers, _ = decoder_official(payload)
        self.assertEqual(samples, [0, 360, 720, 1080])
        self.assertEqual(codes, [1, 5, 1, 1])
        self.assertEqual(subtype, [-1, 0, -128, 0])
        self.assertEqual(numbers, [-128, -128, 127, 127])
        self.assertEqual(self.decode(payload)['samples'], samples)
        self.assertEqual(self.decode(payload)['symbols'], ['N', 'V', 'N', 'N'])

    def test_duplicate_signed_fields_still_reject_both_encodings(self):
        for code in (60, 61):
            for first, second in (('C', 'Python'), ('Python', 'C'), ('C', 'C')):
                with self.subTest(code=code, first=first, second=second), self.assertRaisesRegex(ValueError, 'Framing'):
                    self.decode(decoder_word(1) + decoder_signed_extra(code, -1, first) + decoder_signed_extra(code, -128, second) + EOF)

    def test_unsigned_channel_and_aux_do_not_inherit_signed_extension(self):
        for code in (62, 63):
            for data in (256, 512, 768, 896, 1023):
                with self.subTest(code=code, data=data), self.assertRaisesRegex(ValueError, 'Framing'):
                    self.decode(decoder_word(1) + decoder_word(code, data) + EOF)

    def test_channel_and_aux_semantics_and_payload_words_are_preserved(self):
        payload = decoder_word(1) + decoder_signed_extra(61, -1, 'C') + decoder_word(62, 255) + decoder_aux(b'\x00\x00\xff\xffx') + decoder_word(5, 360) + EOF
        fields = decoder_official(payload)
        self.assertEqual(fields[3], [255, 255])
        self.assertEqual(fields[5], ['\x00\x00ÿÿx', ''])
        self.assertEqual(self.decode(payload)['samples'], [0, 360])
        self.assertEqual(self.decode(payload)['symbols'], ['N', 'V'])

    def test_skip_payload_is_temporal_but_signed_extra_payload_is_not(self):
        payload = decoder_word(1) + decoder_signed_extra(60, -128, 'C') + decoder_skip(70000) + decoder_word(5, 5) + decoder_signed_extra(61, -1, 'C') + EOF
        self.assertEqual(self.decode(payload)['samples'], [0, 70005])
        self.assertEqual(self.decode(decoder_skip(2000) + decoder_skip(3000) + decoder_word(1) + EOF)['samples'], [5000])

    def test_negative_skip_and_declared_valid_clock_keep_standard_zero_origin(self):
        payload = decoder_note('## time resolution: 360') + decoder_skip(-1) + decoder_word(0, 1) + decoder_word(1) + EOF
        self.assertEqual(self.decode(payload)['samples'], [0])
        self.assertEqual(self.decode(payload)['symbols'], ['N'])
        self.assertEqual(self.decode(payload)['sample_origin'], 0)

    def test_empty_eof_and_sample_zero_first_beat_remain_distinct(self):
        self.assertEqual(self.decode(EOF)['samples'], [])
        self.assertEqual(self.decode(decoder_word(1) + EOF)['samples'], [0])
        self.assertEqual(self.decode(decoder_word(1) + EOF)['symbols'], ['N'])

    def test_malformed_shapes_and_missing_or_interior_eof_still_reject(self):
        for payload in (None, '\x00\x00', bytearray(EOF), b'', b'\x00', decoder_word(1), decoder_word(1) + b'\x00', EOF + decoder_word(1) + EOF, decoder_word(1) + EOF + decoder_word(1, 360) + EOF):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.decode(payload)

    def test_orphan_extra_fields_and_duplicate_aux_still_reject(self):
        for payload in (decoder_word(60, 1) + decoder_word(1) + EOF, decoder_word(61, 1023) + decoder_word(1) + EOF, decoder_word(62, 1) + decoder_word(1) + EOF, decoder_word(63) + decoder_word(1) + EOF, decoder_word(1) + decoder_aux('one') + decoder_aux('two') + EOF):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'Framing'):
                self.decode(payload)

    def test_skip_truncation_or_nonzero_indicator_payload_still_reject(self):
        for payload in (decoder_word(59) + EOF, decoder_word(59) + decoder_word(0, 1) + EOF, decoder_skip(70000) + EOF, decoder_word(59, 1) + decoder_word(0, 1) + decoder_word(0, 1) + decoder_word(1) + EOF):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'Framing'):
                self.decode(payload)

    def test_aux_truncation_and_nonzero_padding_still_reject(self):
        for payload in (decoder_word(1) + decoder_word(63, 100) + EOF, decoder_word(1) + decoder_word(63, 2) + EOF, decoder_word(1) + decoder_word(63, 1) + b'xZ' + EOF):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, 'Framing'):
                self.decode(payload)

    def test_unknown_metadata_and_custom_mapping_still_reject(self):
        for text in ('## invented unknown metadata', '##', '## time resolution: bad', '## time resolution: 360 trailing', '## annotation type definitions', '1 X Redefined normal', '## end of definitions'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.decode(decoder_note(text) + decoder_word(1) + decoder_signed_extra(61, -1, 'C') + EOF)

    def test_wrong_or_duplicate_declared_clock_still_rejects(self):
        for text in ('## time resolution: 250', '## time resolution: 360.0001'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, '360'):
                self.decode(decoder_note(text) + decoder_word(1) + decoder_signed_extra(61, -1, 'C') + EOF)
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            self.decode(decoder_note('## time resolution: 360') * 2 + decoder_word(1) + EOF)

    def test_unknown_numeric_codes_are_never_invented_as_normal_beats(self):
        for code in (15, 17, 42, 58):
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, 'desconocido'):
                self.decode(decoder_word(1) + decoder_signed_extra(60, -1, 'C') + decoder_word(code, 360) + EOF)

    def test_previously_accepted_fixtures_match_independent_wfdb_parser(self):
        fixtures = (EOF, decoder_word(1) + EOF, decoder_word(28) + decoder_word(1, 360) + decoder_word(5, 500) + EOF, decoder_note('plain comment') + decoder_word(1) + decoder_word(31, 100) + EOF, decoder_word(28) * 5 + decoder_note('## time resolution: 360.0') + decoder_word(1, 360) + EOF, decoder_word(1) + decoder_word(60, 2) + decoder_word(61, 255) + decoder_word(62, 1) + decoder_aux(b'\x00\x00\xff\xffx') + decoder_skip(70000) + decoder_word(1, 5) + EOF, decoder_skip(2000) + decoder_skip(3000) + decoder_word(1) + EOF)
        for payload in fixtures:
            fields = decoder_official(payload)
            samples, codes, subtypes, channels, numbers, auxiliary = fields
            definitions, remove = candidate.annotation.get_special_inds(np.asarray(samples, dtype=np.int64), np.asarray(codes, dtype=np.int64), auxiliary)
            samples, codes, *_ = candidate.annotation.rm_empty_indices(remove, *fields)
            mapping = {int(decoder_row.label_store): decoder_row.symbol for decoder_row in candidate.annotation.ann_label_table.itertuples()}
            with self.subTest(length=len(payload)):
                result = self.decode(payload)
                self.assertEqual(result['samples'], samples)
                self.assertEqual(result['symbols'], [mapping[code] for code in codes])

    def test_parser_shape_and_technical_index_errors_keep_normalization(self):
        with patch.object(candidate.annotation, 'proc_ann_bytes', return_value=([], [])), self.assertRaisesRegex(ValueError, 'desalineados'):
            self.decode(decoder_word(1) + EOF)
        for error in (IndexError('fixture'), TypeError('fixture'), OverflowError('fixture')):
            with self.subTest(error=type(error).__name__), patch.object(candidate.annotation, 'proc_ann_bytes', side_effect=error), self.assertRaisesRegex(ValueError, 'Framing'):
                self.decode(decoder_word(1) + EOF)

    def test_version_and_record_identity_guards_remain_explicit(self):
        with patch.object(candidate.wfdb, '__version__', '4.3.2'), self.assertRaisesRegex(ValueError, '4.3.1'):
            self.decode(decoder_word(1) + EOF)
        for rid in (None, '', ' ', ' outer ', 1):
            with self.subTest(rid=rid), self.assertRaisesRegex(ValueError, 'record_id'):
                candidate.decode_reference_bytes(decoder_word(1) + EOF, rid)

    def test_corrected_loader_preserves_typed_reference_na(self):
        for payload in (b'truncated', decoder_word(1) + decoder_word(42, 360) + EOF, decoder_note('## unknown fixture metadata') + decoder_word(1) + EOF):
            with self.subTest(payload=payload):
                reader = Mock(read_bytes=Mock(return_value=payload))
                with self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
                    adapter.DevelopmentReferenceLoader(reader)(decoder_row())
                self.assertEqual(caught.exception.reason, 'decoder_reference_format')

    def test_corrected_loader_keeps_clock_identity_failure_outside_na(self):
        payload = decoder_note('## time resolution: 250') + decoder_word(1) + decoder_signed_extra(61, -1, 'C') + EOF
        reader = Mock(read_bytes=Mock(return_value=payload))
        with self.assertRaises(ValueError) as caught:
            adapter.DevelopmentReferenceLoader(reader)(decoder_row())
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
        self.assertIn('360', str(caught.exception))
        with self.assertRaises(ValueError) as identity:
            adapter.DevelopmentReferenceLoader(reader)(decoder_row(clock_id='wrong_clock'))
        self.assertNotIsInstance(identity.exception, adapter.ReferenceNotEvaluable)

    def test_corrected_loader_keeps_technical_reader_failure_outside_na(self):
        for error in (OSError('fixture'), PermissionError('fixture'), ValueError('fixture SHA mismatch')):
            reader = Mock(read_bytes=Mock(side_effect=error))
            with self.subTest(error=type(error).__name__), self.assertRaises(type(error)) as caught:
                adapter.DevelopmentReferenceLoader(reader)(decoder_row())
            self.assertIs(caught.exception, error)
            self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)

    def test_unknown_symbols_and_duplicate_reference_beats_remain_typed_na(self):
        for symbols, samples, reason in ((['UNKNOWN'], [360], 'unknown_reference_symbol'), (['N', 'N'], [360, 360], 'duplicate_reference_beats')):
            raw = {'record_id': '100', 'sample_origin': 0, 'samples': samples, 'symbols': symbols}
            with self.subTest(reason=reason), self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
                adapter.prepare_reference_window(raw, decoder_row())
            self.assertEqual(caught.exception.reason, reason)

from contextlib import ExitStack
from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from qrs_rr import references as adapter
from qrs_rr.history import QRSDevelopmentReader, ANNOTATIONS
EOF = b'\x00\x00'

def adapter_word(code, delta=0):
    return struct.pack('<H', code << 10 | delta)

def adapter_note(text):
    payload = text.encode('latin-1')
    return adapter_word(22) + adapter_word(63, len(payload)) + payload + (b'\x00' if len(payload) % 2 else b'')

def adapter_row(**changes):
    result = {'record_id': '100', 'split': 'train', 'window_id': 'fabricated/train/100/0', 'start_sample': 0, 'end_sample': 3600, 'fs_hz': 360, 'clock_id': 'mitbih_original/1.0.0/100/epoch_0'}
    result.update(changes)
    return result

def adapter_raw(**changes):
    result = {'samples': [0, 360, 720, 1080], 'symbols': ['N'] * 4, 'record_id': '100', 'sample_origin': 0}
    result.update(changes)
    return result

def adapter_fabricated_reader(directory, payload, *, expected_payload=None):
    relative = f'{ANNOTATIONS}/100.atr'
    path = Path(directory) / relative
    path.parent.mkdir(parents=True)
    path.write_bytes(payload)
    descriptor = {'record_id': '100', 'split': 'train', 'kind': 'beat_reference', 'samples': 7200, 'sha256': hashlib.sha256(payload if expected_payload is None else expected_payload).hexdigest()}
    return QRSDevelopmentReader(directory, {relative: descriptor})

class ReferenceAdapterTests(unittest.TestCase):

    def setUp(self):
        guards = ExitStack()
        self.addCleanup(guards.close)
        for target in ('wfdb.rdann', 'wfdb.rdrecord', 'wfdb.rdsamp', 'wfdb.rdheader', 'wfdb.processing.XQRS.detect', 'numpy.load'):
            guards.enter_context(patch(target, side_effect=AssertionError('Solo referencias ficticias')))

    def test_real_authorizing_reader_decodes_only_fabricated_temporary_bytes(self):
        payload = b''.join((adapter_word(1, delta) for delta in (0, 360, 360, 360))) + EOF
        with tempfile.TemporaryDirectory() as directory:
            reader = adapter_fabricated_reader(directory, payload)
            decoded = adapter.DevelopmentReferenceLoader(reader)(adapter_row())
        self.assertEqual(decoded, adapter_raw())

    def test_authorization_io_and_hash_errors_propagate_unchanged_before_decode(self):
        for error in (PermissionError('fixture denial'), OSError('fixture I/O'), ValueError('fixture integrity')):
            with self.subTest(error=type(error).__name__), patch.object(candidate, 'decode_reference_bytes') as decode:
                reader = Mock()
                reader.read_bytes.side_effect = error
                with self.assertRaises(type(error)) as caught:
                    adapter.DevelopmentReferenceLoader(reader)(adapter_row())
                self.assertIs(caught.exception, error)
                decode.assert_not_called()
                reader.read_bytes.assert_called_once_with(f'{ANNOTATIONS}/100.atr', split='train', kind='beat_reference')

    def test_real_authorizing_reader_sha_mismatch_is_technical(self):
        with tempfile.TemporaryDirectory() as directory:
            reader = adapter_fabricated_reader(directory, adapter_word(1) + EOF, expected_payload=b'different fixture')
            with self.assertRaises(ValueError) as caught:
                adapter.DevelopmentReferenceLoader(reader)(adapter_row())
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)

    def test_permitted_unreadable_format_and_unknown_codes_are_explicit_na(self):
        payloads = (b'truncated', adapter_word(1) + adapter_word(42, 360) + EOF, adapter_note('## annotation type definitions') + adapter_word(1) + EOF, adapter_note('## unknown fabricated metadata') + adapter_word(1) + EOF)
        for payload in payloads:
            with self.subTest(payload=payload):
                reader = Mock()
                reader.read_bytes.return_value = payload
                with self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
                    adapter.DevelopmentReferenceLoader(reader)(adapter_row())
                self.assertEqual(caught.exception.reason, 'decoder_reference_format')
                self.assertIsInstance(caught.exception.__cause__, ValueError)

    def test_declared_other_or_duplicate_clock_remains_technical_before_decoder(self):
        payloads = (adapter_note('## time resolution: 250') + adapter_word(1) + EOF, adapter_note('## time resolution: 360') * 2 + adapter_word(1) + EOF)
        for payload in payloads:
            with self.subTest(payload=payload), patch.object(candidate, 'decode_reference_bytes') as decode:
                reader = Mock()
                reader.read_bytes.return_value = payload
                with self.assertRaises(ValueError) as caught:
                    adapter.DevelopmentReferenceLoader(reader)(adapter_row())
                self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
                decode.assert_not_called()

    def test_matching_declared_clock_is_accepted_without_header_reads(self):
        reader = Mock()
        reader.read_bytes.return_value = adapter_note('## time resolution: 360.0') + adapter_word(1) + EOF
        self.assertEqual(adapter.DevelopmentReferenceLoader(reader)(adapter_row())['samples'], [0])

    def test_bad_version_or_mapping_is_technical_before_reader_and_decoder(self):
        reader = Mock()
        with patch.object(candidate.wfdb, '__version__', '4.3.2'), patch.object(candidate, 'decode_reference_bytes') as decode, self.assertRaises(ValueError) as caught:
            adapter.DevelopmentReferenceLoader(reader)(adapter_row())
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
        reader.read_bytes.assert_not_called()
        decode.assert_not_called()
        with patch.object(adapter.evaluation, 'validate_reference_mapping', side_effect=ValueError('fixture table')), self.assertRaises(ValueError) as caught:
            adapter.DevelopmentReferenceLoader(reader)(adapter_row())
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
        reader.read_bytes.assert_not_called()

    def test_invalid_record_partition_or_clock_is_technical_before_io(self):
        changes = ({'record_id': ' 100'}, {'record_id': 100}, {'record_id': '200'}, {'split': 'test'}, {'split': 'validation'}, {'fs_hz': 250}, {'fs_hz': True}, {'clock_id': 'other'}, {'end_sample': 3599})
        for change in changes:
            with self.subTest(change=change):
                reader = Mock()
                with self.assertRaises((ValueError, PermissionError, TypeError)) as caught:
                    adapter.DevelopmentReferenceLoader(reader)(adapter_row(**change))
                self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
                reader.read_bytes.assert_not_called()

    def test_reader_contract_type_and_unexpected_decoder_errors_are_technical(self):
        reader = Mock()
        reader.read_bytes.return_value = bytearray(EOF)
        with self.assertRaises(TypeError):
            adapter.DevelopmentReferenceLoader(reader)(adapter_row())
        reader.read_bytes.return_value = EOF
        error = RuntimeError('fixture implementation error')
        with patch.object(candidate, 'decode_reference_bytes', side_effect=error), self.assertRaises(RuntimeError) as caught:
            adapter.DevelopmentReferenceLoader(reader)(adapter_row())
        self.assertIs(caught.exception, error)

    def test_bounded_cache_keeps_returned_data_independent_and_rechecks_identity(self):
        reader = Mock()
        reader.read_bytes.return_value = adapter_word(1) + EOF
        loader = adapter.DevelopmentReferenceLoader(reader)
        first = loader(adapter_row())
        first['samples'].append(999)
        self.assertEqual(loader(adapter_row())['samples'], [0])
        reader.read_bytes.assert_called_once()
        with self.assertRaises(ValueError):
            loader(adapter_row(clock_id='other'))
        loader(adapter_row(record_id='201', clock_id='mitbih_original/1.0.0/201/epoch_0'))
        loader(adapter_row())
        self.assertEqual(reader.read_bytes.call_count, 3)

    def test_preparation_preserves_boundaries_nonbeats_and_input(self):
        reference = adapter_raw(samples=[0, 0, 360, 3599, 3600], symbols=['+', 'N', 'N', 'Q', 'N'])
        before = deepcopy(reference)
        filtered = adapter.prepare_reference_window(reference, adapter_row())
        self.assertEqual(filtered['peaks'], [0, 360, 3599])
        self.assertEqual(filtered['excluded_nonbeat_by_symbol'], {'+': 1})
        self.assertEqual(filtered['outside_window_count'], 1)
        self.assertEqual(reference, before)

    def test_unknown_reference_symbol_is_na_and_retains_original_annotation_evidence(self):
        reference = adapter_raw(samples=[0, 360, 3600], symbols=['N', 'NEW', 'OUTSIDE'])
        with self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
            adapter.prepare_reference_window(reference, adapter_row())
        self.assertEqual(caught.exception.reason, 'unknown_reference_symbol')
        self.assertEqual(caught.exception.unknown_annotations, [{'index': 1, 'sample': 360, 'symbol': 'NEW'}])
        self.assertIsInstance(caught.exception.__cause__, adapter.evaluation.UnknownReferenceSymbol)

    def test_duplicate_included_beats_are_na_without_deduplication(self):
        reference = adapter_raw(samples=[0, 0], symbols=['N', 'Q'])
        with self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
            adapter.prepare_reference_window(reference, adapter_row())
        self.assertEqual(caught.exception.reason, 'duplicate_reference_beats')
        self.assertEqual(reference['samples'], [0, 0])
        self.assertEqual(adapter.prepare_reference_window(adapter_raw(samples=[0, 0], symbols=['N', '+']), adapter_row())['peaks'], [0])

    def test_reference_identity_types_order_and_clock_errors_are_technical(self):
        cases = (adapter_raw(record_id='101'), adapter_raw(sample_origin=-1), adapter_raw(sample_origin=True), adapter_raw(fs_hz=250), adapter_raw(clock_id='other'), adapter_raw(samples=[True], symbols=['N']), adapter_raw(samples=[360, 0], symbols=['N', 'N']), adapter_raw(samples=[-1], symbols=['N']), adapter_raw(samples=[0], symbols=[]), adapter_raw(symbols=['N', 'N', 'N', 1]))
        for reference in cases:
            with self.subTest(reference=reference), self.assertRaises((TypeError, ValueError)) as caught:
                adapter.prepare_reference_window(reference, adapter_row())
            self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)

    def test_unexpected_filter_value_error_propagates_unchanged(self):
        error = ValueError('fixture implementation failure')
        with patch.object(adapter.evaluation, 'filter_reference_annotations', side_effect=error), self.assertRaises(ValueError) as caught:
            adapter.prepare_reference_window(adapter_raw(), adapter_row())
        self.assertIs(caught.exception, error)
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)

    def test_exception_retains_copied_unknown_evidence(self):
        evidence = [{'index': 1, 'sample': 360, 'symbol': 'NEW'}]
        error = adapter.ReferenceNotEvaluable('unknown_reference_symbol', unknown_annotations=evidence)
        evidence[0]['symbol'] = 'CHANGED'
        self.assertEqual(error.unknown_annotations[0]['symbol'], 'NEW')

from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import Mock, patch
from qrs_rr import references as historical
from qrs_rr import references as adapter
EOF = b'\x00\x00'

def restricted_word(code, delta=0):
    return struct.pack('<H', code << 10 | delta)

def restricted_note(text):
    payload = text.encode('latin-1')
    return restricted_word(22) + restricted_word(63, len(payload)) + payload + (b'\x00' if len(payload) % 2 else b'')

def restricted_row(**changes):
    value = {'record_id': '208', 'split': 'train', 'window_id': 'fixture/train/208/0', 'start_sample': 0, 'end_sample': 3600, 'fs_hz': 360, 'clock_id': 'mitbih_original/1.0.0/208/epoch_0'}
    value.update(changes)
    return value

def restricted_reference(**changes):
    value = {'samples': [0, 360, 720, 1080], 'symbols': ['N'] * 4, 'record_id': '208', 'sample_origin': 0}
    value.update(changes)
    return value

class CandidateReferenceAdapterTests(unittest.TestCase):

    def setUp(self):
        guards = ExitStack()
        self.addCleanup(guards.close)
        for target in ('wfdb.rdann', 'wfdb.rdrecord', 'wfdb.rdsamp', 'wfdb.rdheader', 'numpy.load'):
            guards.enter_context(patch(target, side_effect=AssertionError('Solo bytes ficticios')))

    def test_corrected_loader_and_restricted_loader_share_one_active_implementation(self):
        self.assertIs(adapter.CandidateDevelopmentReferenceLoader.__call__, adapter.DevelopmentReferenceLoader.__call__)
        self.assertIsNone(adapter.DevelopmentReferenceLoader.allowed_records)
        self.assertEqual(adapter.CandidateDevelopmentReferenceLoader.allowed_records, adapter.AUTHORIZED_REFERENCE_RECORDS)

    def test_only_three_exact_record_partition_pairs_are_allowed(self):
        expected = {('train', '208'), ('train', '210'), ('validation', '203')}
        self.assertEqual(adapter.AUTHORIZED_REFERENCE_RECORDS, expected)
        for split, rid in sorted(expected):
            with self.subTest(split=split, record=rid):
                reader = Mock()
                reader.read_bytes.return_value = restricted_word(1) + EOF
                value = adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row(split=split, record_id=rid, clock_id=f'mitbih_original/1.0.0/{rid}/epoch_0'))
                self.assertEqual(value['record_id'], rid)
                reader.read_bytes.assert_called_once_with(f'ml/data/raw/mitbih_original/1.0.0/{rid}.atr', split=split, kind='beat_reference')

    def test_non_allowlisted_development_and_test_are_denied_before_any_reader_call(self):
        changes = ({'record_id': '100', 'clock_id': 'mitbih_original/1.0.0/100/epoch_0'}, {'record_id': '217', 'split': 'validation', 'clock_id': 'mitbih_original/1.0.0/217/epoch_0'}, {'record_id': '203', 'clock_id': 'mitbih_original/1.0.0/203/epoch_0'}, {'split': 'test'})
        for change in changes:
            with self.subTest(change=change):
                reader = Mock()
                with self.assertRaises(PermissionError), patch.object(candidate, 'decode_reference_bytes') as decode:
                    adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row(**change))
                reader.read_bytes.assert_not_called()
                decode.assert_not_called()

    def test_num_sub_negative_byte_signed_and_zero_extension_are_accepted(self):
        for code in (60, 61):
            for low in (128, 255):
                for extension in (0, 3):
                    with self.subTest(code=code, low=low, extension=extension):
                        reader = Mock()
                        reader.read_bytes.return_value = restricted_word(1) + restricted_word(code, extension << 8 | low) + restricted_word(1, 360) + EOF
                        value = adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
                        self.assertEqual(value['samples'], [0, 360])
                        self.assertEqual(value['symbols'], ['N', 'N'])

    def test_empty_eof_is_valid_without_inventing_a_beat(self):
        reader = Mock()
        reader.read_bytes.return_value = EOF
        value = adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
        self.assertEqual(value['samples'], [])
        self.assertEqual(adapter.prepare_reference_window(value, restricted_row())['peaks'], [])

    def test_bad_framing_unknown_codes_and_custom_mapping_remain_typed_na(self):
        payloads = (b'truncated', restricted_word(1) + restricted_word(60, 255) * 2 + EOF, restricted_word(1) + restricted_word(61, 384) + EOF, restricted_word(1) + restricted_word(60, 769) + EOF, restricted_word(1) + restricted_word(42, 360) + EOF, restricted_note('## annotation type definitions') + restricted_word(1) + EOF, restricted_note('## unknown fabricated metadata') + restricted_word(1) + EOF)
        for payload in payloads:
            with self.subTest(payload=payload):
                reader = Mock()
                reader.read_bytes.return_value = payload
                with self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
                    adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
                self.assertEqual(caught.exception.reason, 'decoder_reference_format')
                self.assertIsInstance(caught.exception.__cause__, ValueError)

    def test_reader_permission_io_and_sha_errors_propagate_outside_na(self):
        for error in (PermissionError('fixture permission'), OSError('fixture I/O'), ValueError('fixture SHA mismatch')):
            with self.subTest(error=type(error).__name__):
                reader = Mock()
                reader.read_bytes.side_effect = error
                with patch.object(candidate, 'decode_reference_bytes') as decode, self.assertRaises(type(error)) as caught:
                    adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
                self.assertIs(caught.exception, error)
                self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
                decode.assert_not_called()

    def test_clock_other_or_duplicate_is_technical_even_with_signed_extra(self):
        for clock_notes in (restricted_note('## time resolution: 250'), restricted_note('## time resolution: 360') * 2):
            reader = Mock()
            reader.read_bytes.return_value = clock_notes + restricted_word(1) + restricted_word(61, 1023) + EOF
            with patch.object(candidate, 'decode_reference_bytes') as decode, self.assertRaises(ValueError) as caught:
                adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
            self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
            decode.assert_not_called()

    def test_matching_declared_clock_and_signed_extra_are_valid(self):
        reader = Mock()
        reader.read_bytes.return_value = restricted_note('## time resolution: 360.0') + restricted_word(1) + restricted_word(61, 1023) + EOF
        self.assertEqual(adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())['samples'], [0])

    def test_version_and_mapping_are_technical_before_reading_or_cache(self):
        reader = Mock()
        reader.read_bytes.return_value = restricted_word(1) + EOF
        loader = adapter.CandidateDevelopmentReferenceLoader(reader)
        with patch.object(candidate.wfdb, '__version__', '4.3.2'), self.assertRaises(ValueError) as caught:
            loader(restricted_row())
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
        reader.read_bytes.assert_not_called()
        loader(restricted_row())
        with patch.object(adapter.evaluation, 'validate_reference_mapping', side_effect=ValueError('fixture mapping')), self.assertRaises(ValueError) as caught:
            loader(restricted_row())
        self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
        reader.read_bytes.assert_called_once()

    def test_bad_row_clock_window_and_identity_are_rejected_before_io(self):
        for changes in ({'clock_id': 'other'}, {'fs_hz': 250}, {'fs_hz': True}, {'end_sample': 3599}, {'start_sample': -1}, {'record_id': ' 208'}, {'record_id': 208}):
            with self.subTest(changes=changes):
                reader = Mock()
                with self.assertRaises((TypeError, ValueError)) as caught:
                    adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row(**changes))
                self.assertNotIsInstance(caught.exception, adapter.ReferenceNotEvaluable)
                reader.read_bytes.assert_not_called()

    def test_reader_type_and_unexpected_decoder_failure_are_technical(self):
        reader = Mock()
        reader.read_bytes.return_value = bytearray(EOF)
        with self.assertRaises(TypeError):
            adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
        reader.read_bytes.return_value = EOF
        error = RuntimeError('fixture implementation failure')
        with patch.object(candidate, 'decode_reference_bytes', side_effect=error), self.assertRaises(RuntimeError) as caught:
            adapter.CandidateDevelopmentReferenceLoader(reader)(restricted_row())
        self.assertIs(caught.exception, error)

    def test_cache_is_bounded_defensive_and_does_not_keep_failed_decodes(self):
        reader = Mock()
        reader.read_bytes.return_value = restricted_word(1) + EOF
        loader = adapter.CandidateDevelopmentReferenceLoader(reader)
        result = loader(restricted_row())
        result['samples'].append(999)
        self.assertEqual(loader(restricted_row())['samples'], [0])
        reader.read_bytes.assert_called_once()
        reader.read_bytes.return_value = b'truncated'
        other = restricted_row(record_id='210', clock_id='mitbih_original/1.0.0/210/epoch_0')
        with self.assertRaises(adapter.ReferenceNotEvaluable):
            loader(other)
        self.assertEqual(loader(restricted_row())['samples'], [0])
        reader.read_bytes.return_value = restricted_word(1) + EOF
        loader(other)
        loader(restricted_row())
        self.assertEqual(reader.read_bytes.call_count, 4)

    def test_frozen_window_filter_preserves_mapping_half_open_boundary_and_input(self):
        raw = restricted_reference(samples=[0, 0, 360, 3599, 3600], symbols=['+', 'N', 'V', 'Q', 'N'])
        before = deepcopy(raw)
        value = adapter.prepare_reference_window(raw, restricted_row())
        self.assertEqual(value['peaks'], [0, 360, 3599])
        self.assertEqual(value['excluded_nonbeat_by_symbol'], {'+': 1})
        self.assertEqual(value['outside_window_count'], 1)
        self.assertEqual(raw, before)

    def test_unknown_symbol_and_duplicate_reference_beats_keep_typed_na(self):
        for raw, reason in ((restricted_reference(samples=[0, 360], symbols=['N', 'NEW']), 'unknown_reference_symbol'), (restricted_reference(samples=[0, 0], symbols=['N', 'Q']), 'duplicate_reference_beats')):
            with self.subTest(reason=reason), self.assertRaises(adapter.ReferenceNotEvaluable) as caught:
                adapter.prepare_reference_window(raw, restricted_row())
            self.assertEqual(caught.exception.reason, reason)
