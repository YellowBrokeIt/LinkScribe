const fs=require('node:fs');
const path=require('node:path');
async function regression(html) {
 const section=(start,end)=>{let a=html.indexOf(start),b=html.indexOf(end,a);if(a<0||b<a)throw Error('missing source');return html.slice(a,b);};
 const source=section(' async function readError(',' const delay=')+section(' function renderEditorWarnings(',' function sourceTime(')+section(' function highlightSourceMatches(',' function highlightStillAvailable(')+section(' function verifySavedRecord(',' async function showResults(')+section(' async function openEditor(',' $("editor-prev").addEventListener')+section(' $("editor-save").addEventListener',' $("editor-delete").addEventListener');
 const results=[];
 function check(b,m){if(!b)throw Error(m);}
 function harness(modes) {
  const handlers={},nodes={},requests=[],deadlines=[],statuses=[],warningViews=[];
  const old={id:'a',title:'old',language:'en',method:'asr',updated_at:1,segments:[{start:0,end:1,text:'original'}],translations:{en:[{start:0,end:1,text:'original'}]},summary:{summary:'old',key_points:[],chapters:[]},highlights:{source_segment_count:1,selected_segment_count:1,excerpts:[{start:0,end:1,text:'original',segment_indices:[0]}]},processing_metadata:{warnings:['old warning']}};
  const next={...old,title:'new',updated_at:2,segments:[{start:0,end:1,text:'changed'}],translations:{},summary:null,highlights:null,processing_metadata:{warnings:['fresh warning']}};
  let copy=x=>JSON.parse(JSON.stringify(x));
  const $=id=>nodes[id]??(nodes[id]={hidden:false,disabled:false,textContent:'',addEventListener:(type,fn)=>handlers[id]=fn,scrollIntoView(){}});
  class Controller {constructor(){this.signal={listeners:[],addEventListener:(type,fn)=>this.signal.listeners.push(fn)};}abort(){for(const f of this.signal.listeners)f();}}
  const fetch=async(url,options)=>{
   requests.push(options.method||'GET');
   if(options.method==='PUT')return {ok:true,json:async()=>({ok:true,id:'a',updated_at:2,source_changed:true})};
   const mode=modes.shift();
   if(!mode)throw Error('unexpected GET');
   const stall=()=>new Promise((resolve,reject)=>options.signal?.addEventListener('abort',()=>reject(Error('aborted'))));
   if(mode==='headers')return stall();
   if(mode==='body')return {ok:true,json:stall};
   return {ok:true,json:async()=>copy(mode==='old'?old:mode==='invalid'?{...next,translations:{en:[{}]}}:next)};
  };
  const globals={$,fetch,AbortController:Controller,TypeError,encodeURIComponent,setTimeout:(fn,ms)=>{deadlines.push(ms);return setTimeout(fn,2);},clearTimeout,confirm:()=>true,showStatus:(...args)=>statuses.push(args),renderDownloads:()=>{},renderWarnings:(target,warnings,onReview)=>warningViews.push({target,warnings,onReview}),renderEditorSummary:()=>{},renderEditorHighlights:()=>{},renderHighlights:()=>{},renderEditorTranslations:()=>{},showEditorPage:()=>{},jumpEditorSource:()=>{},jumpEditorReview:()=>{},updateEditorGenerationControls:()=>{},rememberEditorSource:()=>{},editorValidationMessage:()=>null,loadLibrary:()=>{},refreshBatchAfterLibraryChange:()=>{},showResults:async()=>{},old:copy(old)};
  const run=new Function(...Object.keys(globals),`let editing=old,editorDirty=true,editorSaving=false,editorGenerating=false,editorHighlighting=false,editorSession=1,editorRevision=1,editorLastSave=null,editorPage=0,perPage=10,tab="upload",resultJob=null;function editorNeedsSavedRefresh(){return !!editorLastSave?.pending;} ${source}\nreturn {openEditor, state:()=>({editing,editorDirty,editorSaving,editorLastSave}), stale:()=>{editorLastSave={id:'a',expected:1,pending:false};},};`)(...Object.values(globals));
  return {run,handlers,nodes,requests,deadlines,statuses,warningViews};
 }
 function refreshedWarnings(h){
  check(h.warningViews.length===1,'wrong warning refresh count');
  const view=h.warningViews[0];
  check(view.target===h.nodes['editor-warnings'],'wrong warning target');
  check(view.warnings?.join()==='fresh warning','stale warning');
  check(typeof view.onReview==='function','missing review navigation callback');
  check(h.statuses.length===0,'unexpected open error');
 }
 async function bounded(p){let t;try{return await Promise.race([p,new Promise((_,reject)=>{t=setTimeout(()=>reject(Error('hung')),50);})]);}finally{clearTimeout(t);}}
 const cases=[
  ...['headers','body'].map(mode=>[`${mode} stall opening editor`,async()=>{const h=harness([mode]);await bounded(h.run.openEditor('a'));check(h.statuses[0]?.[0]==='Cannot open transcript','missing error');check(h.run.state().editing.updated_at===1,'draft replaced');check(h.warningViews.length===0,'warnings changed after failed read');check(h.deadlines.join()==='15000','deadline missing');}]),
  ['stale reopen followed by stalled refresh',async()=>{const h=harness(['old','body']);h.run.stale();await bounded(h.run.openEditor('a'));check(h.statuses[0]?.[0]==='Cannot open transcript','missing error');check(h.run.state().editing.updated_at===1,'draft replaced');check(h.warningViews.length===0,'warnings changed after failed read');check(h.deadlines.join()==='15000,15000','deadline missing');}],
  ...['headers','body'].map(mode=>[`${mode} stall after confirmed save; retry GET only`,async()=>{const h=harness([mode,'new']);await bounded(h.handlers['editor-save']());check(h.run.state().editorLastSave.pending,'receipt lost');check(!h.run.state().editorSaving,'save locked');check(h.nodes['editor-message'].textContent.includes('Saved on disk'),'wrong message');check(h.nodes['editor-save'].disabled===false,'save disabled');check(h.nodes['editor-highlights'].disabled===true,'derived controls enabled');check(h.warningViews.length===0,'warnings changed before refresh');await bounded(h.handlers['editor-save']());check(h.requests.join()==='PUT,GET,GET','duplicate write');check(h.run.state().editing.updated_at===2,'not refreshed');check(!h.run.state().editorLastSave.pending,'pending not cleared');refreshedWarnings(h);check(h.nodes['editor-message'].textContent.startsWith('Saved.'),'missing save success');check(h.deadlines.join()==='15000,15000','deadline missing');}]),
  ['successful save unchanged',async()=>{const h=harness(['new']);await bounded(h.handlers['editor-save']());check(h.requests.join()==='PUT,GET','unexpected write');check(h.run.state().editing.updated_at===2,'not refreshed');check(!h.run.state().editorLastSave.pending,'pending not cleared');refreshedWarnings(h);check(h.nodes['editor-message'].textContent.startsWith('Saved.'),'missing save success');}],
  ['invalid refreshed record retains editor',async()=>{const h=harness(['invalid']);await bounded(h.run.openEditor('a'));check(h.statuses[0]?.[0]==='Cannot open transcript','missing validation error');check(h.run.state().editing.updated_at===1,'invalid record replaced editor');check(h.warningViews.length===0,'warnings changed after invalid read');}],
  ['successful open unchanged',async()=>{const h=harness(['new']);await bounded(h.run.openEditor('a'));check(h.run.state().editing.updated_at===2,'not opened');refreshedWarnings(h);check(h.nodes['editor-message'].textContent==='','unexpected open message');}]
 ];
 for(const [name,fn] of cases){try{await fn();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}
 return results;
}
regression(fs.readFileSync(process.env.LINKSCRIBE_EDITOR_SOURCE||path.join(__dirname,'../static/index.html'),'utf8')).then(results=>{for(const r of results) console.log(r);if(results.some(r=>!r.pass))process.exitCode=1;}).catch(e=>{console.error(e);process.exitCode=1;});
