"""Refresh every saved demo display from stored masks, not new model predictions."""
from pathlib import Path
import json,sys
import cv2,numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))
from src.parser import PALETTE,CLASS_NAMES,visualize,CourseBaseline
from publication_figures import figure,show,save,legend,style_context,plt,INK

def main():
    with style_context('default',palette_name='okabe_ito_on_white'):
        plt.rcParams.update({'font.family':'Arial','font.size':7,'pdf.fonttype':42,'svg.fonttype':'none','text.color':INK})
        for source in sorted((ROOT/'examples').glob('example_*.jpg')):
            folder=ROOT/'results/demo_examples'/source.stem
            mask=np.asarray(Image.open(folder/'mask.png'));entropy=np.asarray(Image.open(folder/'uncertainty.png'))/255
            rgb=np.asarray(Image.open(source).convert('RGB')).copy();size=(rgb.shape[1],rgb.shape[0])
            shown=cv2.resize(mask,size,interpolation=cv2.INTER_NEAREST);uncertainty=cv2.resize(entropy,size,interpolation=cv2.INTER_NEAREST)
            result=visualize(rgb,shown);Image.fromarray(result).save(folder/'detection_and_parsing.jpg',quality=97,subsampling=0)
            Image.fromarray(result).save(folder/'baseline_segformer.jpg',quality=97,subsampling=0)
            semantic=np.full_like(rgb,246);foreground=shown>0;semantic[foreground]=PALETTE[shown[foreground]]
            Image.fromarray(semantic).save(folder/'semantic_map.png')
            colored=(plt.get_cmap('magma')(uncertainty)[...,:3]*255).astype(np.uint8);Image.fromarray(colored).save(folder/'uncertainty_map.png')
            image_height=41.175*rgb.shape[0]/rgb.shape[1]
            height=image_height+24
            fig=figure(height);axes=[fig.add_axes([.02+i*.245,15/height,.225,image_height/height]) for i in range(4)]
            for ax,title,img in zip(axes,['a  Original photograph','b  Parsing + component boxes','c  Semantic labels','d  Normalized uncertainty'],[rgb,result,semantic,colored]):
                show(ax,img);ax.set_title(title,fontsize=6.7,pad=7)
            bar=fig.add_axes([.77,9/height,.20,1.8/height]);sm=plt.cm.ScalarMappable(norm=plt.Normalize(0,1),cmap='magma');fig.colorbar(sm,cax=bar,orientation='horizontal',ticks=[0,.5,1]);bar.tick_params(labelsize=6,length=2,pad=1)
            legend(fig,set(np.unique(shown)),y=1.5/height,fontsize=6.4)
            save(fig,'publication_panel',[str(source.relative_to(ROOT)),str((folder/'mask.png').relative_to(ROOT)),str((folder/'uncertainty.png').relative_to(ROOT))],
                 'Licensed example: native photograph, component visualization, class map and normalized predictive entropy.',
                 ['Original mask unchanged; nearest-neighbour display resampling; entropy divided by 255 from stored normalized entropy image; common alpha 0.36'],outdir=folder)
        folder=ROOT/'results/demo_cape';rgb=np.asarray(Image.open(ROOT/'examples/example_1.jpg').convert('RGB')).copy();size=(rgb.shape[1],rgb.shape[0])
        mask=cv2.resize(np.asarray(Image.open(folder/'mask.png')),size,interpolation=cv2.INTER_NEAREST)
        Image.fromarray(visualize(rgb,mask)).save(folder/'detection_and_parsing.jpg',quality=97,subsampling=0)
        single=cv2.resize(np.asarray(Image.open(ROOT/'results/demo_examples/example_1/mask.png')),size,interpolation=cv2.INTER_NEAREST)
        Image.fromarray(visualize(rgb,single)).save(folder/'baseline_segformer.jpg',quality=97,subsampling=0)
        # The course person mask was not cached in the original demo; recreate only
        # this display with the same frozen course weights, separately from the benchmark.
        working=np.asarray(Image.open(folder/'input.jpg').convert('RGB')).copy();person,detections,_=CourseBaseline().predict(working)
        Image.fromarray(person).save(folder/'course_person_mask.png');person=cv2.resize(person,size,interpolation=cv2.INTER_NEAREST)
        image=rgb.copy();fg=person>0;image[fg]=(.64*image[fg]+.36*np.array([137,148,158])).astype(np.uint8)
        for detection in detections:
            x1,y1,x2,y2=detection['box'];x1,x2=[round(v*size[0]/working.shape[1]) for v in [x1,x2]];y1,y2=[round(v*size[1]/working.shape[0]) for v in [y1,y2]]
            cv2.rectangle(image,(x1,y1),(x2,y2),(65,85,100),1,cv2.LINE_AA)
        Image.fromarray(image).save(folder/'course_fasterrcnn_deeplab.jpg',quality=97,subsampling=0)
        print('All saved demo displays refreshed; frozen benchmark masks/tables were not modified.',flush=True)
if __name__=='__main__':main()
