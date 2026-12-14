"""Create a fixed, duplicate-grouped calibration/test split before inference."""
import hashlib,json,random
from pathlib import Path
from collections import defaultdict
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
def dhash(path):
    im=Image.open(path).convert('L').resize((9,8));p=list(im.getdata())
    return sum(int(p[y*9+x]>p[y*9+x+1])<<i for i,(y,x) in enumerate((y,x) for y in range(8) for x in range(8)))
def main():
    out=ROOT/'data/manifests/benchmark_split.json'
    if out.exists():print('Using predeclared split',out);return
    data=json.loads((ROOT/'data/benchmark/instances_attributes_val2020.json').read_text(encoding='utf-8'))
    lookup={p.name:p for p in (ROOT/'data/benchmark').rglob('*.jpg')}
    images=[]
    for r in data['images']:
        if r['file_name'] not in lookup:raise FileNotFoundError(r['file_name'])
        p=lookup[r['file_name']];images.append({**r,'path':p.relative_to(ROOT).as_posix(),'dhash':dhash(p)})
    parent=list(range(len(images)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i in range(len(images)):
        for j in range(i):
            if (images[i]['dhash']^images[j]['dhash']).bit_count()<=2:parent[find(i)]=find(j)
    groups=defaultdict(list)
    for i,r in enumerate(images):groups[find(i)].append(r)
    group_list=list(groups.values());random.Random(20261108).shuffle(group_list)
    cal=[];test=[]
    for group in group_list:
        (cal if len(cal)<158 else test).extend(group)
    for row in cal+test:row['dhash']=f"{row['dhash']:016x}"
    record={'seed':20261108,'split_rule':'dHash distance <= 2 forms connected groups; shuffled groups; first >=158 images calibration; remainder held out',
            'n_total':len(images),'n_groups':len(groups),'n_calibration':len(cal),'n_test':len(test),'calibration':cal,'test':test,
            'test_labels_not_used_for_parameter_selection':True}
    out.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    protocol={'primary_metric':'mean per-image foreground IoU','secondary_metrics':['foreground Dice','foreground boundary F1 at 2 pixels','9-class global macro IoU excluding background'],
              'benchmark':'Fashionpedia official validation 2020; locally split for calibration and held-out evaluation; not the official test leaderboard',
              'class_space':['background','top','pants','skirt','dress','hat','bag','footwear','scarf','belt'],
              'excluded_apparel_ids':[11,12,13,15,16,17,18,20,21,22,26],
              'parameters_to_select_on_calibration':{'strength':[0,.3,.6,.9],'sigma':[.05,.1,.2],'threshold':.85,'iterations':[1,2]},
              'fixed_multiview':['512 original','512 horizontal flip','384 original'],
              'text_prior_strength':.5,'text_prior_used_only_for_web_weak_label_experiment':True,
              'uncertainty':'2000 image-level bootstrap replicates; 95% percentile interval; seed 20261108',
              'novelty_scope':'course-level engineering integration, not a reproduced implementation of the five recent papers or a claim of state of the art'}
    (ROOT/'configs/experiment_protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:record[k] for k in ['n_total','n_groups','n_calibration','n_test']})
if __name__=='__main__':main()
