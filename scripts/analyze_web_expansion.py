"""Summarize the expanded website cohort using frozen predictions and title labels."""
from collections import Counter
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
METHODS = ('segformer', 'multiview', 'cape', 'cape_prior')


def main():
    rows = [json.loads(line) for line in (ROOT/'results/web_predictions.jsonl').read_text(encoding='utf-8').splitlines()]
    manifest = [json.loads(line) for line in (ROOT/'data/manifests/web_images.jsonl').read_text(encoding='utf-8').splitlines()]
    cohort_file=ROOT/'data/manifests/web_cohorts.json'
    cohorts=(json.loads(cohort_file.read_text(encoding='utf-8')) if cohort_file.is_file()
             else {'all':[r['sha256'] for r in manifest]})
    if {r['sha256'] for r in rows} != {r['sha256'] for r in manifest} or len(rows) != len(manifest):
        raise ValueError('Predictions must cover the full source manifest exactly once')
    df = pd.DataFrame(rows)
    df['cohort'] = df.sha256.map({sha: name for name, values in cohorts.items() for sha in values})
    if df.cohort.isna().any():
        raise ValueError('Missing image cohort assignments')
    category_rows = []
    for (store, category), subset in df.groupby(['store', 'weak_category'], sort=True):
        for method in METHODS:
            category_rows.append({'store': store, 'category': category, 'method': method,
                                  'n_images': len(subset),
                                  'title_agreement': float(subset[method+'_title_agreement'].mean())})
    pd.DataFrame(category_rows).to_csv(ROOT/'results/tables/web_category_analysis.csv', index=False)
    cohort_rows = []
    for cohort, subset in df.groupby('cohort', sort=True):
        for method in METHODS:
            cohort_rows.append({'cohort': cohort, 'method': method, 'n_images': len(subset),
                                'title_agreement': float(subset[method+'_title_agreement'].mean())})
    pd.DataFrame(cohort_rows).to_csv(ROOT/'results/tables/web_cohort_analysis.csv', index=False)
    macro_rows = []
    for store in ['all'] + sorted(df.store.unique()):
        subset = df if store == 'all' else df[df.store == store]
        for method in METHODS:
            by_category = subset.groupby('weak_category')[method+'_title_agreement'].mean()
            macro_rows.append({'store': store, 'method': method, 'n_images': len(subset),
                               'n_categories': len(by_category),
                               'category_macro_agreement': float(by_category.mean())})
    pd.DataFrame(macro_rows).to_csv(ROOT/'results/tables/web_category_macro.csv', index=False)
    split = json.loads((ROOT/'data/manifests/benchmark_split.json').read_text(encoding='utf-8'))
    benchmark = split['calibration'] + split['test']
    benchmark_hashes = {hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest() for row in benchmark}
    record = {
        'total_images': len(rows) + len(benchmark),
        'website_images': len(rows), 'calibration_images': len(split['calibration']),
        'held_out_images': len(split['test']),
        'website_image_bytes': sum((ROOT/r['path']).stat().st_size for r in manifest),
        'benchmark_image_bytes': sum((ROOT/r['path']).stat().st_size for r in benchmark),
        'stores': dict(Counter(r['store'] for r in manifest)),
        'categories': dict(Counter(r['weak_category'] for r in manifest)),
        'cohorts': {name: len(values) for name, values in cohorts.items()},
        'exact_unique_images': len({r['sha256'] for r in manifest}),
        'unique_product_pages': len({r['product_url'] for r in manifest}),
        'distinct_image_files_by_sha256': len(benchmark_hashes | {r['sha256'] for r in manifest}),
        'source_manifest_sha256': hashlib.sha256((ROOT/'data/manifests/web_images.jsonl').read_bytes()).hexdigest(),
        'frozen_parameters_sha256': hashlib.sha256((ROOT/'configs/selected_parameters.json').read_bytes()).hexdigest(),
        'title_consistency_by_category': macro_rows,
    }
    record['total_image_bytes'] = record['website_image_bytes'] + record['benchmark_image_bytes']
    pd.DataFrame([{'source': key, 'n_images': value}
                  for key, value in record['stores'].items()]).to_csv(
                      ROOT/'results/tables/dataset_source_counts.csv', index=False)
    (ROOT/'results/web_expansion_analysis.json').write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: record[k] for k in ('total_images', 'stores', 'cohorts', 'total_image_bytes')}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
