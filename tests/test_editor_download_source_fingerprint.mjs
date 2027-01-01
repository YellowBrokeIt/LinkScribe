// Run with: node tests/test_editor_download_source_fingerprint.mjs
import fs from "node:fs";
import assert from "node:assert/strict";
async function runEditorDownloadChecks(html) {
 const section=(start,end)=>{
   const a=html.indexOf(start),b=html.indexOf(end,a);
   if(a<0||b<=a)throw Error("Production section missing: "+start);
   return html.slice(a,b);
 };
 const scripts=[...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
 for(const script of scripts)new Function(script[1]);
 const helper=section(" function sourceQuery("," function addButton(");
 const open=section(" async function openEditor(", ' $("editor-prev").addEventListener');
 const harness=new Function("record","expected","next",`
   const nodes=new Map();
   const make=()=>({children:[],hidden:true,value:"",appendChild(a){this.children.push(a);},replaceChildren(...a){this.children=a;},scrollIntoView(){}});
   const $=key=>{if(!nodes.has(key))nodes.set(key,make());return nodes.get(key);};
   const document={createElement:()=>make()};
   let editing=null,editorSourceFingerprint=null,editorDirty=false,editorSession=0,editorRevision=0,editorOpeningId=null,editorOpeningRevisionFloor=null,editorLastSave=null,editorPage=0,editorSaving=false,editorGenerating=false,editorHighlighting=false;
   const pendingLibraryDeletes=new Set(),perPage=20,errors=[],requests=[];
   const rememberEditorSource=()=>{},verifySavedRecord=()=>{},editorNeedsSavedRefresh=()=>false,updateEditorGenerationControls=()=>{},renderEditorWarnings=()=>{},renderEditorSummary=()=>{},renderEditorHighlights=()=>{},showEditorPage=()=>{},showStatus=(title,detail)=>errors.push([title,detail]);
   let current=record;
   const readStatus=async path=>{requests.push(path);return current;};
   ${helper}
   ${open}
   return (async()=>{
      await openEditor(record.id,0,null,null,null,null,expected);
      const urls=()=>$("editor-downloads").children.map(a=>a.href);
      const first=urls().slice(),firstErrors=errors.slice();
      let rerender=[];
      if(typeof renderEditorDownloads==="function"&&editing){
        renderEditorDownloads(editing.id,{});rerender=urls().slice();
      }
      if(next){current=next;await openEditor(next.id);}
      return {first,firstErrors,rerender,final:urls(),errors,requests};
   })();`);
 const a="a".repeat(64),b="b".repeat(64),id="1".repeat(32);
 const saved=(fp,idValue=id)=>({id:idValue,source:"https://vimeo.com/1",title:"Original",segments:[{start:0,end:1,text:"hello"}],summary:{summary:"a"},translations:{en:[{}],el:[{}]},highlights:{},updated_at:1,...(fp===undefined?{}:{source_fingerprint:fp})});
 const allBound=(urls,fp,count)=>urls.length===count&&urls.every(url=>url.endsWith("?source_fingerprint="+fp));
 const tests=[
  ["independent library open binds all 17 formats",async()=>allBound((await harness(saved(a),null,null)).first,a,17)],
  ["batch/live open binds all 17 formats",async()=>allBound((await harness(saved(a),a,null)).first,a,17)],
  ["legacy response retains known fingerprint",async()=>allBound((await harness(saved(undefined),a,null)).first,a,17)],
  ["legacy independent response remains usable",async()=>{const r=await harness(saved(undefined),null,null);return r.first.length===17&&r.first.every(u=>!u.includes("?"));}],
  ["malformed fingerprint does not open",async()=>{const r=await harness(saved("invalid"),null,null);return r.first.length===0&&r.firstErrors.length===1;}],
  ["conflicting fingerprint does not open",async()=>{const r=await harness(saved(b),a,null);return r.first.length===0&&r.firstErrors.length===1;}],
  ["rerender after enhancement invalidation stays bound",async()=>allBound((await harness(saved(a),null,null)).rerender,a,5)],
  ["opening a different recording updates fingerprint",async()=>allBound((await harness(saved(a),null,saved(b,"2".repeat(32)))).final,b,17)],
  ["all six editor rendering sites use bound helper",async()=>[...html.matchAll(/renderEditorDownloads\(id,/g)].length===7],
  ["save refresh retains captured fingerprint",async()=>html.includes("fingerprint:editorSourceFingerprint")&&html.includes("+sourceQuery(operation.fingerprint)")&&html.includes("verifyEditorSourceFingerprint(saved,operation.fingerprint)")],
 ];
 const results=[];
 for(const [name,fn] of tests){try{results.push({name,pass:!!await fn()})}catch(e){results.push({name,pass:false,error:String(e)})}}
 return results;
}
const results=await runEditorDownloadChecks(fs.readFileSync(new URL("../static/index.html",import.meta.url),"utf8"));
for(const result of results)console.log(result.pass?"PASS":"FAIL",result.name,result.error??"");
assert.ok(results.every(result=>result.pass),"Editor download source binding regression");
