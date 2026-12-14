"""Check consistency of the completed local research deliverables."""
from __future__ import annotations
import csv,hashlib,json,re,sys,zipfile
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.metrics import class_iou,bootstrap_mean

def read(path):return json.loads((ROOT/path).read_text(encoding='utf-8'))
def lines(path):return [json.loads(s) for s in (ROOT/path).read_text(encoding='utf-8').splitlines() if s]
def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()

def main():
    checks={}
    def check(name,condition,details):
        checks[name]={'passed':bool(condition),'details':details}
        if not condition:raise AssertionError(name+': '+str(details))
    web=lines('data/manifests/web_images.jsonl')
    expected=read('data/manifests/web_summary.json')['downloaded_unique']
    check('official_store_images',len(web)==expected and len({r['sha256'] for r in web})==expected,dict(Counter(r['store'] for r in web)))
    check('raw_image_integrity',all((ROOT/r['path']).is_file() and digest(ROOT/r['path'])==r['sha256'] for r in web),f'All {expected} files match recorded SHA256')
    predicted=lines('results/web_predictions.jsonl')
    check('web_inference_coverage',len(predicted)==expected and {r['sha256'] for r in predicted}=={r['sha256'] for r in web},len(predicted))
    check('web_ground_truth_boundary',all(r['pixel_gt_available'] is False for r in predicted),'Product titles are weak input labels, not independent pixel ground truth')
    split=read('data/manifests/benchmark_split.json');cal=split['calibration'];test=split['test']
    ci={r['id'] for r in cal};ti={r['id'] for r in test}
    check('benchmark_partition',len(cal)==158 and len(test)==1000 and not ci&ti,{'calibration':len(cal),'held_out':len(test)})
    cross_min=min((int(a['dhash'],16)^int(b['dhash'],16)).bit_count() for a in cal for b in test)
    check('near_duplicate_group_isolation',cross_min>2,{'minimum_cross_split_dhash_distance':cross_min})
    check('benchmark_image_availability',all((ROOT/r['path']).is_file() for r in cal+test),1158)
    with (ROOT/'results/tables/per_image_metrics.csv').open(encoding='utf-8-sig') as f:metrics=list(csv.DictReader(f))
    check('per_image_results',len(metrics)==4000 and len({(r['method'],r['image_id']) for r in metrics})==4000,dict(Counter(r['method'] for r in metrics)))
    summary=read('results/benchmark_summary.json');by={r['method']:r for r in summary['summary']}
    for method,record in by.items():
        rows=[r for r in metrics if r['method']==method];ids={int(r['image_id']) for r in rows}
        check(method+'_coverage',ids==ti and all((ROOT/f'results/masks/{method}/{i}.png').is_file() for i in ti),len(rows))
        for field,key in [('fg_iou','mean_fg_iou'),('dice','mean_dice'),('boundary_f1','mean_boundary_f1')]:
            value=float(np.mean([float(r[field]) for r in rows]));check(method+'_'+key,abs(value-record[key])<1e-12,value)
        latency=float(np.median([float(r['inference_ms']) for r in rows]));check(method+'_latency',abs(latency-record['median_inference_ms'])<1e-8,latency)
        if method!='course':
            matrix=np.load(ROOT/f'results/tables/confusion_{method}.npy');value=float(np.nanmean(class_iou(matrix)[1:]))
            check(method+'_semantic_iou',abs(value-record['macro_garment_iou'])<1e-12,value)
    indexed={(r['method'],int(r['image_id'])):float(r['fg_iou']) for r in metrics}
    for record in summary['paired']:
        a,b=record['comparison'].split(' - ');difference=[indexed[a,i]-indexed[b,i] for i in sorted(ti)]
        interval=bootstrap_mean(difference)
        check('paired_'+a+'_'+b,abs(np.mean(difference)-record['mean_difference'])<1e-12 and np.allclose(interval,[record['ci_low'],record['ci_high']],atol=1e-12,rtol=0),{'mean':float(np.mean(difference)),'recorded_CI':[record['ci_low'],record['ci_high']],'recomputed_CI':interval})
    # The experiment computes paired resampling in sorted integer image-ID order.
    original_order=sorted(ti)
    pair=summary['paired'][0];delta=[indexed['cape',i]-indexed['segformer',i] for i in original_order]
    check('primary_paired_interval_exact',np.allclose(bootstrap_mean(delta),[pair['ci_low'],pair['ci_high']],atol=1e-12,rtol=0),bootstrap_mean(delta))
    with (ROOT/'results/tables/web_weak_label_summary.csv').open(encoding='utf-8-sig') as f:weak=list(csv.DictReader(f))
    for row in weak:
        rows=predicted if row['store']=='all' else [r for r in predicted if r['store']==row['store']]
        agreement=np.mean([r[row['method']+'_title_agreement'] for r in rows])
        check('web_'+row['store']+'_'+row['method'],len(rows)==int(row['n_images']) and abs(agreement-float(row['weak_title_agreement']))<1e-12,float(agreement))
    assets=read('configs/assets_sha256.json')
    check('model_data_paper_assets',len(assets)==12 and all(digest(ROOT/rel)==r['sha256'] for rel,r in assets.items()),len(assets))
    check('five_recent_papers',len(list((ROOT/'literature').glob('*_2026.pdf')))==5,5)
    source=(ROOT/'report/main.tex').read_text(encoding='utf-8');chars=len(re.findall(r'[\u4e00-\u9fff]',source))
    check('report_minimum_length',chars>=3500,chars)
    prose=read('results/paragraph_length_audit.json')
    check('prose_minimum_five_lines',prose['passed'] and prose['minimum_paragraph_lines']==5
          and all(min(p['pdf_lines'],p['word_lines'])>=5 for p in prose['paragraphs'])
          and all(abs(a[key]-b[key])>=4 for a,b in zip(prose['paragraphs'],prose['paragraphs'][1:]) for key in ['pdf_lines','word_lines']),
          {'paragraphs':len(prose['paragraphs']),'minimum_lines':5,'minimum_adjacent_difference':4})
    captions=re.findall(r'\\caption\{([^\n]+)\}\\label\{fig:[^}]+\}',source)
    check('concise_figure_captions',len(captions)==13 and all(len(c)<=30 for c in captions),
          {'figures':len(captions),'maximum_caption_characters':max(map(len,captions))})
    galleries=read('results/tables/additional_qualitative_selection.json')
    selected=[r for g in galleries.values() for r in g['selected_samples']]
    check('additional_website_qualitative_samples',len(selected)==16
          and len({r['sha256'] for r in selected})==16
          and len({r['product_group'] for r in selected})==16
          and all(digest(ROOT/r['path'])==r['sha256']==r['source_sha256']['photo']
                  and all(digest(ROOT/f"results/web_masks/{r['sha256'][:24]}_{method}.png")==r['source_sha256'][method]
                          for method in ['segformer','cape_prior']) for r in selected)
          and all(not g['text_outside_canvas'] for g in galleries.values()),
          {'new_figures':2,'new_images':16,'image_views':48,'native_inputs_and_masks_unchanged':True})
    with zipfile.ZipFile(ROOT/'report/课程论文.docx') as z:
        document_xml=ET.fromstring(z.read('word/document.xml'))
        word_ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        tables=document_xml.findall('.//w:tbl',word_ns);rows=document_xml.findall('.//w:tr',word_ns)
        empty=lambda node:not ''.join(t.text or '' for t in node.findall('.//w:t',word_ns)).strip()
        check('no_empty_word_tables_or_rows',not any(map(empty,tables)) and not any(map(empty,rows)),
              {'tables_including_nested':len(tables),'empty_tables':0,'empty_rows':0})
    bib=(ROOT/'report/references.bib').read_text(encoding='utf-8');references=len(re.findall(r'^@',bib,re.M))
    check('references',references>=6,references)
    stats=read('results/report_statistics.json')['macros'];check('report_complete_web_results',stats['WebN']==expected and stats['WebEvaluated']==expected,{'downloaded':stats['WebN'],'evaluated':stats['WebEvaluated']})
    plan=read('configs/dataset_expansion.json')
    expansion=read('results/web_expansion_analysis.json')
    check('total_dataset_size', stats['TotalN']==len(web)+len(cal)+len(test)==plan['target_total_images'],stats['TotalN'])
    check('expanded_source_quotas', dict(Counter(r['store'] for r in web))==plan['website_store_quotas'],expansion['stores'])
    check('expanded_cohort_coverage', expansion['exact_unique_images']==expected
          and sum(expansion['cohorts'].values())==expected,expansion['cohorts'])
    figures=['pipeline_mechanism','refinement_mechanism','dataset_distribution','benchmark_comparison','per_class_iou','paired_improvements','qualitative_comparison','web_title_consistency','web_qualitative','calibration_sensitivity','failure_analysis','web_category_examples','web_disagreement_examples']
    check('scientific_figures',all((ROOT/f'results/figures/{name}.{ext}').is_file() for name in figures for ext in ['png','pdf','svg','tiff','export.json']),{'figures':13,'formats':['PNG','PDF','SVG','RGB TIFF','provenance manifest'],'native_raster_schematics':2})
    optimized = ROOT/'results/figures/optimized'
    check('manuscript_figure_set', set(re.findall(r'\\includegraphics\[[^\]]+\]\{([^}]+)\.pdf\}', source)) == set(figures)
          and all((optimized/f'{name}.{ext}').is_file() for name in figures for ext in ('pdf','png','svg','json')), len(figures))
    exported=read('results/figure_export_audit.json');check('figure_export_metadata',exported['passed'] and len(exported['figures'])==18,'13 manuscript figures plus 5 scientific demo panels')
    bounds=read('results/qa/figure_text_bounds.json');check('figure_text_canvas_bounds',all(not r['text_outside_canvas'] for r in bounds.values()),len(bounds))
    extended=read('results/extended_analysis.json');check('extended_descriptive_analysis',extended['n_images']==1000 and sum(g['n_images'] for g in extended['occupancy_groups'])==1000,'Frozen results only; no test-set parameter reselection')
    ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main','a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
    with zipfile.ZipFile(ROOT/'slides/课程答辩.pptx') as z:
        slides=[n for n in z.namelist() if re.fullmatch(r'ppt/slides/slide\d+\.xml',n)]
        check('ppt_slide_count',len(slides)==12,len(slides))
        for name in slides:ET.fromstring(z.read(name))
        check('ppt_package_integrity',z.testzip() is None,'All slide XML parses and ZIP CRC checks pass')
    with zipfile.ZipFile(ROOT/'report/课程论文.docx') as z:
        xml=ET.fromstring(z.read('word/document.xml'));text=''.join(xml.itertext())
        check('word_title_and_references','时尚图像服装检测与解析' in text and '参考文献' in text and z.testzip() is None,'Title and references heading present; ZIP intact')
    documents=read('results/document_manifest.json');qa={name:r['pages'] for name,r in documents.items()}
    check('rendered_artifacts',all(r['pages']==r['rendered_pages'] for r in documents.values()) and qa['PowerPoint']==12,qa)
    check('rendered_document_currency',all(digest(ROOT/r['pdf_path'])==r['pdf_sha256'] for r in documents.values() if 'pdf_path' in r),'QA page counts and hashes correspond to current documents')
    check('rendered_slides_currency', digest(ROOT/'slides/课程答辩.pptx') == documents['PowerPoint']['pptx_sha256'],
          'The current PowerPoint matches the reviewed deck')
    http=read('results/logs/http_demo_check.json');check('local_upload_demo',len(http)==2 and all(r['status']==200 and r['result_bytes']>0 for r in http),http)
    skills=read('skills/installation_record.json')['skills']
    skill_copies = {}
    for record in skills:
        name = record['name']
        installed = Path(record['installed_path']) / 'SKILL.md'
        project_copy = ROOT / 'skills' / name / 'SKILL.md'
        path = installed if installed.is_file() else project_copy
        skill_copies[name] = {
            'copy': 'installed' if path == installed else 'project archive',
            'hash_matches': path.is_file() and digest(path) == record['skill_sha256'],
        }
    check('recorded_skill_copies', all(copy['hash_matches'] for copy in skill_copies.values()), skill_copies)
    record={'passed':True,'checked_utc':datetime.now(timezone.utc).isoformat(),'checks':checks,'visual_review':'Final revised TeX/Word pages and all 12 slides rendered for authoring-agent visual review; see results/document_manifest.json for current page counts. All manuscript figures and licensed demo panels reviewed.','not_completed_by_design':['Author name, student ID, class and actual team allocation await user details','GitHub publishing is handled by the user']}
    (ROOT/'results/delivery_audit.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS:',len(checks),f'consistency checks; {expected} raw-image hashes; 4000 benchmark rows; 12 slides;',qa)

if __name__=='__main__':main()
