// Editable defense slides using the installed OpenAI slides skill and its helpers.
'use strict';
const fs=require('fs');const path=require('path');const Module=require('module');
const ROOT=path.resolve(__dirname,'..');
const bundled=process.env.RUNTIME_NODE_MODULES||path.join(process.env.USERPROFILE||'',' .cache'.trim(),'codex-runtimes','codex-primary-runtime','dependencies','node','node_modules');
process.env.NODE_PATH=[path.join(ROOT,'node_modules'),path.join(ROOT,'work/ppt_node_deps/node_modules'),fs.existsSync(bundled)?bundled:''].filter(Boolean).join(path.delimiter);Module._initPaths();
const pptxgen=require('pptxgenjs');
const JSZip=Module.createRequire(require.resolve('pptxgenjs'))('jszip');
const {autoFontSize,imageSizingContain,warnIfSlideHasOverlaps,warnIfSlideElementsOutOfBounds}=require('../skills/slides/assets/pptxgenjs_helpers');
const result=JSON.parse(fs.readFileSync(path.join(ROOT,'results/benchmark_summary.json'),'utf8'));
const stat=JSON.parse(fs.readFileSync(path.join(ROOT,'results/report_statistics.json'),'utf8'));
const web=JSON.parse(fs.readFileSync(path.join(ROOT,'data/manifests/web_summary.json'),'utf8'));
const by=Object.fromEntries(result.summary.map(x=>[x.method,x]));const paired=result.paired.find(x=>x.comparison==='cape - segformer');
const descriptors = fs.readFileSync(path.join(ROOT,'results/tables/image_descriptors.csv'),'utf8').trim().split(/\r?\n/).slice(1);
const multiple = descriptors.filter(row => Number(row.split(',')[3]) >= 2).length;
const benchmarkSplit = JSON.parse(fs.readFileSync(path.join(ROOT,'data/manifests/benchmark_split.json'),'utf8'));
const metrics = fs.readFileSync(path.join(ROOT,'results/tables/per_image_metrics.csv'),'utf8').trim().split(/\r?\n/).slice(1);
const imageIoU = new Map(metrics.map(line => {
  const [id, method, value] = line.split(',');
  return [`${id}:${method}`, Number(value)];
}));
const pptx=new pptxgen();pptx.layout='LAYOUT_WIDE';pptx.author='FashionResearch Course Project';pptx.subject='时尚图像服装检测与解析课程答辩';pptx.title='基于预训练模型与置信度边界细化的服装解析';pptx.company='Course research project';pptx.lang='zh-CN';
pptx.theme={headFontFace:'Microsoft YaHei',bodyFontFace:'Microsoft YaHei',lang:'zh-CN'};
const C = {
  ink:'392821', muted:'685043', ochre:'82532C', terracotta:'964533', olive:'4D6142',
  white:'FFFFFF', paper:'FAF4EB', linen:'F4E5D3', sand:'EEDCCA', rule:'D5BDA8',
  sage:'E7EBDD', stripe:'F8EFE4',
};
const FONT='Microsoft YaHei';
const outputDir = path.resolve(process.argv[2] || __dirname);
const notes=[];
function txt(slide,text,x,y,w,h,size=20,color=C.ink,bold=false,extra={}){
  slide.addText(text,{...autoFontSize(text,FONT,{x,y,w,h,fontSize:size,minFontSize:size-1,maxFontSize:size,mode:'shrink'}),x,y,w,h,fontFace:FONT,color,bold,margin:0,breakLine:false,valign:'mid',...extra});
}
function rule(slide, x, y, width, color=C.rule) {
  slide.addShape(pptx.ShapeType.line, {x, y, w:width, h:0, line:{color,width:.8}});
}
function add(title, section, background=C.white) {
  const s = pptx.addSlide(); s.background={color:background};
  txt(s,section,.65,.3,11.8,.24,11,C.terracotta,true);
  txt(s,title,.65,.66,12.03,.59,30,C.ink,true);
  rule(s,.65,1.42,12.03);
  txt(s,'时尚智能课程实验',.65,7.07,8,.19,9,C.muted);
  txt(s,String(pptx._slides.length).padStart(2,'0'),12.03,7.04,.65,.25,10,C.muted,false,{align:'right'});
  return s;
}
function picture(slide, asset, x, y, w, h, altText) {
  const image = path.join(ROOT, asset);
  slide.addImage({path:image, ...imageSizingContain(image,x,y,w,h), altText});
}
function figure(slide, name, x, y, w, h, altText) {
  picture(slide, `results/figures/optimized/${name}.png`, x, y, w, h, altText);
}
function metric(slide, value, label, x, y, width, color=C.ochre) {
  txt(slide,value,x,y,width,.53,30,color,true);
  txt(slide,label,x,y+.62,width,.38,15,C.muted);
}
function bullet(s,heading,body,x,y,w=5.8){txt(s,heading,x,y,w,.42,22,C.ink,true);txt(s,body,x,y+.56,w,1.02,18,C.muted,false,{valign:'top',breakLine:false});}
function record(s,title,text,sources=[]){s.addNotes(`${text}\n\n来源：${sources.join('\n')}`);notes.push({title,text,sources});}
const pct=x=>(x*100).toFixed(2);

// 1
{
 const s=pptx.addSlide();s.background={color:C.linen};
 txt(s,'时尚智能课程答辩',.75,.85,7.0,.28,13,C.terracotta,true);
 rule(s,.76,1.27,.58,C.terracotta);
 txt(s,'服装检测与解析',.75,1.46,7.0,.91,42,C.ink,true);
 txt(s,'预训练模型与置信度边界细化',.76,2.56,7.0,.58,25,C.ochre,true);
 txt(s,'用人工像素标注检验多视图融合与局部纠错。',.76,3.38,6.65,.87,22,C.muted);
 rule(s,.76,4.66,6.65);
 metric(s,stat.macros.TotalN.toLocaleString('en-US'),'图片总量',.76,5.03,2.1,C.terracotta);
 metric(s,'1,000','人工标注留出图',3.12,5.03,2.5,C.terracotta);
 metric(s,'9','服装类别',5.95,5.03,1.5,C.terracotta);
 txt(s,stat.macros.AuthorLine,.76,6.63,6.65,.28,12,C.muted);
 picture(s,'results/demo_examples/example_1/detection_and_parsing.jpg',8.02,.66,4.62,6.04,'服装检测框与分割掩码演示');
 txt(s,'服装框与语义掩码示例',8.02,6.86,4.62,.25,11,C.muted,false,{align:'center'});
 record(s,'研究目标',`本项目对应课程第三章的服装检测与解析。实验共有 ${stat.macros.TotalN} 张图片，其中 ${web.downloaded_unique} 张来自四个品牌官网，1158 张具有人工标注，划为158张校准和1000张留出图片。我们保留 Faster R-CNN 和 DeepLabV3，并用服装专用解析模型研究多视图融合和低置信度区域纠错。`,['课程论文要求','data/manifests/web_summary.json','results/benchmark_summary.json']);
}
// 2
{
 const s=add('课程方案与服装解析任务','研究问题',C.paper);
 bullet(s,'课程双模型能够输出什么','Faster R-CNN：人物及部分配饰框\nDeepLabV3：人物区域掩码',.7,1.85);
 bullet(s,'还需要补充什么','上衣、裤子、裙子等服装语义\n服装与皮肤的区别，以及可检验的边界',6.85,1.85);
 txt(s,'研究问题',.75,4.05,11.7,.4,23,C.ochre,true);
 txt(s,'8GB 显存与冻结预训练权重条件下，怎样提高服装区域解析的可用性，并说明每个模块的真实收益？',.75,4.72,11.7,1.2,25,C.ink,true);
 txt(s,'人物框、服装语义掩码、由掩码推导的组件框分别保存。',.75,6.35,11.6,.4,17,C.muted);
 record(s,'课程与任务差异','课件第141至146页给出目标检测示例，第160至163页给出分割示例。通用权重能识别人物，却没有上衣、裤子等完整的服装标签。这里保留课程实现作为对照，再建立服装语义层。特别需要区分人物框与服装组件框，否则输出名称会超过模型实际能力。',['https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.segmentation.deeplabv3_resnet50.html']);
}
// 3
{
 const s=add('五篇近期文献与轻量实现','检索截至 2026 年 11 月 8 日',C.paper);
 const rows=[['文献','时间 / 版本','本项目借鉴'],['GarmentSegAgent','2026.10','受约束的推理阶段纠错'],['CtrlVTON','2026.07','利用目标服装的条件信息'],['SAM 3','2026.03 修订','显式概念语义与定位分工'],['dinov3.seg','2026.03','多尺度与局部细节结合'],['Spectrum','AAAI 2026','区分服装、人体部件和背景']];
 rows[0]=rows[0].map(text=>({text,options:{bold:true,fill:C.sand}}));
 for (const i of [2,4]) rows[i]=rows[i].map(text=>({text,options:{fill:C.stripe}}));
 s.addTable(rows,{x:.75,y:1.8,w:11.8,h:3.85,colW:[3.2,2.5,6.1],fontFace:FONT,fontSize:18,color:C.ink,border:{type:'solid',color:C.rule,pt:.6},margin:[8,10,8,10],autoPage:false,rowH:.6,fill:C.white,bold:false});
 txt(s,'采用思想启发与课程级工程整合。没有复现上述大型模型，也不声称达到其论文性能。',.78,6.05,11.7,.65,19,C.muted);
 record(s,'近期文献','五篇文献覆盖网页服装纠错、视觉条件提示、概念分割、高分辨率推理和细粒度人体服装解析。项目只吸收适合本地条件的问题设计：冻结模型、明确语义、限制纠错，并比较视图融合。商品标题先验比视觉实例提示简单得多，因此不能声称复现CtrlVTON或SAM 3。五篇PDF与版本记录均已保存。',['https://arxiv.org/abs/2610.36506','https://arxiv.org/abs/2607.09362','https://arxiv.org/abs/2511.16719','https://arxiv.org/abs/2603.19531','https://arxiv.org/abs/2508.06032']);
}
// 4
{
 const s=add('官网弱标签与人工标注','数据设计');
 figure(s,'dataset_distribution',.65,1.67,12.03,4.81,'图 1。官网标题类别分布与 Fashionpedia 单图类别数分布');
 txt(s,`官网 ${web.downloaded_unique.toLocaleString('en-US')} 张`,.73,6.59,3.7,.30,17,C.ochre,true);
 txt(s,'人工标注 1,158 张',4.63,6.59,3.8,.30,17,C.ochre,true);
 txt(s,`校准 ${benchmarkSplit.calibration.length} / 留出 ${benchmarkSplit.test.length.toLocaleString('en-US')}`,8.67,6.59,4.0,.30,16,C.muted,false,{align:'right'});
 record(s,'数据设计',`官网图扩至 ${web.downloaded_unique} 张，tentree 和 Colorful Standard 各 ${web.stores.tentree} 张，Organic Basics 和 Kotn 各 ${web.stores.kotn} 张。Fashionpedia 的 ${benchmarkSplit.calibration.length} 张校准图用于选参数，${benchmarkSplit.test.length} 张留出图用于人工标注评价。右图参考 Fashionpedia 论文图 3c，统计九类映射后的单图类别数，${multiple} 张留出图包含至少两类，约占 ${Math.round(100*multiple/descriptors.length)}%。`,['data/manifests/benchmark_split.json','data/manifests/web_summary.json','results/tables/image_descriptors.csv','https://arxiv.org/pdf/2004.12276#page=9']);
}
// 5
{
 const s=add('系统流程与证据来源','系统结构');
 figure(s,'pipeline_mechanism',.65,1.68,12.03,5.16,'图 2。数据来源与服装解析流程');
 record(s,'系统流程','系统保留两条数据证据来源。官网数据用于真实部署和来源差异观察；人工标注数据用于参数校准和留出评价。推理主线从完整图片进入冻结服装模型，再做三视图融合和CAPE细化，最后输出九类服装掩码及组件框。标题先验只出现在网页商品模式。课程双模型独立运行并保存结果。',['src/parser.py','configs/experiment_protocol.json']);
}
// 6
{
 const s=add('CAPE 边缘传播与商品标题先验','实现要点');
 figure(s,'refinement_mechanism',.65,1.69,12.03,4.77,'图 3。置信度门控、边缘传播与商品标题条件');
 txt(s,`校准后采用 λ = ${result.selected_parameters.strength}，σ = ${result.selected_parameters.sigma}，τ = ${result.selected_parameters.threshold}，迭代 ${result.selected_parameters.iterations} 次。`,.74,6.62,11.9,.31,17,C.muted);
 record(s,'机制实现','先将五百一十二像素原图、翻转图和三百八十四像素图的概率恢复到同一坐标后平均。低置信度像素根据相邻RGB颜色与空间距离传播概率，高置信度像素保持不变。标题模式只改变服装类别内部的分配，保持背景概率和服装总概率不变。参数只由校准集选择，测试集不提供标题条件。',['src/parser.py:edge_refine','src/parser.py:product_prior','configs/selected_parameters.json']);
}
// 7
{
 const s=add('留出集总体结果','1,000 张人工标注图片',C.paper);
 const rows=[['方法','前景 IoU','Dice','边界 F1','语义 mIoU'],...['course','segformer','multiview','cape'].map(m=>[({course:'课程人物基线',segformer:'服装单视图',multiview:'多视图融合',cape:'CAPE'})[m],pct(by[m].mean_fg_iou)+'%',pct(by[m].mean_dice)+'%',pct(by[m].mean_boundary_f1)+'%',by[m].macro_garment_iou===null?'不适用':pct(by[m].macro_garment_iou)+'%'])];
 rows[0]=rows[0].map(text=>({text,options:{bold:true,fill:C.sand}}));
 rows[2]=rows[2].map(text=>({text,options:{fill:C.stripe}}));
 rows[4]=rows[4].map(text=>({text,options:{bold:true,fill:C.sage}}));
 s.addTable(rows,{x:.70,y:1.78,w:11.95,h:3.25,colW:[3.5,2.1,2.1,2.1,2.15],fontFace:FONT,fontSize:19,color:C.ink,border:{type:'solid',color:C.rule,pt:.6},margin:[8,10,8,10],rowH:.65,autoPage:false,fill:C.white});
 metric(s,`+${stat.macros.DeltaIoU} pp`,'前景 IoU',.75,5.31,3.8);
 metric(s,`+${stat.macros.SemanticDelta} pp`,'语义 mIoU',4.95,5.31,3.8,C.olive);
 metric(s,`${stat.macros.BoundaryDelta} pp`,'边界 F1',9.15,5.31,3.4,C.terracotta);
 txt(s,`以上为 CAPE 相对单视图的变化。前景 IoU 的 95% 配对区间为 [${stat.macros.DeltaLow}, ${stat.macros.DeltaHigh}] pp。`,.75,6.60,11.9,.28,15,C.muted);
 record(s,'总体结果',`主要指标是逐图服装前景IoU均值。单视图为${pct(by.segformer.mean_fg_iou)}%，CAPE为${pct(by.cape.mean_fg_iou)}%。两者配对变化${pct(paired.mean_difference)}个百分点，置信区间是${pct(paired.ci_low)}到${pct(paired.ci_high)}。${stat.conclusion}课程基线没有服装类别，所以语义mIoU不适用；这不是同标签空间的架构排行榜比较。`,['results/tables/benchmark_summary.csv','results/tables/paired_differences.csv']);
}
// 8
{
 const s=add('逐图变化与推理代价','配对消融');
 figure(s,'paired_improvements',.65,1.65,8.31,5.28,'图 5。全样本逐图配对、差值分布、置信区间和改善方向');
 metric(s,`${paired.images_improved} / ${paired.images_worsened}`,'改善 / 退化，'+paired.images_unchanged+' 张基本不变',9.29,1.95,3.49,C.olive);
 rule(s,9.29,3.26,3.26);
 metric(s,`${stat.macros.LatencyRatio} 倍`,'CAPE 中位推理耗时',9.29,3.63,3.49,C.terracotta);
 txt(s,`单视图 ${by.segformer.median_inference_ms.toFixed(1)} ms\nCAPE ${by.cape.median_inference_ms.toFixed(1)} ms`,9.29,4.82,3.43,.78,17,C.ink,false,{valign:'top'});
 record(s,'消融与代价',`图中 A 和 B 展示全部一千张图片的配对关系与变化分布，C 比较两组平均差及区间，D 统计了 ${paired.images_improved} 张改善、${paired.images_worsened} 张退化和 ${paired.images_unchanged} 张基本不变。${stat.edge_conclusion}单视图和 CAPE 的中位推理时间分别为 ${by.segformer.median_inference_ms.toFixed(1)} 和 ${by.cape.median_inference_ms.toFixed(1)} 毫秒。多视图需要三次前向，CAPE 还增加 CPU 细化。`,['results/tables/per_image_metrics.csv','results/tables/paired_metric_analysis.csv','results/figures/optimized/paired_improvements.png']);
}
// 9
{
 const s=add('效果对比与失败案例','按留出集前景 IoU 变化选样');
 const selected=JSON.parse(fs.readFileSync(path.join(ROOT,'results/tables/qualitative_selection.json'),'utf8')).image_ids;
 const ids=[selected[0],selected[2]];
 const columns = [['input','输入图片'],['gt','人工标注'],['single','单视图'],['cape','CAPE']];
 for (const [j,[,label]] of columns.entries()) {
   txt(s,label,2.69+j*2.52,1.62,2.40,.32,15,C.ink,true,{align:'center'});
   rule(s,2.69+j*2.52,1.99,2.40);
 }
 ids.forEach((id,i)=>{
   const y = 2.06 + i*2.28;
   const change = (imageIoU.get(`${id}:cape`) - imageIoU.get(`${id}:segformer`)) * 100;
   const color = i === 0 ? C.olive : C.terracotta;
   txt(s,i===0?'最大改善':'最大退化',.75,y+.38,1.82,.37,17,color,true);
   txt(s,`${change>=0?'+':''}${change.toFixed(2)} pp`,.75,y+.87,1.82,.39,18,color,true);
   txt(s,`ID ${id}`,.75,y+1.35,1.82,.23,12,C.muted);
   columns.forEach(([suffix,label],j)=>{
     picture(s,`results/qualitative/selected/${id}_${suffix}.png`,2.69+j*2.52,y,2.40,1.98,`${label}，样本 ${id}`);
   });
 });
 rule(s,.75,4.17,11.80);
 txt(s,'pp 表示 CAPE 相对单视图的前景 IoU 变化。完整三组对照见论文图 8。',.75,6.62,11.8,.27,14,C.muted);
 record(s,'效果图','本页显示最大改善和最大退化两例。每行对照输入、人工标注、单视图预测和 CAPE 预测。左侧的数值是同图前景 IoU 的百分点变化。论文图 8 还给出变化中位样本、课程基线和同坐标局部放大。',['results/tables/qualitative_selection.json','results/tables/per_image_metrics.csv','results/figures/optimized/qualitative_comparison.png']);
}
// 10
{
 const s=add('官网部署与标题一致率',`${web.downloaded_unique.toLocaleString('en-US')} 张官网商品图`);
 figure(s,'web_title_consistency',.65,1.73,12.03,4.77,'图 10。整体及分站的商品标题一致率');
 txt(s,'加入标题先验后，一致率衡量预测与输入标题的吻合程度。',.75,6.57,11.85,.33,17,C.muted);
 record(s,'官网部署',`${web.downloaded_unique} 张官网图片全部完成推理。单视图的标题一致率为 ${stat.macros.WebBaseAgreement}%，标题条件模式为 ${stat.macros.WebPriorAgreement}%。按出现的标题类别等权汇总后，分别为 ${stat.macros.WebMacroBase}% 和 ${stat.macros.WebMacroPrior}%。四个品牌的逐站结果见右图。下一步通过官网子集的独立像素标注检验标题条件的实际分割质量。`,['results/tables/web_weak_label_summary.csv','results/tables/web_category_macro.csv','results/web_predictions.jsonl']);
}
// 11
{
 const s=add('可复现交付与当前局限','运行与复核',C.paper);
 bullet(s,'已经保留的证据','5,000 张图片、代码、配置与来源清单\n逐图指标、掩码及失败案例',.75,1.85);
 bullet(s,'需要继续验证的问题','官网商品图的独立像素标注\n同色边界、小配饰和多人实例',6.9,1.85);
 txt(s,'一张图片的演示入口',.75,4.25,11.8,.4,23,C.ochre,true);
 txt(s,'命令行',.80,4.94,1.3,.36,15,C.muted,true);
 txt(s,'python demo.py --input examples/example_1.jpg --course',2.15,4.90,10.2,.54,19,C.ink,false,{fontFace:'Consolas'});
 txt(s,'网页演示',.80,5.77,1.3,.36,15,C.muted,true);
 txt(s,'python app.py',2.15,5.73,4.1,.54,20,C.ink,false,{fontFace:'Consolas'});
 txt(s,'http://127.0.0.1:7860',6.70,5.78,5.7,.36,17,C.muted,false,{fontFace:'Consolas'});
 record(s,'复现与局限','项目把数据、模型、推理、指标和作图分开组织，可以复用缓存，也可以逐阶段重跑。命令行会保存检测解析图、掩码、不确定性图和JSON；本地网页支持上传。现有方法仍是固定类别语义解析，连通组件框不等于成熟实例检测。模型原始训练数据不完全可审计，因此不能断言与评价数据绝对没有历史重叠。',['README.md','demo.py','app.py']);
}
// 12
{
 const s=add('结论与后续研究','课程研究总结',C.linen);
 txt(s,'单视图适合当前的交互演示',.75,1.91,11.8,.66,29,C.ink,true);
 txt(s,`单视图前景 IoU 为 ${stat.macros.BaseIoU}%，中位推理 ${by.segformer.median_inference_ms.toFixed(1)} ms。`,.75,2.83,11.8,.44,21,C.terracotta,true);
 txt(s,stat.conclusion,.75,3.58,11.8,.61,21,C.ink);
 rule(s,.75,4.51,11.82);
 txt(s,'后续验证',.75,4.87,11.8,.4,20,C.ochre,true);
 txt(s,'为官网子集补充独立像素标注，检验标题先验对服装类别和边界的影响。',.75,5.50,11.8,.79,22,C.muted);
 record(s,'总结',`当前交互演示默认使用单视图，留出集前景 IoU 为 ${stat.macros.BaseIoU}%，中位推理用时 ${by.segformer.median_inference_ms.toFixed(1)} 毫秒。${stat.conclusion}下一步是独立标注一组官网商品图，检验标题先验是否改善像素级类别和边界。`,['report/main.tex','literature/文献与创新点.md']);
}
// Full-slide images intentionally occupy their allotted figure area; table cells and
// overlaid image text are native PptxGenJS structures, not unintentional overlap.
for(const s of pptx._slides){
  // Helper 1.2 expects inches; PptxGenJS 4 serializes table-frame coordinates in
  // EMU before writeFile. Normalize only a diagnostic copy, keeping real native
  // table geometry untouched. Package XML and rendered slides are also checked.
  const diagnostic={...s,_slideObjects:s._slideObjects.map(o=>{
    const source=o.data||o.options||{};
    if(Math.max(Number(source.x)||0,Number(source.y)||0,Number(source.w)||0,Number(source.h)||0)<10000)return o;
    const d={...source};for(const k of ['x','y','w','h'])if(typeof d[k]==='number')d[k]/=914400;
    return {...o,type:'table',data:d,options:d};
  })};
  warnIfSlideHasOverlaps(diagnostic,pptx);warnIfSlideElementsOutOfBounds(diagnostic,pptx);
}
async function writeDeck() {
  const zip = await JSZip.loadAsync(await pptx.write({outputType:'nodebuffer'}));
  const contentTypes = await zip.file('[Content_Types].xml').async('string');
  // PptxGenJS 4 lists a master per slide in the content types but writes only one.
  const validContentTypes = contentTypes.replace(
    /<Override PartName="\/(ppt\/slideMasters\/slideMaster\d+\.xml)"[^>]*\/>/g,
    (entry, part) => zip.file(part) ? entry : '',
  );
  zip.file('[Content_Types].xml', validContentTypes);
  const bytes = await zip.generateAsync({type:'nodebuffer', compression:'DEFLATE'});
  fs.mkdirSync(outputDir,{recursive:true});
  fs.writeFileSync(path.join(outputDir,'课程答辩.pptx'),bytes);
  const script = notes.map((n,i)=>`## 第${i+1}页 ${n.title}\n\n${n.text}\n`).join('\n');
  fs.writeFileSync(path.join(outputDir,'讲稿.md'),'# 答辩讲稿\n\n建议总时长8至9分钟，每页约35至50秒。\n\n'+script,'utf8');
}
writeDeck().catch(error=>{
  console.error(error);
  process.exitCode=1;
});
