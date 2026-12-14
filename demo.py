"""Input a fashion image; save garment boxes, semantic masks and overlays."""
from pathlib import Path
import argparse,json
import cv2,numpy as np
from PIL import Image
from src.parser import ROOT,FashionParser,CourseBaseline,image_array,resize_prob,edge_refine,product_prior,visualize,component_boxes,write_image,CLASS_NAMES,PALETTE

def run(input_path,output_dir,category=None,course=False,parser=None,method='single'):
    output_dir=Path(output_dir);output_dir.mkdir(parents=True,exist_ok=True)
    rgb=image_array(input_path,768);parser=parser or FashionParser()
    base,fused,timing=parser.predict(rgb,multiview=method=='cape')
    base=resize_prob(base,rgb.shape[:2]);fused=resize_prob(fused,rgb.shape[:2])
    p=ROOT/'configs/selected_parameters.json'
    params=json.loads(p.read_text())['selected'] if p.exists() else {'strength':.6,'sigma':.1,'threshold':.85,'iterations':1}
    refined=edge_refine(fused,rgb,**params) if method=='cape' else base
    if category:refined=product_prior(refined,category)
    mask=refined.argmax(0).astype(np.uint8);boxes=component_boxes(mask)
    write_image(output_dir/'input.jpg',cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
    write_image(output_dir/'mask.png',mask)
    write_image(output_dir/'baseline_segformer.jpg',cv2.cvtColor(visualize(rgb,base.argmax(0).astype(np.uint8)),cv2.COLOR_RGB2BGR))
    write_image(output_dir/'detection_and_parsing.jpg',cv2.cvtColor(visualize(rgb,mask),cv2.COLOR_RGB2BGR))
    entropy=-(refined*np.log(np.maximum(refined,1e-8))).sum(0)/np.log(len(CLASS_NAMES))
    write_image(output_dir/'uncertainty.png',(255*entropy).astype(np.uint8))
    from matplotlib import colormaps
    colored=(255*colormaps['magma'](np.clip(entropy,0,1))[...,:3]).astype(np.uint8)
    write_image(output_dir/'uncertainty_map.png',cv2.cvtColor(colored,cv2.COLOR_RGB2BGR))
    semantic=np.full_like(rgb,246);foreground=mask>0
    semantic[foreground]=PALETTE[mask[foreground]]
    write_image(output_dir/'semantic_map.png',cv2.cvtColor(semantic,cv2.COLOR_RGB2BGR))
    result={'input':str(input_path),'working_image_size':[rgb.shape[1],rgb.shape[0]],'boxes':boxes,'timing':timing,
            'category_prior':category,'method':method,'class_names':CLASS_NAMES,'class_palette_rgb':PALETTE.tolist(),
            'display_policy':'Original working image; fixed class palette; 0.36 overlay alpha; exact mask contours; normalized entropy with magma [0,1].',
            'box_source':'connected components of garment semantic masks; not Faster R-CNN garment categories'}
    if course:
        person,detections,ms=CourseBaseline().predict(rgb)
        overlay=rgb.copy();overlay[person>0]=(.5*overlay[person>0]+.5*np.array([0,158,115])).astype(np.uint8)
        for d in detections:
            x1,y1,x2,y2=map(int,d['box']);cv2.rectangle(overlay,(x1,y1),(x2,y2),(0,158,115),2)
        write_image(output_dir/'course_fasterrcnn_deeplab.jpg',cv2.cvtColor(overlay,cv2.COLOR_RGB2BGR))
        result['course_detections']=detections;result['course_ms']=ms
    (output_dir/'prediction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--input',required=True);ap.add_argument('--output',default=str(ROOT/'results/demo'))
    ap.add_argument('--category',choices=CLASS_NAMES[1:]);ap.add_argument('--course',action='store_true');ap.add_argument('--method',choices=['single','cape'],default='single');args=ap.parse_args()
    result=run(args.input,args.output,args.category,args.course,method=args.method)
    print('Saved detection and parsing:',Path(args.output)/'detection_and_parsing.jpg')
    print('Garment components:',len(result['boxes']))
