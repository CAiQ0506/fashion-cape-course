"""Create reviewable source packages without environments, weights or bulk photos."""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DELIVERY=ROOT/'delivery'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def files_under(folder):
    return sorted(p for p in (ROOT/folder).rglob('*') if p.is_file() and not any(part in {'__pycache__','node_modules','.git'} for part in p.parts) and p.suffix!='.pyc')
def add_archive(target,paths,overrides=None,extra=None):
    overrides=overrides or {};extra=extra or {}
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for path in sorted(set(paths)):
            relative=path.relative_to(ROOT).as_posix()
            if relative in overrides:z.writestr(relative,overrides[relative])
            else:z.write(path,relative)
        for relative,text in extra.items():z.writestr(relative,text)
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert all(not n.startswith(('/','\\')) and '..' not in Path(n).parts for n in z.namelist())
        return {'files':len(z.namelist()),'bytes':target.stat().st_size,'sha256':sha(target)}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mirror',type=Path,help='Optional chat output mirror directory');args=parser.parse_args()
    DELIVERY.mkdir(exist_ok=True)
    outputs=args.mirror.resolve() if args.mirror else None
    if outputs:outputs.mkdir(parents=True,exist_ok=True)
    assert json.loads((ROOT/'results/delivery_audit.json').read_text(encoding='utf-8'))['passed']
    document_counts=json.loads((ROOT/'results/document_manifest.json').read_text(encoding='utf-8'))
    revision=ROOT/'本轮优化说明.md'
    revision.write_text(re.sub(r'PDF \d+页、Word \d+页',f"PDF {document_counts['TeX PDF']['pages']}页、Word {document_counts['Word']['pages']}页",revision.read_text(encoding='utf-8')),encoding='utf-8')
    copies={'课程论文.pdf':'report/main.pdf','课程论文.docx':'report/课程论文.docx','课程答辩.pptx':'slides/课程答辩.pptx','答辩讲稿.md':'slides/讲稿.md','文献与创新点.md':'literature/文献与创新点.md','交付核验.json':'results/delivery_audit.json',
            '图1_数据集构成.png':'results/figures/optimized/dataset_distribution.png',
            '图2_系统流程.png':'results/figures/optimized/pipeline_mechanism.png',
            '图3_CAPE机制.png':'results/figures/optimized/refinement_mechanism.png',
            '图5_逐图配对.png':'results/figures/optimized/paired_improvements.png',
            '图6_校准参数.png':'results/figures/optimized/calibration_sensitivity.png',
            '图12_官网补充类别.png':'results/figures/optimized/web_category_examples.png',
            '图13_官网标题分歧.png':'results/figures/optimized/web_disagreement_examples.png',
            '图2与图3绘制记录.md':'assets/diagrams/绘制提示词.md'}
    for name,source in copies.items():shutil.copy2(ROOT/source,DELIVERY/name)
    tex=[ROOT/'report/main.tex',ROOT/'report/generated_results.tex',ROOT/'report/generated_analysis.tex',ROOT/'report/references.bib',ROOT/'report/numeric.csl']+files_under('report/tables')+files_under('results/figures/optimized')
    tex_readme='''# TeX报告源码包

在Windows上安装MiKTeX或TeX Live（含ctex中文支持），保留解压后的目录结构。
进入report目录，依次运行：

```powershell
xelatex -interaction=nonstopmode -halt-on-error main.tex
bibtex main
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

主文件为report/main.tex。generated_results.tex、generated_analysis.tex、tables和references.bib均已包含。results/figures/optimized包含报告的全部优化图及PNG、PDF、SVG和来源记录。无需下载数据即可编译现有报告。默认fontset=windows，Linux或在线TeX环境可改为fontset=fandol。

填写姓名、学号与班级时修改generated_results.tex中的AuthorLine，并在MemberStatement中填写实际分工。完整项目可通过configs/authors.json提供author_line与member_statement后重新生成宏；本次通过default_member统一填写为陈传哲。
'''
    tex_meta=add_archive(DELIVERY/'TeX源码包.zip',tex,extra={'编译说明.md':tex_readme})
    slide_figures = ('dataset_distribution', 'pipeline_mechanism', 'refinement_mechanism',
                     'paired_improvements', 'web_title_consistency')
    selection = json.loads((ROOT/'results/tables/qualitative_selection.json').read_text(encoding='utf-8'))
    slide_sources = [ROOT/name for name in (
        'package.json', 'package-lock.json', 'slides/build_slides.js', 'slides/讲稿.md',
        'data/manifests/benchmark_split.json', 'results/benchmark_summary.json',
        'data/manifests/web_summary.json',
        'results/report_statistics.json', 'results/tables/image_descriptors.csv',
        'results/tables/per_image_metrics.csv', 'results/tables/qualitative_selection.json',
        'results/demo_examples/example_1/detection_and_parsing.jpg', 'THIRD_PARTY_NOTICES.md')]
    slide_sources += files_under('skills/slides/assets/pptxgenjs_helpers')
    slide_sources += [ROOT/f'results/figures/optimized/{name}.png' for name in slide_figures]
    slide_sources += [ROOT/f'results/qualitative/selected/{image_id}_{kind}.png'
                      for image_id in (selection['image_ids'][0], selection['image_ids'][2])
                      for kind in ('input', 'gt', 'single', 'cape')]
    slide_readme = '''# 答辩 PPT 源码

在解压目录中运行 `npm ci`，然后运行 `npm run slides`。生成的 PPT 和讲稿位于 `slides/`。
照片与标注对照供本地课程答辩使用，来源信息见讲稿备注及 `THIRD_PARTY_NOTICES.md`。
'''
    slide_meta = add_archive(DELIVERY/'答辩PPT源码包.zip', slide_sources, extra={'构建说明.md':slide_readme})
    root_names=['.gitignore','README.md','LICENSE','THIRD_PARTY_NOTICES.md','requirements.txt','requirements.lock.txt','package.json','package-lock.json','demo.py','app.py','GitHub上传说明.md','启动演示.ps1','启动可视化.ps1','启动可视化.cmd','网页使用说明.md','本轮优化说明.md']
    public=[ROOT/n for n in root_names]
    for folder in ['src','scripts','web','tests','configs','assets/diagrams','data/manifests','examples','skills','results/tables','results/demo_examples','results/demo_cape']:
        public+=files_under(folder)
    public+=[ROOT/'models/README.md',ROOT/'literature/文献与创新点.md',ROOT/'slides/build_slides.js',ROOT/'slides/讲稿.md',ROOT/'report/main.tex',ROOT/'report/generated_results.tex',ROOT/'report/generated_analysis.tex',ROOT/'report/references.bib',ROOT/'report/content_count.json',ROOT/'report/numeric.csl']
    public+=files_under('report/tables')
    public+=[p for p in files_under('results/figures') if not p.name.startswith(('qualitative_comparison.','web_qualitative.','web_category_examples.','web_disagreement_examples.'))]
    public+=[ROOT/'results/paragraph_length_audit.csv',ROOT/'results/abstract_revision_audit.json']
    public+=[ROOT/f'results/{n}' for n in ['benchmark_summary.json','environment.json','report_statistics.json','web_predictions.jsonl','delivery_audit.json','extended_analysis.json','web_expansion_analysis.json','figure_export_audit.json','document_manifest.json','paragraph_length_audit.json','caption_revision.json','author_summary_audit.json','paper_layout_audit.json']]
    readme=(ROOT/'README.md').read_text(encoding='utf-8')
    readme=readme.replace('# 时尚图像服装检测与解析实验','# 时尚图像服装检测与解析实验\n\n本目录为公开仓库准备包，包含代码、来源清单、统计结果、5张许可示例及其推理输出。完整PDF/Word/PPT与全部原图保存在本地交付目录；本包提供报告与PPT源码。恢复数据并重建图表后可重新生成完整报告。')
    readme=readme.replace('真实统计图、效果图和流程机制图','真实统计图、许可示例效果图和流程机制图')
    readme=readme.replace('同目录有编译PDF和满足课程Word格式要求的版本。','同目录有结果宏、表格与参考文献；编译PDF和Word在本地交付目录。完整TeX源码包另外包含编译现有报告所需的全部插图。')
    readme=readme.replace('12页答辩PPT、讲稿、JavaScript源码。','12页答辩PPT的讲稿与JavaScript源码；成品PPT在本地交付目录。')
    readme=readme.replace('![效果与失败案例](results/figures/qualitative_comparison.png)','![许可示例的科学对比面板](results/demo_examples/example_1/publication_panel.png)')
    readme=readme.replace('`delivery/GitHub上传包.zip`包含整理后的公开仓库内容；','当前目录即整理后的公开仓库内容；')
    readme=readme.replace('结果以`results/benchmark_summary.json`','完整报告中的官网照片及自动选取的基准照片比较图未在本公开准备包中再次打包；数据恢复后运行完整实验及`make_figures.py`可重建。\n\n结果以`results/benchmark_summary.json`')
    literature=(ROOT/'literature/文献与创新点.md').read_text(encoding='utf-8').replace('五篇论文的 PDF 与全文文本均保存在本目录','五篇论文的PDF与全文文本保存在本地完整版；本包可用下载脚本取得PDF')
    public_meta=add_archive(DELIVERY/'GitHub上传包.zip',public,overrides={'README.md':readme,'literature/文献与创新点.md':literature})
    with zipfile.ZipFile(DELIVERY/'GitHub上传包.zip') as z:
        names=set(z.namelist())
        assert all(n in names for n in ['README.md','requirements.txt','app.py','demo.py','src/parser.py','data/manifests/web_images.jsonl','configs/assets_sha256.json'])
        assert sum(bool(re.fullmatch(r'examples/example_\d\.jpg',n)) for n in names)==5
        assert not any(n.startswith(('.venv/','work/','data/raw/','data/benchmark/','results/cache/','results/masks/')) or '/node_modules/' in n for n in names)
        assert not any(n.endswith(('.pth','.safetensors','.part','.env')) for n in names)
        for n in names:
            if n.endswith('.py'):compile(z.read(n).decode('utf-8-sig'),n,'exec')
    info='''# 交付说明

完整项目：`D:\\人工智能算法\\FashionResearch`。原始课程文件留在`D:\\人工智能算法`，未修改。

| 内容 | 位置 |
|---|---|
| 可直接阅读的19页实验报告 | delivery/课程论文.pdf |
| 满足课程格式的21页Word论文 | delivery/课程论文.docx |
| TeX主文件 | report/main.tex |
| 可独立编译的TeX与全部插图 | delivery/TeX源码包.zip |
| 12页答辩PPT与8–9分钟讲稿 | delivery/课程答辩.pptx、delivery/答辩讲稿.md |
| 答辩PPT可重建源码与插图 | delivery/答辩PPT源码包.zip |
| 公开仓库准备包 | delivery/GitHub上传包.zip |
| 5篇近期论文原文、文献创新点对应表 | literature/ |
| 3842张官网图片及来源哈希 | data/raw/、data/manifests/ |
| 1158张人工标注基准图片 | data/benchmark/；158校准、1000留出 |
| 全部逐图指标、消融表、类别IoU | results/tables/ |
| 11套科研图表与流程机制图 | results/figures/optimized/，含可编辑矢量图2与图3及图源记录 |
| 全套高质量图形集中包 | delivery/科研图表全集.zip |
| 5组单图演示结果 | results/demo_examples/ |
| 核验记录 | delivery/交付核验.json |

## 直接运行

```powershell
cd D:\\人工智能算法\\FashionResearch
.\\.venv\\Scripts\\python.exe app.py
```

浏览器打开 http://127.0.0.1:7860 。模型与环境均已部署本机。也可运行`启动演示.ps1`。命令行示例：

```powershell
.\\.venv\\Scripts\\python.exe demo.py --input examples\\example_1.jpg --course
```

## 实际完成的工作

PPT使用OpenAI slides的PptxGenJS助手。论文插图采用已核对的13张优化图。图2和图3是基于原流程重绘的矢量图，原GPT Image底稿和提示词保存在assets/diagrams中。

五篇近期文献为GarmentSegAgent、CtrlVTON、SAM 3、dinov3.seg、Spectrum，检索至2026-11-08。创新点落实为服装语义映射、多视图融合、置信度门控边缘传播和官网商品标题条件模式；报告明确区分文献启发和本地实际实现。

真实结果：单视图平均前景IoU 89.88%，CAPE 89.97%，差值约+0.10个百分点，配对95%区间[-0.01, 0.21]包含零，不能确认稳定增益。CAPE九类语义IoU为58.00%，边界F1低于单视图，推理时间约为7.95倍；演示因此默认快速单视图。官网3842张图已全部完成推理，标题一致性仅作为弱标签行为分析，不冒充独立分割准确率。完整结果、消融和失败案例均保留。

7项核心、恢复与图形完整性测试通过。交付一致性检查覆盖3842张原图哈希、4000行留出逐图指标、配对统计、人工数据划分和导出规格。论文采用紧凑单栏、中文摘要、分级标题、三线表和顺序编码引文。PDF、Word和PPT均已渲染核对。

## 提交前由你填写

论文作者已填写为陈传哲，学号2404300205，班级人工智能12402；分工表五项承担成员均为陈传哲。成员不超过课程规定的3人。GitHub由你自行上传，项目未代为创建或推送远程仓库；步骤见项目根目录`GitHub上传说明.md`。上传包不含大规模原图、环境、权重和内部缓存，保留来源清单、下载脚本和许可示例。完整报告、PPT和本地研究材料均留在本机。
'''
    info=info.replace('19页实验报告',str(document_counts['TeX PDF']['pages'])+'页实验报告').replace('21页Word论文',str(document_counts['Word']['pages'])+'页Word论文')
    (DELIVERY/'交付说明.md').write_text(info,encoding='utf-8')
    (ROOT/'交付说明.md').write_text(info,encoding='utf-8')
    (ROOT.parent/'交付入口.md').write_text('# 时尚智能课程项目交付\n\n完整项目：`D:\\人工智能算法\\FashionResearch`\n\n请先阅读`FashionResearch\\交付说明.md`。报告、Word、PPT、讲稿、TeX源码包与GitHub上传包集中在`FashionResearch\\delivery`。\n\n启动：进入项目后运行`.\\.venv\\Scripts\\python.exe app.py`，打开 http://127.0.0.1:7860 。\n\n作者信息已填写，分工表五项承担成员均填写为陈传哲；GitHub由你自行上传。\n',encoding='utf-8')
    figure_paths=files_under('results/figures')+files_under('assets/diagrams')+[p for p in files_under('results/demo_examples') if p.name.startswith('publication_panel.')]
    figure_meta=add_archive(DELIVERY/'科研图表全集.zip',figure_paths,extra={'更新说明.md':(ROOT/'本轮优化说明.md').read_text(encoding='utf-8')})
    shutil.copy2(ROOT/'本轮优化说明.md',DELIVERY/'本轮优化说明.md')
    package_record={'tex_source_package':tex_meta,'slides_source_package':slide_meta,'github_source_package':public_meta,'scientific_figure_package':figure_meta,'user_uploads_github':True,'archives_crc_verified':True,'public_python_sources_compile':True}
    (DELIVERY/'打包核验.json').write_text(json.dumps(package_record,ensure_ascii=False,indent=2),encoding='utf-8')
    delivered=[p for p in DELIVERY.iterdir() if p.is_file() and p.name!='文件校验.sha256']
    (DELIVERY/'文件校验.sha256').write_text('\n'.join(sha(p)+'  '+p.name for p in sorted(delivered))+'\n',encoding='utf-8')
    if not outputs:
        print(json.dumps(package_record,ensure_ascii=False,indent=2));print('Deliverables:',DELIVERY);return
    for p in DELIVERY.iterdir():
        if p.is_file():shutil.copy2(p,outputs/p.name)
    # A browseable mirror accompanies the ZIP; the complete original remains on D:.
    tex_mirror=outputs/'TeX源码';tex_mirror.mkdir(exist_ok=True)
    with zipfile.ZipFile(DELIVERY/'TeX源码包.zip') as z:
        for n in z.namelist():
            if not (tex_mirror/n).resolve().is_relative_to(tex_mirror.resolve()):raise RuntimeError('Unsafe TeX archive target')
        z.extractall(tex_mirror)
    assert all(sha(p)==sha(outputs/p.name) for p in DELIVERY.iterdir() if p.is_file())
    print(json.dumps(package_record,ensure_ascii=False,indent=2));print('Deliverables:',DELIVERY);print('Chat output mirror:',outputs)

if __name__=='__main__':main()
