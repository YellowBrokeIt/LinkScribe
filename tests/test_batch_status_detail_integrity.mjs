async function run(html){
 const cut=(a,b)=>{const i=html.indexOf(a),j=html.indexOf(b,i);if(i<0||j<0)throw Error("missing production function");return html.slice(i,j);};
 const validator=html.includes(" function verifyBatchStatus(")?cut(" function verifyBatchStatus("," function renderBatch("):"";
 const active="a".repeat(32), child="b".repeat(32), other="c".repeat(32);
 const item={id:child,title:"Saved",source:"https://example.org/a",status:"done",stage:"Ready",error:"",warnings:[],library_id:child};
 const good={id:active,status:"done",stage:"Complete",total:1,completed:1,failed:0,with_warnings:0,jobs:[item],failed_sources:[]};
 const bad=[
 ["wrong counts",{...good,completed:0}],
 ["wrong extent",{...good,total:2}],
 ["wrong warning count",{...good,with_warnings:1}],
 ["null row",{...good,jobs:[null]}],
 ["bad row status",{...good,jobs:[{...item,status:"oops"}]}],
 ["wrong record link",{...good,jobs:[{...item,library_id:other}]}],
 ["malformed warning",{...good,jobs:[{...item,warnings:[4]}]}],
 ["duplicate child",{...good,total:2,completed:2,jobs:[item,item]}],
 ["terminal with pending",{...good,completed:0,jobs:[{...item,status:"working",library_id:""}]}],
 ["unrelated retry source",{...good,failed_sources:["https://example.org/other"]}],
 ["invalid stage",{...good,stage:null}],
 ["missing retries",{...good,failed_sources:undefined}]
 ];
 const positives=[["normal",good],["warnings",{...good,with_warnings:1,jobs:[{...item,warnings:["Review source"]}]}],["failed item",{...good,failed:1,jobs:[{...item,status:"error",error:"Unavailable",library_id:""}],failed_sources:[item.source]}],["damaged diagnostic",{...good,status:"error",failed:1,jobs:[{...item,id:"damaged",status:"error",error:"Unreadable",warnings:["Damaged journal"],library_id:""}]}]];
 function env(reply){
  const nodes=new Map(),renders=[],receipts=[],errors=[];
  const factory=new Function("$","readStatus","renderBatch","retryStatus","showStatusUnavailable","showStatus","clearSubmissionReceipt","setWorking","loadSavedBatches","delay", "let batchViewRequest=1,batchLibraryRevision=0,batchRefreshRequest=0,displayedBatch=null,displayedBatchView=1,currentBatch="+JSON.stringify(active)+",tab='library';"+validator+cut(" async function trackBatch("," $(\"copy\").addEventListener")+cut(" async function viewSavedBatch("," async function loadSavedBatches()")+"return {trackBatch,viewSavedBatch,refreshBatchAfterLibraryChange,seed:b=>{displayedBatch=b;}};");
  const $=id=>{if(!nodes.has(id))nodes.set(id,{textContent:"",hidden:false,scrollIntoView(){},querySelectorAll(){return [];}});return nodes.get(id)};
  const api=factory($,async()=>reply,b=>{renders.push(b);$("batch-results").hidden=false;},()=>false,e=>errors.push(String(e)),()=>{},(...args)=>receipts.push(args),()=>{},()=>{},()=>{throw Error("unexpected delay")});
  return {api,$,renders,receipts,errors};
 }
 const checks=[];
 for(const [name,value,valid] of [...bad.map(x=>[...x,false]),...positives.map(x=>[...x,true])]){
  for(const mode of ["active","saved","refresh"]){
   const e=env(value);let pass=false;
   try{
    if(mode==="active"){await e.api.trackBatch(active,1);pass=valid?e.renders.length===1&&e.receipts.length===1:e.renders.length===0&&e.receipts.length===0&&e.errors.length===1;}
    if(mode==="saved"){await e.api.viewSavedBatch(active);pass=valid?e.renders.length===1&&!e.$("saved-batch-status").textContent:e.renders.length===0&&e.$("saved-batch-status").textContent.includes("unavailable");}
    if(mode==="refresh"){e.api.seed(good);await e.api.refreshBatchAfterLibraryChange(child);pass=valid?e.renders.length===1:e.renders.length===0&&e.$("batch-refresh-status").textContent.includes("outdated");}
   }catch(_){}
   checks.push({name:mode+" "+name,pass});
  }
 }
 return checks;
}
import {readFileSync} from "node:fs";
const checks=await run(readFileSync(process.argv[2]||"static/index.html","utf8"));
for(const c of checks)console.log(c.pass?"PASS":"FAIL",c.name);
console.log(checks.filter(c=>c.pass).length+"/"+checks.length+" passed");
if(checks.some(c=>!c.pass))process.exitCode=1;
