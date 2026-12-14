"""Populate TeX results and tables from actual experiment artifacts, then compile."""
from __future__ import annotations
import argparse,json,re,subprocess,sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];REPORT=ROOT/'report'
NAMES={'course':'课程人物基线','segformer':'单视图SegFormer','multiview':'多视图融合','cape':'CAPE','cape_prior':'CAPE+标题先验'}
def pct(v):return f'{100*float(v):.2f}'
def escape(s):
    return str(s).replace('\\',r'\textbackslash{}').replace('&',r'\&').replace('%',r'\%').replace('_',r'\_').replace('#',r'\#')
def table(path,caption,headers,rows,label,colspec=None):
    colspec=colspec or 'l'+'r'*(len(headers)-1)
    content = (
        rf'\caption{{{caption}}}\label{{{label}}}' + '\n'
        + rf'\begin{{tabular*}}{{\linewidth}}{{@{{\extracolsep{{\fill}}}}{colspec}@{{}}}}' + '\n'
        + '\\toprule\n' + ' & '.join(headers) + r' \\' + '\n\\midrule\n'
        + '\n'.join(' & '.join(map(str,row)) + r' \\' for row in rows)
        + '\n\\bottomrule\n\\end{tabular*}\n'
    )
    path.write_text(content, encoding='utf-8')

def prepare():
    import pandas as pd
    record=json.loads((ROOT/'results/benchmark_summary.json').read_text());summary={r['method']:r for r in record['summary']};paired={r['comparison']:r for r in record['paired']}
    env=json.loads((ROOT/'results/environment.json').read_text());web=json.loads((ROOT/'data/manifests/web_summary.json').read_text())
    weak=pd.read_csv(ROOT/'results/tables/web_weak_label_summary.csv');wa=weak[weak.store=='all'].set_index('method')
    split=json.loads((ROOT/'data/manifests/benchmark_split.json').read_text(encoding='utf-8'))
    category_macro=pd.read_csv(ROOT/'results/tables/web_category_macro.csv') if (ROOT/'results/tables/web_category_macro.csv').exists() else None
    delta=paired['cape - segformer'];edge=paired['cape - multiview'];p=record['selected_parameters']
    if delta['ci_low']>0:conclusion='配对置信区间位于零以上，支持当前留出集上的平均增益。'
    elif delta['ci_high']<0:conclusion='配对置信区间位于零以下，当前结果显示该组合降低了平均前景重叠，应优先保留单视图方案。'
    else:conclusion='配对置信区间包含零，当前结果尚不足以确认稳定的平均增益。'
    if edge['ci_low']>0:edge_conclusion='边界细化相对多视图融合的前景重叠变化在该留出集上具有正向配对证据，但仍需结合边界指标与开销理解。'
    elif edge['ci_high']<0:edge_conclusion='边界细化在该留出集上降低了平均前景重叠，不能把该模块表述为有效精度改进。'
    else:edge_conclusion='边界细化相对多视图融合的配对区间包含零，不能将其表述为已经证实的独立精度增益。'
    author=ROOT/'configs/authors.json';details=json.loads(author.read_text(encoding='utf-8')) if author.exists() else {}
    author_line=escape(details.get('author_line','姓名、学号与班级待填写'))
    member=details.get('member_statement','成员信息与实际分工：')
    member_statement=escape(member)+r'\par\medskip\noindent\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}p{0.57\linewidth}p{0.34\linewidth}@{}}\toprule 工作内容 & 实际承担成员\\\midrule 文献阅读与研究设计 & 待填写\\ 数据采集与来源核查 & 待填写\\ 代码实现与实验复核 & 待填写\\ 图表整理与报告撰写 & 待填写\\ 答辩PPT与现场讲解 & 待填写\\\bottomrule\end{tabular*}'
    member_statement=member_statement.replace('待填写',escape(details.get('default_member','待填写')))
    macro={'WebN':web['downloaded_unique'],'TentreeN':web['stores']['tentree'],'ColorfulN':web['stores']['colorfulstandard'],
           'OrganicN':web['stores'].get('organicbasics',0),'KotnN':web['stores'].get('kotn',0),
           'TotalN':web['downloaded_unique']+len(split['calibration'])+len(split['test']),
           'BaseIoU':pct(summary['segformer']['mean_fg_iou']),'CapeIoU':pct(summary['cape']['mean_fg_iou']),'CourseIoU':pct(summary['course']['mean_fg_iou']),
           'CapeSemanticIoU':pct(summary['cape']['macro_garment_iou']),'CapeBoundary':pct(summary['cape']['mean_boundary_f1']),
           'DeltaIoU':pct(delta['mean_difference']),'DeltaLow':pct(delta['ci_low']),'DeltaHigh':pct(delta['ci_high']),
           'EdgeDelta':pct(edge['mean_difference']),'ResultConclusion':conclusion,'EdgeConclusion':edge_conclusion,
           'BoundaryDelta':pct(summary['cape']['mean_boundary_f1']-summary['segformer']['mean_boundary_f1']),
           'SemanticDelta':pct(summary['cape']['macro_garment_iou']-summary['segformer']['macro_garment_iou']),
           'LatencyRatio':f"{summary['cape']['median_inference_ms']/summary['segformer']['median_inference_ms']:.2f}",
           'SelectedStrength':p['strength'],'SelectedSigma':p['sigma'],'SelectedIterations':p['iterations'],
           'GpuName':escape(env['gpu']),'PythonVersion':env['python'].split()[0],'TorchVersion':escape(env['torch']),'CudaVersion':env['cuda_runtime'],
           'WebEvaluated':int(wa.loc['segformer','n_images']),'WebBaseAgreement':pct(wa.loc['segformer','weak_title_agreement']),
           'WebPriorAgreement':pct(wa.loc['cape_prior','weak_title_agreement']),'AuthorLine':author_line,'MemberStatement':member_statement}
    if category_macro is not None:
        overall=category_macro[category_macro.store=='all'].set_index('method')
        macro['WebMacroBase']=pct(overall.loc['segformer','category_macro_agreement'])
        macro['WebMacroPrior']=pct(overall.loc['cape_prior','category_macro_agreement'])
    cohort_path=ROOT/'results/tables/web_cohort_analysis.csv'
    if cohort_path.exists():
        cohorts=pd.read_csv(cohort_path)
        for name,prefix in [('original','WebOriginal'),('additional','WebAdditional')]:
            values=cohorts[cohorts.cohort==name].set_index('method')
            macro[prefix+'Base']=pct(values.loc['segformer','title_agreement'])
            macro[prefix+'Prior']=pct(values.loc['cape_prior','title_agreement'])
    for source,title in [('tentree','Tentree'),('colorfulstandard','Colorful'),('organicbasics','Organic'),('kotn','Kotn')]:
        values=weak[weak.store==source].set_index('method')
        if not values.empty:
            macro[title+'Base']=pct(values.loc['segformer','weak_title_agreement'])
            macro[title+'Prior']=pct(values.loc['cape_prior','weak_title_agreement'])
    (REPORT/'generated_results.tex').write_text('\n'.join('\\newcommand{\\'+k+'}{'+str(v)+'}' for k,v in macro.items())+'\n',encoding='utf-8')
    td=REPORT/'tables';td.mkdir(exist_ok=True)
    rows=[]
    for method in ['course','segformer','multiview','cape']:
        r=summary[method];rows.append([NAMES[method],pct(r['mean_fg_iou']),pct(r['mean_dice']),pct(r['mean_boundary_f1']),pct(r['macro_garment_iou']) if r['macro_garment_iou'] is not None else '不适用',f"{r['median_inference_ms']:.1f}"])
    table(td/'benchmark_table.tex','1000张留出图片的总体结果，重叠与边界指标单位为百分比，时间为毫秒。',['方法','前景IoU','Dice','边界F1','语义mIoU','中位时间'],rows,'tab:benchmark')
    rows=[]
    for method in ['segformer','multiview','cape']:
        r=summary[method];rows.append([NAMES[method],'是' if method!='segformer' else '否','是' if method=='cape' and p['strength']>0 else '否',pct(r['mean_fg_iou']),pct(r['macro_garment_iou'])])
    table(td/'ablation_table.tex','同一服装权重下的消融实验（\\%）',['方法','多视图','细化','前景IoU','mIoU'],rows,'tab:ablation')
    rows=[]
    for method in ['segformer','multiview','cape','cape_prior']:
        r=wa.loc[method];rows.append([NAMES[method],int(r.n_images),pct(r.weak_title_agreement),pct(r.empty_mask_rate),'是' if method=='cape_prior' else '否'])
    table(td/'web_table.tex','官网标题一致率与空掩码率（\\%）',['方法','样本数','一致率','空掩码率','标题'],rows,'tab:web')
    if (ROOT/'results/extended_analysis.json').exists():
        from prepare_report_extensions import prepare_extensions
        prepare_extensions(ROOT,table,NAMES,pct)
    with (ROOT/'results/report_statistics.json').open('w',encoding='utf-8') as f:json.dump({'macros':{k:v for k,v in macro.items() if k not in ['MemberStatement']},'conclusion':conclusion,'edge_conclusion':edge_conclusion},f,ensure_ascii=False,indent=2)
    # This count excludes TeX commands but includes substantive Chinese prose.
    text=(REPORT/'main.tex').read_text(encoding='utf-8');count=len(re.findall(r'[\u4e00-\u9fff]',text))
    (REPORT/'content_count.json').write_text(json.dumps({'chinese_character_count_in_main_source':count,'course_minimum':3500,'satisfies_minimum':count>=3500},indent=2),encoding='utf-8')
    print('Chinese characters in report source:',count,flush=True)

def compile_tex():
    commands=[['xelatex','-interaction=nonstopmode','-halt-on-error','main.tex'],['bibtex','main'],['xelatex','-interaction=nonstopmode','-halt-on-error','main.tex'],['xelatex','-interaction=nonstopmode','-halt-on-error','main.tex']]
    for i,cmd in enumerate(commands):
        p=subprocess.run(cmd,cwd=REPORT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=180)
        (ROOT/'results/logs'/f'tex_compile_{i+1}.log').write_text(p.stdout+'\n'+p.stderr,encoding='utf-8')
        if p.returncode:print(p.stdout[-6000:]);raise RuntimeError('TeX build failed; inspect logs')
    print('Compiled',REPORT/'main.pdf',flush=True)

def expand_result_tables(body):
    """Import each result table separately so its caption keeps its own number."""
    pairs = []

    def expand(match):
        names = [name for name in match.groups() if name]
        fragments = [(REPORT/'tables'/f'{name}.tex').read_text(encoding='utf-8') for name in names]
        if len(fragments) == 2:
            pairs.append(tuple(re.search(r'\\label\{([^}]+)\}', fragment)[1] for fragment in fragments))
        return '\n'.join('\\begin{table}[htbp]\n\\centering\\small\n' + fragment + '\\end{table}\n'
                         for fragment in fragments)

    pattern = r'\\ReportTablePair\{(\w+)\}\{(\w+)\}|\\ReportTable\{(\w+)\}'
    return re.sub(pattern, expand, body), pairs


def word():
    # Use a private import copy for the Word image format and table structure.
    text=(REPORT/'main.tex').read_text(encoding='utf-8').replace('.pdf}', '.png}')
    # The OMML writer treats some aligned ampersands as literal characters.
    # A centered equation array preserves the two rows and all mathematical terms.
    text=re.sub(r'\\begin\{aligned\}(.*?)\\end\{aligned\}',
                lambda m:r'\begin{gathered}'+m.group(1).replace('&','')+r'\end{gathered}',
                text,flags=re.S)
    # Preserve condition separators in OMML even when the writer drops TeX glue.
    text=re.sub(r'(\\begin\{equation\})(.*?)(\\end\{equation\})',
                lambda m:m.group(1)+m.group(2).replace(r'\qquad','\\text{\u2003\u2003}').replace(r'\quad','\\text{\u2003}')+m.group(3),
                text,flags=re.S)
    preamble, document_start, body = text.partition(r'\begin{document}')
    body, paired_labels = expand_result_tables(body)
    # Pandoc does not give unlabeled TeX figures a cross-reference number. Resolve
    # references from the full source order, including unlabeled preceding floats.
    table_labels = {}
    for environment in ['figure','table']:
        blocks=re.findall(r'\\begin\{'+environment+r'\}.*?\\end\{'+environment+r'\}',body,re.S)
        for number,block in enumerate(blocks,1):
            for label in re.findall(r'\\label\{([^}]+)\}',block):
                body = body.replace('\\ref{'+label+'}',str(number))
                if environment == 'table':
                    table_labels[number] = label
    (REPORT/'word_import.tex').write_text(preamble + document_start + body,encoding='utf-8')
    out=REPORT/'课程论文.docx'
    cmd=['pandoc','word_import.tex','--from=latex','--to=docx','--standalone','--number-sections',
         '--citeproc','--bibliography=references.bib','--csl=numeric.csl',
         '--resource-path='+os.pathsep.join(['.','../results/figures/optimized','../results/figures']),'-o',str(out)]
    p=subprocess.run(cmd,cwd=REPORT,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
    (ROOT/'results/logs/word_conversion.log').write_text(p.stdout+p.stderr,encoding='utf-8')
    if p.returncode:raise RuntimeError('Pandoc Word conversion failed')
    from docx import Document
    from docx.shared import Cm,Pt,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc=Document(out)
    for paragraph in doc.paragraphs:
        if paragraph.style.name=='Bibliography':
            paragraph.insert_paragraph_before('参考文献','Heading 1')
            break
    if not any(p.style.name=='Title' and '服装' in p.text for p in doc.paragraphs[:5]):
        title=doc.paragraphs[0].insert_paragraph_before('基于预训练模型与置信度边界细化的\n时尚图像服装检测与解析实验报告','Title')
        title.alignment=WD_ALIGN_PARAGRAPH.CENTER;title.paragraph_format.keep_with_next=True
    for section in doc.sections:
        section.page_height=Cm(29.7);section.page_width=Cm(21);section.top_margin=Cm(2.2);section.bottom_margin=Cm(2.2);section.left_margin=Cm(2.4);section.right_margin=Cm(2.4)
    for style in doc.styles:
        if style.type!=1:continue
        style.font.name='Times New Roman';style.font.color.rgb=RGBColor(0,0,0)
        if style.element.rPr is not None:
            for child in list(style.element.rPr):
                if child.tag==qn('w:color'):
                    for attr in ['themeColor','themeTint','themeShade']:child.attrib.pop(qn('w:'+attr),None)
        style.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'宋体')
    for name in ['Title','Heading 1','Heading 2','Heading 3']:
        doc.styles[name].element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'SimHei')
        doc.styles[name].font.color.rgb=RGBColor(0,0,0)
    doc.styles['Normal'].font.size=Pt(11);doc.styles['Normal'].paragraph_format.line_spacing=1.25
    doc.styles['Normal'].paragraph_format.space_after=Pt(5)
    doc.styles['Title'].font.size=Pt(21);doc.styles['Heading 1'].font.size=Pt(15);doc.styles['Heading 2'].font.size=Pt(12)
    for name in ['Author','Date']:
        if name in doc.styles:doc.styles[name].font.italic=False;doc.styles[name].font.size=Pt(10)
    if 'Caption' in doc.styles:doc.styles['Caption'].font.italic=False;doc.styles['Caption'].font.size=Pt(10)
    for p in doc.paragraphs:
        if p.text=='Abstract':p.text='摘要'
        for lead in ['课程对应关系']:
            if p.text.startswith(lead):
                remaining=p.text[len(lead):].lstrip();p.clear();p.add_run(lead+'：').bold=True;p.add_run(remaining)
        if p.style.name.startswith('Heading'):p.paragraph_format.keep_with_next=True
        for prop in ['pBdr','shd']:
            for e in p._p.xpath('./w:pPr/w:'+prop):e.getparent().remove(e)
        for run in p.runs:
            if run.font.color.type is not None:run.font.color.rgb=RGBColor(0,0,0)
    for table_ in doc.tables:
        table_.autofit=False
        for i,row in enumerate(table_.rows):
            for cell in row.cells:
                cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                tcPr=cell._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
                for edge in ['top','left','bottom','right']:
                    e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
                tcPr.append(borders)
                shading=OxmlElement('w:shd');shading.set(qn('w:fill'),'DCE7ED' if i==0 else ('F5F7F8' if i%2==0 else 'FFFFFF'));tcPr.append(shading)
                margins=OxmlElement('w:tcMar')
                for edge in ['top','left','bottom','right']:
                    e=OxmlElement('w:'+edge);e.set(qn('w:w'),'85');e.set(qn('w:type'),'dxa');margins.append(e)
                tcPr.append(margins)
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after=Pt(3);paragraph.paragraph_format.space_before=Pt(3)
                    for run in paragraph.runs:run.font.size=Pt(9)
            if i==0:
                repeat=OxmlElement('w:tblHeader');row._tr.get_or_add_trPr().append(repeat)
    doc.core_properties.title='基于预训练模型与置信度边界细化的时尚图像服装检测与解析实验报告'
    from style_word_report import style_report
    style_report(doc, table_labels, paired_labels)
    # Remove genuinely empty tables and rows, including nested OOXML tables.
    # Nonempty layout tables with nested data tables must remain intact.
    empty_tables_removed=empty_rows_removed=0
    for node in reversed(doc.element.xpath('.//w:tbl')):
        if not ''.join(node.xpath('.//w:t/text()')).strip() and not node.xpath('.//w:drawing|.//m:oMath'):
            node.getparent().remove(node);empty_tables_removed+=1
            continue
        for row in node.xpath('./w:tr'):
            if not ''.join(row.xpath('.//w:t/text()')).strip() and not row.xpath('.//w:drawing|.//m:oMath'):
                node.remove(row);empty_rows_removed+=1
    print('Empty table cleanup:',empty_tables_removed,'tables,',empty_rows_removed,'rows',flush=True)
    doc.save(out);print('Word version',out,flush=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--compile',action='store_true');ap.add_argument('--word',action='store_true');ap.add_argument('--word-only',action='store_true');args=ap.parse_args()
    if not args.word_only:prepare()
    if args.compile:compile_tex()
    if args.word or args.word_only:word()
