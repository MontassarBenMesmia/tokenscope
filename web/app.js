'use strict';
const $ = id => document.getElementById(id);
const fmt = (x, digits=1) => x == null ? '—' : x.toLocaleString('en-US',{maximumFractionDigits:digits});
const node = (tag, text, parent, cls='') => {
  const el=document.createElement(tag);
  el.textContent=text;
  el.className=cls;
  parent.append(el);
  return el;
};
let sets=[], tasks=[], level=1;
function table(id, headers, rows, selected=-1) {
  const target=$(id);
  target.replaceChildren();
  const t=target.tagName==='TABLE'?target:node('table','',target);
  const h=node('tr','',t);
  headers.forEach(x=>node('th',x,h));
  rows.forEach((row,i)=>{
    const tr=node('tr','',t,i===selected?'selected':'');
    row.forEach(x=>node('td',x,tr));
  });
}
function draw() {
  const idx=Number($('model').value);
  const {data,path}=sets[idx];
  const {meta,runs}=data;
  const run=runs.find(r=>r.concurrency===level)||runs[0];
  level=run.concurrency;
  const s=run.summary;
  const rate=Math.max(0,Number($('rate').value)||0);
  $('subtitle').textContent=meta.platform+' · '+meta.cpu+' · '+s.requests+' requests · '+meta.started.slice(0,10);
  $('raw').href=path;
  for (const name of ['levels','chart','resources','cards','log']) $(name).replaceChildren();
  for(const r of runs) {
    const c=r.concurrency, active=c===level?'active':'';
    const btn=node('button',c,$('levels'),active);
    btn.setAttribute('aria-pressed',String(c===level));
    btn.onclick=()=>{level=c;draw()};
    const bar=node('div','', $('chart'),'bar');
    node('strong',c+'×',bar);
    node('em','',node('span','',bar),active).style.width=(100*r.summary.tps/Math.max(1,...runs.map(a=>a.summary.tps)))+'%';
    node('b',fmt(r.summary.tps,2),bar);
  }
  for (const [name,value,unit] of [
    ['Output throughput',fmt(s.tps,2),'tokens / second'],
    ['First text · p50',fmt(s.ttft_ms.p50),'milliseconds'],
    ['Completion rate',fmt(s.rps,2),'requests / second'],
    ['Exact match',s.correct+' / '+s.graded,(s.requests-s.success)+' transport errors']
  ]) {
    const box=node('div','',$('cards'),'card');
    node('small',name,box);node('div',value,box,'number');node('small',unit,box);
  }
  table('lat',['Metric','p50','p95','p99'],[['TTFT',s.ttft_ms],['ITL estimate',s.itl_ms],['End to end',s.latency_ms]].map(([k,v])=>[k,...['p50','p95','p99'].map(q=>fmt(v[q]))]));
  for(const [label,key] of [['Mean CPU','cpu_pct'],['Peak RAM','cpu_mib'],['Mean GPU','gpu_pct'],['Peak VRAM','gpu_mib']]){
    const box=node('div','',$('resources'));
    node('small',label,box);
    node('b',s[key]==null?'—':fmt(s[key])+(key.endsWith('pct')?'%':' MiB'),box);
  }
  table('comparison',['Runtime','Tokens/s','p95 TTFT (ms)','Exact match','USD / 1M output'],sets.map(set=>{
    const a=set.data.runs.find(r=>r.concurrency===level)?.summary;
    return a?[set.title,fmt(a.tps,2),fmt(a.ttft_ms.p95),a.correct+'/'+a.graded,a.tokens?fmt(rate*a.seconds/3600*1e6/a.tokens,3):'—']:[set.title,'—','—','—','—'];
  }),idx);
  run.rows.forEach((r,i)=>{
    const [prompt,key]=tasks[r.task];
    const kind=r.correct===null?'Ungraded':r.correct?'Passed':'Misses';
    if($('filter').selectedIndex && $('filter').value!==kind)return;
    const details=node('details','',$('log'));
    node('summary',(i+1)+' · '+(r.error||kind)+' · '+prompt,details);
    node('small',fmt(r.latency_ms)+' ms · '+fmt(r.tokens)+' tokens · Expected '+(key??'open response'),details);
    node('pre',r.text||r.error,details);
  });
}
async function get(path){
  const res=await fetch(path);
  if(!res.ok)throw Error(path);
  return res.json();
}
async function init(){
  tasks=await get('tasks.json');
  const manifest=await get('runs.json');
  sets=await Promise.all(manifest.map(async item=>({...item,data:await get(item.path)})));
  sets.forEach((s,i)=>node('option',s.title,$('model')).value=i);
  ['model','rate','filter'].forEach(id=>$(id).oninput=draw);
  draw();
}
init().catch(e=>{$('subtitle').textContent='Unable to load run data. Serve the web bundle over HTTP. '+e.message});
