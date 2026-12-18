const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const path=require('node:path');
const html=fs.readFileSync(process.env.LINKSCRIBE_RESULT_SOURCE||path.join(__dirname,'../static/index.html'),'utf8');
function section(start,end){const a=html.indexOf(start), b=html.indexOf(end,a);assert(a>=0&&b>a);return html.slice(a,b);}
const source=section(' async function readError(', ' const delay=')+section(' async function showResults(', ' function renderBatch(');
const job={id:'j',library_id:'saved-j',status:'done',title:'Owned',language:'en',method:'local',segments:1,preview:'Original text',extras:{summary:true,highlights:true}};
function harness(mode){
 const nodes=new Map(), deadlines=[], requests=[], receipts=[], statuses=[];
 const node=()=>({hidden:true,textContent:'',children:[],replaceChildren(){this.children=[];},appendChild(n){this.children.push(n);},scrollIntoView(){}});
 const $=id=>{if(!nodes.has(id))nodes.set(id,node());return nodes.get(id);};
 let working=true, aborted=false, resolveDetail;
 const detailStarted=new Promise(resolve=>{resolveDetail=resolve;});
 const context=vm.createContext({$,document:{createElement:node},AbortController,TypeError,Response,encodeURIComponent,
   setTimeout:(fn,ms)=>{deadlines.push(ms);return setTimeout(fn,30);},clearTimeout,
   fetch:async(url,options)=>{requests.push(url);if(url==='/api/jobs/j')return new Response(JSON.stringify(job));
     resolveDetail();if(mode==='ok')return new Response(JSON.stringify({summary:{summary:'Saved summary'},highlights:{text:'Saved highlight'},segments:[]}));
     if(mode==='error')return new Response('{}',{status:503});
     const wait=()=>new Promise((resolve,reject)=>{options.signal?.addEventListener('abort',()=>{aborted=true;reject(new Error('aborted'));},{once:true});});
     if(mode==='body')return {ok:true,json:wait};return wait();},
   renderDownloads:(n,root,data)=>{n.data=data;},renderWarnings:()=>{},addButton:(n,text)=>{n.children.push({textContent:text});},
   renderSummary:(n,data)=>{n.data=data;},renderHighlights:(n,data)=>{n.data=data;},openEditor:()=>{},
   showStatus:(title)=>statuses.push(title),clearSubmissionReceipt:(...args)=>receipts.push(args),setWorking:value=>{working=value;},
   retryStatus:()=>false,showStatusUnavailable:()=>{working=false;statuses.push('unavailable');},delay:async()=>{},
 });
 vm.runInContext('let resultJob=null,currentJob="j";'+source,context);
 return {$,deadlines,requests,receipts,statuses,detailStarted,working:()=>working,aborted:()=>aborted,run:()=>vm.runInContext('trackJob("j")',context),retire:()=>vm.runInContext('resultJob=null;$("results").hidden=true;',context)};
}
async function bounded(p){let timer;try{return await Promise.race([p,new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('completion hung')),250);})]);}finally{clearTimeout(timer);}}
for(const mode of ['headers','body','error','ok'])test(`completed job, optional details ${mode}`,async()=>{
 const h=harness(mode),done=h.run();await h.detailStarted;
 // A successful job must expose the original preview/downloads before optional hydration.
 assert.equal(h.$('results').hidden,false);assert.equal(h.$('preview').textContent,'Original text');
 await bounded(done);assert.equal(h.working(),false);assert.deepEqual(h.receipts,[['j','job']]);assert.deepEqual(h.statuses,['Transcript created']);
 assert.deepEqual(h.requests,['/api/jobs/j','/api/library/saved-j']);assert.deepEqual(h.deadlines,[15000,15000]);
 if(mode==='ok'){assert.equal(h.$('summary-result').data.summary,'Saved summary');assert.equal(h.$('highlights-result').data.text,'Saved highlight');assert.equal(h.$('result-actions').children.length,1);}
 else {assert.equal(h.$('downloads').data.summary,true);assert.match(h.$('result-actions').children.at(-1).textContent,/details unavailable/i);if(mode!=='error')assert.equal(h.aborted(),true);}
});
test('retired result is not reopened or annotated by a late detail failure',async()=>{
 const h=harness('body'),done=h.run();await h.detailStarted;h.retire();await bounded(done);assert.equal(h.$('results').hidden,true);assert.equal(h.$('result-actions').children.length,1);
});
