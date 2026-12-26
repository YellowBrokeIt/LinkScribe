// Run with node tests/test_library_response_identity.mjs
import {readFileSync} from "node:fs";
function make(html, kind, replies){
  const cut=(a,b)=>{const s=html.indexOf(a),e=html.indexOf(b,s);if(s<0||e<0)throw Error("Missing production function");return html.slice(s,e);};
  return new Function("kind","replies",`
    const nodes=new Map(),handlers={},errors=[],summaries=[],calls=[];
    function $(id){if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"",value:"",appendChild(n){this.textContent+=n.textContent||"";},replaceChildren(){this.textContent="";},scrollIntoView(){},addEventListener(e,fn){handlers[id]=fn;}});return nodes.get(id);}
    const document={createElement(){return {textContent:""};}};
    const original={id:"expected",title:"Original",language:"en",method:"whisper",updated_at:1,segments:[{start:0,end:1,text:"Original"}],translations:{},summary:null,highlights:null};
    let editing={...original},resultJob=null,editorLastSave=null,editorSavedSource=null,editorSession=1,editorRevision=0,editorPage=0,perPage=20,editorDirty=false,editorSaving=false,editorGenerating=false,editorHighlighting=false,tab="upload";
    function confirm(){return true;} function rememberEditorSource(){} function hasAudioReviewRegion(){return true;} function jumpEditorReview(){} function jumpEditorSource(){}
    function updateEditorGenerationControls(){} function editorNeedsSavedRefresh(){return !!editorLastSave?.pending;}
    function showEditorPage(){} function renderDownloads(){} function renderWarnings(){} function renderEditorWarnings(){}
    function renderSummary(root,value){if(value)summaries.push(value);} function renderHighlights(){} function renderEditorSummary(){} function renderEditorTranslations(){} function addButton(){}
    function showStatus(title,detail){errors.push(detail);} function editorValidationMessage(){return "";}
    function loadLibrary(){} function refreshBatchAfterLibraryChange(){}
    async function readStatus(path){calls.push(["GET",path]);if(!replies.length)throw Error("Unexpected read");return replies.shift();}
    async function api(path,opts){calls.push([opts.method,path]);if(!replies.length)throw Error("Unexpected request");return replies.shift();}
    `+cut(" async function showResults("," // A single-job acknowledgement")+cut(" async function openEditor("," $(\"editor-prev\").addEventListener")+cut(" $(\"editor-highlights\").addEventListener"," $(\"editor-delete\").addEventListener")+`
    return {async run(){
      let threw=false;
      try{
        if(kind==="open")await openEditor("expected");
        else if(kind==="result"||kind==="foreign-job")await showResults({id:"expected",library_id:kind==="foreign-job"?"foreign":"expected",title:"Original",language:"en",method:"whisper",segments:1,extras:{summary:true}});
        else if(kind==="save")await handlers["editor-save"]();
        else await handlers[kind==="highlights"?"editor-highlights":"editor-generate-en"]();
      }catch(e){threw=true;errors.push(e.message);}
      return {id:editing?.id,title:editing?.title,revision:editing?.updated_at,pending:!!editorLastSave?.pending,errors,summaries,calls,threw,notes:$("result-actions").textContent,message:$("editor-message").textContent,result:resultJob?.library_id};
    }};
    `)(kind,replies);
}
async function run(html){
 const results=[];
 const good={id:"expected",title:"Updated",language:"en",method:"whisper",updated_at:2,segments:[{start:0,end:1,text:"Updated"}],summary:{marker:"expected"},highlights:null,translations:{}};
 for(const kind of ["open","result","highlights","generate","save"]){
   for(const [name,reply] of [["valid",good],["wrong",{...good,id:"foreign",summary:{marker:"foreign"}}],["missing",{...good,id:undefined}],["null",null]]){
     const x=await make(html,kind,kind==="save"?[{updated_at:2,source_changed:false},reply]:[reply]).run();
     let pass;
     if(kind==="result")pass=name==="valid"?x.summaries.length===1&&x.summaries[0].marker==="expected":x.summaries.length===0&&x.notes.includes("Saved details unavailable");
     else if(name==="valid")pass=x.id==="expected"&&x.title==="Updated"&&x.revision===2&&!x.pending&&!x.threw;
     else pass=x.id==="expected"&&x.title==="Original"&&x.revision===1&&!x.threw&&(/identity could not be confirmed/.test(x.message)||x.errors.some(s=>/identity could not be confirmed/.test(s)))&&(kind!=="save"||x.pending);
     results.push({kind,name,pass,...x});
   }
 }
 const x=await make(html,"foreign-job",[good]).run();results.push({kind:"foreign-job",name:"wrong",pass:x.threw&&x.calls.length===0&&!x.result,...x});
 return results;
}
const html=readFileSync(new URL("../static/index.html",import.meta.url),"utf8");
const results=await run(html);
for(const result of results)console.log(JSON.stringify(result));
if(results.some(r=>!r.pass))process.exitCode=1;
