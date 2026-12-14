import json
from collections import defaultdict
from pathlib import Path
import cv2,numpy as np
from pycocotools import mask as mask_utils
from src.parser import ROOT,image_array

FASHIONPEDIA_TO_COMMON={0:1,1:1,2:1,3:1,4:1,5:1,6:2,7:2,8:3,9:1,10:4,14:5,19:9,23:7,24:6,25:8}
UNMAPPED_APPAREL={11,12,13,15,16,17,18,20,21,22,26}
class Benchmark:
    def __init__(self):
        self.data=json.loads((ROOT/'data/benchmark/instances_attributes_val2020.json').read_text(encoding='utf-8'))
        self.split=json.loads((ROOT/'data/manifests/benchmark_split.json').read_text(encoding='utf-8'))
        self.annotations=defaultdict(list)
        for a in self.data['annotations']:self.annotations[a['image_id']].append(a)
    def load(self,row):
        rgb=image_array(ROOT/row['path'])
        h,w=row['height'],row['width'];gt=np.zeros((h,w),np.uint8)
        ann=self.annotations[row['id']]
        # Ignore unsupported main apparel; garment parts inherit their parent's region.
        # Paint large supported regions before small ones to resolve genuine overlaps.
        for a in sorted(ann,key=lambda x:x['area'],reverse=True):
            cid=a['category_id']
            if cid not in FASHIONPEDIA_TO_COMMON and cid not in UNMAPPED_APPAREL:continue
            segmentation=a['segmentation']
            if isinstance(segmentation,list):rle=mask_utils.merge(mask_utils.frPyObjects(segmentation,h,w))
            elif isinstance(segmentation.get('counts'),list):rle=mask_utils.frPyObjects(segmentation,h,w)
            else:rle=segmentation
            binary=mask_utils.decode(rle).astype(bool)
            gt[binary]=FASHIONPEDIA_TO_COMMON.get(cid,255)
        gt=cv2.resize(gt,(rgb.shape[1],rgb.shape[0]),interpolation=cv2.INTER_NEAREST)
        return rgb,gt
