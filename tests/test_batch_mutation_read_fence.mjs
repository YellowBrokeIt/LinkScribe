// Controlled status responses; executes exact production functions with DOM stubs.
// Run: node tests/test_batch_mutation_read_fence.mjs
import {readFileSync} from "node:fs";
function make(html){const cut=(a,b)=>html.slice(html.indexOf(a),html.indexOf(b,html.indexOf(a)));return new Function(cut(" let batchViewRequest=0,"," let editorSession=")+`let tab="library",currentBatch="active"; const requests=[],renders=[],receipts=[],working=[],nodes=new Map();
 function $(id){if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"",scrollIntoView(){}});return nodes.get(id);}
 function readStatus(path){return new Promise(resolve=>requests.push({path,resolve}));}
 function renderBatch(batch){displayedBatch=batch;displayedBatchView=batchViewRequest;$("batch-results").hidden=false;renders.push(batch.stage);}
 function loadSavedBatches(){} function showStatus(){} function clearSubmissionReceipt(){receipts.push(1);} function setWorking(v){working.push(v);}
 function retryStatus(){return false;} function showStatusUnavailable(e){throw e;} function delay(){throw Error("unexpected delay");}
 `+cut(" async function trackBatch("," $(\"copy\").addEventListener")+cut(" async function viewSavedBatch("," async function loadSavedBatches()")+`return {requests,renders,receipts,working,viewSavedBatch,startActive:()=>trackBatch("active",batchViewRequest),refreshBatchAfterLibraryChange};`)()}
async function check(html,active,mutate){let h=make(html);let p=active?h.startActive():h.viewSavedBatch("old");if(mutate)await h.refreshBatchAfterLibraryChange("record");const reply=(i,stage)=>h.requests[i].resolve({id:active?"active":"old",stage,status:"done",total:1,completed:1,failed:0,jobs:[{id:"record",library_id:"record"}]});reply(0,mutate?"stale":"fresh");for(let j=0;j<20;j++)await Promise.resolve();let interim={renders:[...h.renders],requests:h.requests.length,receipts:h.receipts.length};if(h.requests.length===2){reply(1,"fresh");await p}else await p;return {active,mutate,interim,final:h.renders,pass:mutate?interim.renders.length===0&&interim.requests===2&&interim.receipts===0&&h.renders.join()==="fresh":h.requests.length===1&&h.renders.join()==="fresh"}}
const html=readFileSync(new URL("../static/index.html",import.meta.url),"utf8");
for(const [active,mutate] of [[false,true],[true,true],[false,false],[true,false]]){const result=await check(html,active,mutate);console.log(JSON.stringify(result));if(!result.pass)process.exitCode=1;}
