import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from scripts.download_dataset import extract_verified


class DatasetArchiveTests(unittest.TestCase):
    def make_archive(self, folder, path='data/raw/example.jpg'):
        content = b'original dataset bytes'
        record = {'path': path, 'bytes': len(content), 'sha256': hashlib.sha256(content).hexdigest()}
        archive = folder / 'bundle.zip'
        with ZipFile(archive, 'w') as output:
            output.writestr(path, content)
            output.writestr('bundle_manifest.json', json.dumps({'bundle': 'dataset', 'files': [record]}))
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        return archive, digest, content

    def test_restore_and_verify_existing_without_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive, digest, content = self.make_archive(root)
            destination = root / 'project'
            result = extract_verified(archive, destination, digest, 'dataset')
            self.assertEqual(result['restored'], 1)
            self.assertEqual((destination / 'data/raw/example.jpg').read_bytes(), content)
            self.assertEqual(extract_verified(archive, destination, digest, 'dataset')['restored'], 0)
            (destination / 'data/raw/example.jpg').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Existing file differs'):
                extract_verified(archive, destination, digest, 'dataset')
            self.assertEqual((destination / 'data/raw/example.jpg').read_bytes(), b'changed')

    def test_reject_corrupt_archive_before_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive, _, _ = self.make_archive(root)
            with self.assertRaisesRegex(ValueError, 'SHA256 mismatch'):
                extract_verified(archive, root / 'project', '0' * 64, 'dataset')
            self.assertFalse((root / 'project').exists())

    def test_reject_unsafe_paths_and_wrong_bundle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive, digest, _ = self.make_archive(root, '../escaped.jpg')
            with self.assertRaisesRegex(ValueError, 'Unsafe archive path'):
                extract_verified(archive, root / 'project', digest, 'dataset')
            self.assertFalse((root / 'escaped.jpg').exists())
            with self.assertRaisesRegex(ValueError, 'requested bundle'):
                extract_verified(archive, root / 'project', digest, 'predictions')


if __name__ == '__main__':
    unittest.main()
