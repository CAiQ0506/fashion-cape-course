import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from scripts import acquire_data


class RestorationTests(unittest.TestCase):
    def test_restore_recorded_bytes_and_reject_changed_source(self):
        raw=b'archived original bytes'
        row={'path':'data/raw/tentree/sample.jpg','request_url':'https://example.test/image',
             'sha256':hashlib.sha256(raw).hexdigest()}
        with tempfile.TemporaryDirectory() as directory, patch.object(acquire_data,'ROOT',Path(directory)):
            with patch.object(acquire_data,'download',return_value=SimpleNamespace(content=raw)):
                self.assertEqual(acquire_data.restore_existing([row]),1)
                self.assertEqual((Path(directory)/row['path']).read_bytes(),raw)
            (Path(directory)/row['path']).unlink()
            with patch.object(acquire_data,'download',return_value=SimpleNamespace(content=b'changed')):
                with self.assertRaisesRegex(RuntimeError,'Source bytes changed'):
                    acquire_data.restore_existing([row])
            self.assertFalse((Path(directory)/row['path']).exists())

    def test_reject_corrupted_local_image_and_escaping_path(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(acquire_data,'ROOT',Path(directory)):
            p=Path(directory)/'data/raw/tentree/a.jpg';p.parent.mkdir(parents=True);p.write_bytes(b'corrupt')
            with self.assertRaisesRegex(RuntimeError,'SHA256'):
                acquire_data.restore_existing([{'path':'data/raw/tentree/a.jpg','sha256':'0'*64}],True)
            with self.assertRaises(ValueError):
                acquire_data.restore_existing([{'path':'outside.jpg','sha256':'0'*64}])


if __name__=='__main__':unittest.main()
