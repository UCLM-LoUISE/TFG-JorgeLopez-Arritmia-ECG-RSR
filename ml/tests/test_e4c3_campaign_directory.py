"""Output-path regressions using a temporary repository and the real CLI guard.

Absolute paths are accepted inside the allowed tree. Relative paths retain
the CLI's process-CWD semantics; they are not implicitly relative to --root.
No archived campaign, signal, checkpoint or trained network is accessed.
"""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rhythm.e4c3_cli import campaign_directory


class CampaignDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.root = self.base / 'repository'
        self.root.mkdir()
        self.allowed = self.root / 'private/e4c3-mitbih-completo'

    def test_canonical_absolute_directory_is_valid(self):
        self.assertEqual(campaign_directory(self.root, self.allowed), self.allowed)
        self.assertTrue(self.allowed.is_dir())

    def test_nested_absolute_directory_is_valid(self):
        destination = self.allowed / 'closure/recalculation'
        self.assertEqual(campaign_directory(self.root, destination), destination)
        self.assertTrue(destination.is_dir())

    def test_relative_directory_uses_process_cwd(self):
        with patch('os.getcwd', return_value=str(self.root)):
            relative = Path('private/e4c3-mitbih-completo/from-repository')
            self.assertEqual(campaign_directory(self.root, relative), self.allowed / 'from-repository')
        other_cwd = self.base / 'tools'
        other_cwd.mkdir()
        with patch('os.getcwd', return_value=str(other_cwd)):
            relative = Path('../repository/private/e4c3-mitbih-completo/from-tools')
            self.assertEqual(campaign_directory(self.root, relative), self.allowed / 'from-tools')
        self.assertFalse((other_cwd / 'private').exists())

    def test_dotdot_escape_rejected_before_any_directory_is_created(self):
        destination = self.allowed / '../../outside-campaign'
        with self.assertRaisesRegex(ValueError, 'e4c3_private_directory_required'):
            campaign_directory(self.root, destination)
        self.assertFalse((self.root / 'outside-campaign').exists())
        self.assertFalse((self.root / 'private').exists())

    def test_shared_prefix_sibling_is_rejected(self):
        sibling = self.allowed.with_name(self.allowed.name + '-outside')
        with self.assertRaisesRegex(ValueError, 'e4c3_private_directory_required'):
            campaign_directory(self.root, sibling)
        self.assertFalse(sibling.exists())

    def test_destination_symlink_is_rejected(self):
        self.allowed.mkdir(parents=True)
        external = self.base / 'external'
        external.mkdir()
        destination = self.allowed / 'destination-link'
        destination.symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'e4c3_campaign_symlink'):
            campaign_directory(self.root, destination)
        self.assertTrue(destination.is_symlink())
        self.assertEqual(list(external.iterdir()), [])

    def test_intermediate_symlink_cannot_be_hidden_by_dotdot(self):
        real = self.allowed / 'real'
        real.mkdir(parents=True)
        link = self.allowed / 'intermediate-link'
        link.symlink_to(real, target_is_directory=True)
        candidates = (
            link / 'child',
            link / '../hidden',
            self.allowed / 'missing/../intermediate-link/../hidden-after-missing',
        )
        for destination in candidates:
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(ValueError, 'e4c3_campaign_symlink'):
                    campaign_directory(self.root, destination)
        self.assertFalse((real / 'child').exists())
        self.assertFalse((self.allowed / 'hidden').exists())
        self.assertFalse((self.allowed / 'hidden-after-missing').exists())
        self.assertFalse((self.allowed / 'missing').exists())

    def test_dangling_symlink_is_rejected_even_before_dotdot(self):
        self.allowed.mkdir(parents=True)
        link = self.allowed / 'dangling-link'
        link.symlink_to(self.allowed / 'nonexistent-target', target_is_directory=True)
        for destination in (link, link / 'child', link / '../hidden'):
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(ValueError, 'e4c3_campaign_symlink'):
                    campaign_directory(self.root, destination)
        self.assertTrue(link.is_symlink())
        self.assertFalse((self.allowed / 'nonexistent-target').exists())
        self.assertFalse((self.allowed / 'hidden').exists())

    def test_rejection_has_no_filesystem_side_effects(self):
        self.allowed.mkdir(parents=True)
        external = self.base / 'external'
        external.mkdir()
        marker = external / 'preserved.txt'
        marker.write_bytes(b'unchanged external evidence\n')
        link = self.allowed / 'link'
        link.symlink_to(external, target_is_directory=True)
        dangling = self.allowed / 'dangling'
        dangling.symlink_to(external / 'absent', target_is_directory=True)

        def snapshot():
            result = {}
            for path in self.base.rglob('*'):
                relative = str(path.relative_to(self.base))
                if path.is_symlink():
                    result[relative] = ('symlink', os.readlink(path))
                elif path.is_dir():
                    result[relative] = ('directory',)
                else:
                    result[relative] = ('file', path.read_bytes())
            return result

        before = snapshot()
        candidates = (
            self.allowed / '../../outside-campaign',
            self.allowed.with_name(self.allowed.name + '-sibling') / 'new',
            link,
            link / 'new',
            link / '../hidden',
            self.allowed / 'absent/../link/../hidden',
            dangling,
            dangling / 'new',
            dangling / '../hidden',
        )
        for destination in candidates:
            with self.subTest(destination=destination):
                with patch.object(Path, 'mkdir') as mkdir:
                    with self.assertRaises(ValueError):
                        campaign_directory(self.root, destination)
                    mkdir.assert_not_called()
                self.assertEqual(snapshot(), before)
        self.assertEqual(marker.read_bytes(), b'unchanged external evidence\n')


if __name__ == '__main__':
    unittest.main()
