'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const names={top:'上衣',pants:'裤子',skirt:'半裙',dress:'连衣裙',hat:'帽子',bag:'包袋',footwear:'鞋履',scarf:'围巾',belt:'腰带'};
const methods={course:'课程人物基线',segformer:'单视图',multiview:'多视图',cape:'CAPE',cape_prior:'CAPE + 标题'};
const stores={tentree:'tentree',colorfulstandard:'Colorful Standard',organicbasics:'Organic Basics',kotn:'Kotn'};
let data,current,file=null,exampleId=null,busy=false,activeView='compare',blobUrl=null,selectionToken=0,initializing=false;
const percent=v=>(100*Number(v)).toFixed(2)+'%';
async function connectedFetch(url,options){
 try{return await fetch(url,options)}catch(cause){const error=new Error('未连接到本地解析服务。请确认服务正在运行，再点击“重新连接”。');error.code='SERVICE_OFFLINE';throw error}
}
async function request(url,options){
 const response=await connectedFetch(url,options);
 if(!response.ok){let message='服务返回错误（HTTP '+response.status+'），请重试';try{const detail=(await response.json()).detail;if(typeof detail==='string')message=detail}catch{}throw new Error(message)}
 return response.json()
}
function showError(error,prefix=''){status(prefix+error.message,true);$('#reconnect').hidden=error.code!=='SERVICE_OFFLINE'}

function status(message,error=false){$('#status').textContent=message;$('#status').classList.toggle('error',error);if(!error)$('#reconnect').hidden=true}
function navigate(page,updateHash=true){$$('.page').forEach(p=>p.hidden=p.id!==page);$$('.nav').forEach(b=>{const selected=b.dataset.page===page;b.classList.toggle('active',selected);if(selected)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});if(updateHash)location.hash=page;window.scrollTo({top:0,behavior:'instant'})}
$$('[data-page]').forEach(b=>b.onclick=()=>navigate(b.dataset.page));$$('[data-goto]').forEach(b=>b.onclick=()=>navigate(b.dataset.goto));
function view(kind){activeView=kind;$$('.tab').forEach(b=>{const selected=b.dataset.view===kind;b.classList.toggle('active',selected);b.setAttribute('aria-selected',String(selected))});$('#comparison').hidden=kind!=='compare';$('#single-view').hidden=kind==='compare';$('#compare-control').hidden=kind!=='compare';$('#uncertainty-key').hidden=kind!=='uncertainty';if(current&&kind!=='compare')$('#single-view').src=current[kind];$('#legend').hidden=kind==='uncertainty'}
$$('[data-view]').forEach(b=>b.onclick=()=>view(b.dataset.view));
$('#reveal').oninput=e=>{const v=e.target.value;$('#overlay').style.clipPath=`inset(0 0 0 ${v}%)`;$('#divider').style.left=v+'%'};
function showResult(result,title){current=result;$('#zoom').disabled=false;$('#overlay').hidden=false;$('#divider').hidden=false;$('.right-label').hidden=false;$$('.tab').forEach(b=>b.disabled=false);$('#viewer-title').textContent=title;$('#result-meta').textContent=(result.cached?'已保存示例':'本次实际推理')+' · '+(result.method==='cape'?'CAPE':'单视图');$('#original').src=result.input;$('#parsed').src=result.result;$('#download').href=result.download;$('#download').removeAttribute('aria-disabled');$('#class-count').textContent=result.classes.length;$('#coverage').textContent=percent(result.foreground_coverage);$('#resolution').textContent=result.size.join(' × ');const timing=result.timing[result.method==='cape'?'multiview_ms':'base_ms'];$('#latency').textContent=Number.isFinite(timing)?Math.round(timing)+' ms':'—';$('#legend').replaceChildren(...result.classes.map(c=>{const s=document.createElement('span'),i=document.createElement('i');i.style.background=c.color;s.append(i,document.createTextNode(names[c.name]||c.name));return s}));$('#result-note').textContent='组件框来自语义掩码连通区域；前向耗时不含细化、文件读写和页面等待。'+(result.classes.length?'':'当前图像未检出服装前景。');view('compare');$('#reveal').value=50;$('#reveal').dispatchEvent(new Event('input'))}
async function selectExample(id){if(busy)return;const token=++selectionToken;exampleId=id;file=null;$('#image').value='';$('#file-label').textContent='拖入图片，或点击选择';$$('.example').forEach(b=>b.classList.toggle('active',Number(b.dataset.id)===id));status('正在读取示例…');try{const result=await request('/api/example/'+id);if(token!==selectionToken)return;showResult(result,'示例 '+String(id).padStart(2,'0'));status('已载入保存结果，可重新解析当前示例。')}catch(e){showError(e)}}
function chooseFile(chosen){if(busy)return;if(!chosen)return;if(chosen.size>20*1024*1024)return status('图片不能超过20 MB',true);if(!chosen.type.startsWith('image/'))return status('请选择图片文件',true);selectionToken++;file=chosen;exampleId=null;current=null;$('#zoom').disabled=true;if(blobUrl)URL.revokeObjectURL(blobUrl);blobUrl=URL.createObjectURL(chosen);$('#file-label').textContent=chosen.name;$('#viewer-title').textContent='待解析图片';$('#result-meta').textContent='已选择新图片';$('#original').src=blobUrl;$('#overlay').hidden=true;$('#divider').hidden=true;$('#compare-control').hidden=true;$('#download').setAttribute('aria-disabled','true');$$('.example').forEach(b=>b.classList.remove('active'));$$('.tab').forEach(b=>b.disabled=true);$('#single-view').hidden=true;$('#comparison').hidden=false;$('.right-label').hidden=true;$('#legend').replaceChildren();$('#uncertainty-key').hidden=true;$('#result-note').textContent='选择解析模式后运行，结果将显示在此处。';['class-count','coverage','resolution','latency'].forEach(id=>$('#'+id).textContent='—');status('图片已就绪，点击“解析当前图片”。')}
$('#image').onchange=e=>chooseFile(e.target.files[0]);const zone=$('#dropzone');['dragenter','dragover'].forEach(event=>zone.addEventListener(event,e=>{e.preventDefault();zone.classList.add('dragover')}));['dragleave','drop'].forEach(event=>zone.addEventListener(event,e=>{e.preventDefault();zone.classList.remove('dragover')}));zone.addEventListener('drop',e=>chooseFile(e.dataTransfer.files[0]));
$('#method').onchange=e=>$('#method-help').textContent=e.target.value==='cape'?'三视图融合与边界传播；需要更多推理时间。':'默认配置，兼顾前景质量与交互速度。';
$('#download').onclick=e=>{if($('#download').getAttribute('aria-disabled')==='true')e.preventDefault()};
$('#form').onsubmit=async e=>{e.preventDefault();if(busy)return;if(!file&&!exampleId)return status('请先选择一张图片',true);busy=true;$('#processing').hidden=false;$$('select,.example,#submit,#image,.tab').forEach(c=>c.disabled=true);$('#submit').firstChild.textContent='正在解析 ';status('正在调用本地模型，请稍候…');try{let image=file;if(!image){const r=await connectedFetch(`/examples/example_${exampleId}/input.jpg`);if(!r.ok)throw Error('示例图片读取失败');image=new File([await r.blob()],`example_${exampleId}.jpg`,{type:'image/jpeg'})}const form=new FormData();form.append('image',image);form.append('method',$('#method').value);form.append('category',$('#category').value);const result=await request('/predict',{method:'POST',body:form});$('#overlay').hidden=false;$('#divider').hidden=false;$('.right-label').hidden=false;showResult(result,file?file.name:'示例 '+String(exampleId).padStart(2,'0'));status('解析完成，结果与数据可导出。')}catch(error){showError(error,'解析失败：')}finally{busy=false;$('#processing').hidden=true;$$('select,.example,#submit,#image,.tab').forEach(c=>c.disabled=false);if(!current)$$('.tab').forEach(b=>b.disabled=true);$('#submit').firstChild.textContent='解析当前图片 '}};
function bars(target,rows,max,unit){if(!rows.length){$(target).textContent='暂无数据';return}max=Math.max(1,max);$(target).replaceChildren(...rows.map(row=>{const el=document.createElement('div');el.className='bar-row';const label=document.createElement('span');label.textContent=row.label;const track=document.createElement('div');track.className='bar-track';const fill=document.createElement('div');fill.className='bar-fill';fill.style.width=Math.max(0,Math.min(100,row.value/max*100))+'%';track.append(fill);if(row.low!=null){const interval=document.createElement('i');interval.className='interval';interval.style.left=(row.low/max*100)+'%';interval.style.width=((row.high-row.low)/max*100)+'%';interval.title=`95% CI: ${row.low.toFixed(2)}–${row.high.toFixed(2)}${unit}`;track.append(interval)}const value=document.createElement('strong');value.className='bar-value';value.textContent=row.display??(row.value.toFixed(2)+unit);el.append(label,track,value);return el}));const axis=document.createElement('div');axis.className='chart-axis';axis.innerHTML=`<span>0</span><span>${max}${unit}</span>`;$(target).append(axis)}
function benchmark(){const key=$('#metric').value,isTime=key==='median_inference_ms';const rows=data.benchmark.filter(r=>r[key]!=null).map(r=>({label:methods[r.method],value:Number(r[key])*(isTime?1:100),low:key==='mean_fg_iou'?r.fg_iou_ci_low*100:null,high:r.fg_iou_ci_high*100}));bars('#benchmark-chart',rows,isTime?Math.ceil(Math.max(...rows.map(r=>r.value))/100)*100:100,isTime?' ms':'%');$('#metric-note').textContent=isTime?'数值越小越快；包括预处理、前向与后处理。':(key==='mean_fg_iou'?'数值越大越好；细线为95%置信区间，柱形从零开始。':'数值越大越好；柱形从零起点显示，避免夸大小幅差异。')}
function agreement(){bars('#agreement-chart',data.website.filter(r=>r.store===$('#source-filter').value).map(r=>({label:methods[r.method],value:Number(r.weak_title_agreement)*100})),100,'%')}
function renderResearch() {
  const dataset=data.dataset;
  const values={...dataset,benchmark_images:dataset.calibration_images+dataset.held_out_images,
    benchmark_split:`${dataset.calibration_images} 校准 / ${dataset.held_out_images} 留出`,
    total_image_bytes:dataset.total_image_bytes==null?'—':(dataset.total_image_bytes/1e6).toFixed(2)+' MB'};
  $$('[data-value]').forEach(element=>{
    const value=values[element.dataset.value];
    element.textContent=typeof value==='number'?value.toLocaleString():(value??'—');
  });
  $('#metrics-table').replaceChildren();
  for(const result of data.benchmark) {
    const row=document.createElement('tr');
    if(result.method==='cape')row.className='featured';
    row.innerHTML=`<td>${methods[result.method]}</td><td>${percent(result.mean_fg_iou)}</td><td>${percent(result.mean_dice)}</td><td>${percent(result.mean_boundary_f1)}</td><td>${result.macro_garment_iou==null?'不适用':percent(result.macro_garment_iou)}</td><td>${Number(result.median_inference_ms).toFixed(1)} ms</td>`;
    $('#metrics-table').append(row);
  }
  const paired=(data.paired_summary||[]).find(row=>row.comparison==='cape - segformer');
  $('#paired-delta').textContent=paired?(paired.mean_difference*100).toFixed(2)+' 个百分点':'—';
  $('#paired-ci').textContent=paired?`${(paired.ci_low*100).toFixed(2)} 至 ${(paired.ci_high*100).toFixed(2)}`:'—';
  $('#paired-message').textContent=paired?'配对区间用于描述同图差值；应结合边界质量与推理开销判断。':'暂无配对实验结果。';
  const sourceRows=Object.entries(dataset.stores).map(([key,value])=>({label:stores[key]||key,value,display:value.toLocaleString()}));
  bars('#source-chart',sourceRows,Math.max(1,...sourceRows.map(row=>row.value)),' 张');
  $('#category-chart').replaceChildren();
  for(const [name,count] of Object.entries(dataset.categories).sort((a,b)=>b[1]-a[1])) {
    const element=document.createElement('div');element.className='category-item';
    element.innerHTML=`<div><span>${names[name]||name}</span><strong>${count.toLocaleString()}</strong></div><div class="bar-track"><div class="bar-fill" style="width:${count/Math.max(1,dataset.website_images)*100}%"></div></div>`;
    $('#category-chart').append(element);
  }
  if(!Object.keys(dataset.categories).length)$('#category-chart').textContent='暂无类别统计';
  benchmark();agreement();
}

async function initialize() {
  if(initializing)return;
  initializing=true;$('#reconnect').disabled=true;status('正在连接本地服务…');
  try {
    await request('/api/health');
    const [examples,research]=await Promise.all([request('/api/examples'),request('/api/research')]);
    data=research;$('#examples').replaceChildren();
    $('#example-count').textContent=examples.length+' 张';
    for(const example of examples) {
      const button=document.createElement('button');button.className='example';button.dataset.id=example.id;
      button.setAttribute('aria-label','查看'+example.name);
      const image=document.createElement('img');image.src=example.thumbnail;image.alt=example.name;
      button.append(image);button.onclick=()=>selectExample(example.id);$('#examples').append(button);
    }
    if(file)status('本地服务已连接，可以解析当前图片。');
    else if(examples.length)await selectExample(examples.some(item=>item.id===exampleId)?exampleId:examples[0].id);
    else {exampleId=null;status('本地服务已连接，请上传一张图片开始解析。');}
    renderResearch();
    $('#metric').onchange=benchmark;$('#source-filter').onchange=agreement;
    const page=location.hash.slice(1);
    if(['studio','analysis','sources'].includes(page))navigate(page);
  } catch(error) {showError(error,'加载失败：');}
  finally {initializing=false;$('#reconnect').disabled=false;}
}
$('#reconnect').onclick=()=>initialize();
initialize();

window.addEventListener('hashchange',()=>{const page=location.hash.slice(1);if(['studio','analysis','sources'].includes(page))navigate(page,false)});
const dialog=document.createElement('dialog');dialog.className='image-dialog';dialog.setAttribute('aria-label','放大查看解析结果');dialog.innerHTML='<div><strong id="zoom-title">解析结果</strong><button aria-label="关闭放大图">关闭 ×</button></div><img alt="放大的模型解析结果">';document.body.append(dialog);
dialog.querySelector('button').onclick=()=>dialog.close();
dialog.onclick=e=>{if(e.target===dialog)dialog.close()};
$('#zoom').onclick=()=>{if(!current)return;dialog.querySelector('img').src=activeView==='compare'?current.result:current[activeView];$('#zoom-title').textContent=$('#viewer-title').textContent+' / '+({compare:'服装解析',semantic:'语义掩码',uncertainty:'不确定性'}[activeView]);dialog.showModal()};
