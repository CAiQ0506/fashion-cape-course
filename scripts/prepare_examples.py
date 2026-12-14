"""Choose permissively licensed benchmark examples and preserve attribution."""
import hashlib,json,shutil
from pathlib import Path
import requests
ROOT=Path(__file__).resolve().parents[1]
data=json.loads((ROOT/'data/benchmark/instances_attributes_val2020.json').read_text(encoding='utf-8'))
split=json.loads((ROOT/'data/manifests/benchmark_split.json').read_text(encoding='utf-8'))
licenses={x['id']:x for x in data['licenses']}
chosen=[x for x in split['test'] if x['license'] in [0,6]][:5]
out=ROOT/'examples';out.mkdir(exist_ok=True);records=[]
for i,r in enumerate(chosen,1):
    dest=out/f'example_{i}.jpg';shutil.copy2(ROOT/r['path'],dest)
    records.append({'file':dest.name,'image_id':r['id'],'original_filename':r['file_name'],'original_url':r['original_url'],
                    'license':licenses[r['license']],'source':'Fashionpedia official validation metadata',
                    'creator':'See original source page; creator name not included in Fashionpedia metadata',
                    'sha256':hashlib.sha256(dest.read_bytes()).hexdigest()})
(out/'attribution.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# Example image attribution','','Images are selected from the official Fashionpedia validation data, restricted to CC BY 2.0 or public-domain metadata. Original source URLs and license URLs follow. Predictions and overlays are derived outputs, not original photographs. Creator names are not supplied in the dataset metadata; follow the original source to inspect the original attribution.','']
for r in records:lines+=['## '+r['file'],'',f"Fashionpedia image ID: {r['image_id']}",f"Original image: {r['original_url']}",f"License: {r['license']['name']} — {r['license']['url']}",'']
(out/'ATTRIBUTION.md').write_text('\n'.join(lines),encoding='utf-8')
# Preserve the source licenses alongside vendored skill code.
for filename,url in [
 ('OpenAI_skills_LICENSE.txt','https://raw.githubusercontent.com/openai/skills/e6afb0d74cc75d220df2faf3dd6c635c2dc6a108/LICENSE'),
 ('KDense_scientific_skills_LICENSE.txt','https://raw.githubusercontent.com/K-Dense-AI/scientific-agent-skills/main/LICENSE')]:
    r=requests.get(url,timeout=30)
    if r.ok:(ROOT/'skills'/filename).write_text(r.text,encoding='utf-8');print(filename,r.text[:70],flush=True)
print('Prepared examples:',len(records),flush=True)
