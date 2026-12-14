import unittest
import numpy as np
from src.metrics import image_metrics,confusion_matrix,class_iou
from src.parser import product_prior,edge_refine,visualize

class MetricsTests(unittest.TestCase):
    def test_perfect_and_ignore(self):
        gt=np.array([[0,1,1],[0,255,2]],np.uint8);p=gt.copy();p[1,1]=9
        m=image_metrics(gt,p)
        self.assertAlmostEqual(m['fg_iou'],1);self.assertAlmostEqual(m['dice'],1)
        self.assertEqual(confusion_matrix(gt,p).sum(),5)
    def test_wrong_class_not_perfect_semantic(self):
        gt=np.ones((8,8),np.uint8);pred=np.full((8,8),2,np.uint8)
        self.assertEqual(image_metrics(gt,pred)['fg_iou'],1)
        self.assertEqual(class_iou(confusion_matrix(gt,pred))[1],0)
    def test_prior_preserves_background_and_mass(self):
        p=np.ones((10,8,8),np.float32)/10;q=product_prior(p,'top')
        np.testing.assert_allclose(q.sum(0),1,atol=1e-6);np.testing.assert_allclose(q[0],p[0])
        self.assertTrue(np.all(q[1]>p[1]))
    def test_high_confidence_held_fixed(self):
        p=np.zeros((10,8,8),np.float32);p[1]=1
        q=edge_refine(p,np.zeros((8,8,3),np.uint8));np.testing.assert_allclose(q,p)
    def test_display_preserves_prediction_and_source(self):
        rgb=np.full((100,80,3),120,np.uint8);mask=np.zeros((100,80),np.uint8);mask[15:80,20:60]=4
        original_rgb=rgb.copy();original_mask=mask.copy();display=visualize(rgb,mask)
        self.assertEqual(display.shape,rgb.shape);self.assertTrue(np.any(display!=rgb))
        np.testing.assert_array_equal(rgb,original_rgb);np.testing.assert_array_equal(mask,original_mask)
if __name__=='__main__':unittest.main()
