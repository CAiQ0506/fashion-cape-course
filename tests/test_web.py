import io
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi import HTTPException,UploadFile
from PIL import Image

import app as server


class FakeParser:
    def predict(self, rgb, multiview=True):
        probabilities=np.zeros((10,8,8),dtype=np.float32)
        probabilities[1]=1
        return probabilities,probabilities,{'base_ms':1,'multiview_ms':2}


class WebTests(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        root=Path(self.directory.name)
        output=root/'results/interactive';output.mkdir(parents=True)
        examples=root/'results/demo_examples';examples.mkdir()
        for name,value in [('ROOT',root),('OUT',output),('EXAMPLES',examples),('_parser',None)]:
            replacement=patch.object(server,name,value)
            replacement.start();self.addCleanup(replacement.stop)

    def image(self):
        stream=io.BytesIO()
        Image.new('RGB',(32,32),(120,100,80)).save(stream,format='PNG')
        return stream.getvalue()

    def test_clean_checkout_serves_without_saved_assets(self):
        self.assertTrue(server.home().path.is_file())
        self.assertEqual(server.examples(),[])
        with self.assertRaises(HTTPException) as missing:
            server.example(1)
        self.assertEqual(missing.exception.status_code,404)
        result=server.research()
        self.assertEqual(result['benchmark'],[])
        self.assertEqual(result['dataset']['total_images'],0)
        self.assertEqual(result['paired_summary'],[])

    def test_missing_model_has_explicit_response(self):
        image=UploadFile(io.BytesIO(self.image()),filename='image.png')
        with self.assertRaises(HTTPException) as missing:
            asyncio.run(server.predict(image,category='',method='single'))
        self.assertEqual(missing.exception.status_code,503)
        self.assertIn('模型',missing.exception.detail)

    def test_uploaded_image_still_produces_all_view_assets(self):
        with patch.object(server,'_parser',FakeParser()):
            image=UploadFile(io.BytesIO(self.image()),filename='image.png')
            payload=asyncio.run(server.predict(image,category='',method='single'))
        self.assertEqual(payload['classes'][0]['name'],'top')
        self.assertEqual(payload['size'],[32,32])
        for name in ['input.jpg','detection_and_parsing.jpg','semantic_map.png','uncertainty_map.png','prediction.json']:
            self.assertEqual(len(list(server.OUT.rglob(name))),1,name)


if __name__=='__main__':
    unittest.main()
