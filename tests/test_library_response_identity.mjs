// Run with node tests/test_library_response_identity.mjs
import {readFileSync} from "node:fs";
function make(html, kind, replies, initial={}){
  const cut=(a,b)=>{const s=html.indexOf(a),e=html.indexOf(b,s);if(s<0||e<0)throw Error("Missing production function");return html.slice(s,e);};
  return new Function("kind","replies","initial",`
    const nodes=new Map(),handlers={},errors=[],summaries=[],calls=[],downloads=[],highlightViews=[],warningViews=[];
    function $(id){if(!nodes.has(id))nodes.set(id,{hidden:false,textContent:"",value:"",appendChild(n){this.textContent+=n.textContent||"";},replaceChildren(){this.textContent="";},scrollIntoView(){},addEventListener(e,fn){handlers[id]=fn;}});return nodes.get(id);}
    const document={createElement(){return {textContent:""};}};
    const original={id:"expected",title:"Original",language:"en",method:"whisper",updated_at:1,segments:[{start:0,end:1,text:"Original"}],translations:{},summary:null,highlights:null};
    let editing={...original,...initial},resultJob=null,editorLastSave=null,editorSavedSource=null,editorSession=1,editorRevision=0,editorPage=0,perPage=20,editorDirty=false,editorSaving=false,editorGenerating=false,editorHighlighting=false,tab="upload";
    function confirm(){return true;} function rememberEditorSource(){} function hasAudioReviewRegion(){return true;} function jumpEditorReview(){} function jumpEditorSource(){}
    `+cut(" function updateEditorGenerationControls("," function markEditorDirty(")+` function editorNeedsSavedRefresh(){return !!editorLastSave?.pending;}
    function showEditorPage(){} function renderDownloads(root,path,record){downloads.push({path,record});} function renderWarnings(root,value){warningViews.push(value);} function renderEditorWarnings(){}
    function renderSummary(root,value){if(value)summaries.push(value);} function renderHighlights(root,value){if(root===$("editor-highlights-result"))highlightViews.push(value);} function renderEditorSummary(){} function renderEditorTranslations(){} function addButton(){}
    function showStatus(title,detail){errors.push(detail);} function editorValidationMessage(){return "";}
    function loadLibrary(){} function refreshBatchAfterLibraryChange(){}
    async function readStatus(path){calls.push(["GET",path]);if(!replies.length)throw Error("Unexpected read");return replies.shift();}
    async function api(path,opts){calls.push([opts.method,path]);if(!replies.length)throw Error("Unexpected request");return replies.shift();}
    `+cut(" function highlightSourceMatches("," function renderHighlights(")+cut(" function renderEditorHighlights("," function rememberEditorSource(")+cut(html.includes(" function verifySavedRecord(")?" function verifySavedRecord(":" async function showResults("," async function trackJob(")+cut(" async function openEditor("," $(\"editor-prev\").addEventListener")+cut(html.includes(" function snapshotEnhancementSource(")?" function snapshotEnhancementSource(":" $(\"editor-highlights\").addEventListener"," $(\"editor-delete\").addEventListener")+`
    return {async run(){
      let threw=false,recovered=null,openSummaryEnabled=null;
      if(kind==="open-dirty"){editorDirty=true;editing.title="Unsaved edits";}
      if(kind==="open-stale")editorLastSave={id:"expected",expected:1,receipt:{updated_at:2},pending:false};
      try{
        if(kind==="open-summary"){await openEditor("expected");openSummaryEnabled=!$("editor-generate-summary").disabled;if(openSummaryEnabled)await handlers["editor-generate-summary"]();}
        else if(["open","open-dirty","open-stale"].includes(kind))await openEditor("expected");
        else if(kind==="recover")recovered=jobFromSavedRecord("expected",replies.shift());
        else if(["result","foreign-job","result-supplied"].includes(kind))await showResults({id:"expected",library_id:kind==="foreign-job"?"foreign":"expected",title:"Original",language:"en",method:"whisper",segments:1,preview:"Old speech",warnings:["Old warning"],extras:{summary:kind!=="result-supplied"}},true,kind==="result-supplied"?replies.shift():null);
        else if(kind==="result-race"){
          const newer=replies.shift(),older=replies.shift();let release;
          replies.push(new Promise(resolve=>{release=resolve;}));
          const pending=showResults({id:"expected",library_id:"expected",title:"Old receipt",language:"en",method:"whisper",segments:1,preview:"Old speech",extras:{summary:true}});
          await showResults({id:"expected",library_id:"expected",title:newer.title,language:newer.language,method:newer.method,segments:newer.segments.length,preview:"New receipt",extras:{summary:true}},false,newer);
          release(older);await pending;
        }
        else if(kind==="save"||kind==="save-retry"){await handlers["editor-save"]();if(kind==="save-retry")await handlers["editor-save"]();}
        else await handlers[kind==="highlights"?"editor-highlights":kind==="summary"?"editor-generate-summary":kind==="el"?"editor-generate-el":"editor-generate-en"]();
      }catch(e){threw=true;errors.push(e.message);}
      return {meta:$("result-meta").textContent,preview:$("preview").textContent,warningViews,resultSnapshot:resultJob,openSummaryEnabled,summaryDisabled:!!$("editor-generate-summary").disabled,summaryLabel:$("editor-generate-summary").textContent,id:editing?.id,title:editing?.title,revision:editing?.updated_at,pending:!!editorLastSave?.pending,errors,summaries,calls,downloads,highlightViews,recovered,threw,notes:$("result-actions").textContent,message:$("editor-message").textContent,result:resultJob?.library_id};
    }};
    `)(kind,replies,initial);
}
async function run(html){
 const results=[];
 const source={id:"expected",title:"Original",language:"en",method:"whisper",updated_at:2,segments:[{start:0,end:1,text:"Original"}],summary:{summary:"A summary.",key_points:["A point."],chapters:[{start:0,title:"Start"}]},highlights:{source_segment_count:1,selected_segment_count:1,excerpts:[{start:0,end:1,text:"Original",segment_indices:[0]}]},translations:{en:[{start:0,end:1,text:"Original"}],el:[{start:0,end:1,text:"Αρχικό"}]}};
 const good={id:"expected",title:"Updated",language:"en",method:"whisper",updated_at:2,segments:[{start:0,end:1,text:"Updated"}],summary:{summary:"A confirmed summary.",key_points:[],chapters:[]},highlights:null,translations:{}};
 for(const kind of ["open","result","highlights","generate","save"]){
   const expectedRecord=["highlights","generate"].includes(kind)?source:good;
   for(const [name,reply] of [["valid",expectedRecord],["wrong",{...expectedRecord,id:"foreign",summary:{marker:"foreign"}}],["missing",{...expectedRecord,id:undefined}],["null",null]]){
     const x=await make(html,kind,kind==="save"?[{ok:true,id:"expected",updated_at:2,source_changed:false},reply]:[reply]).run();
     let pass;
     if(kind==="result")pass=name==="valid"?x.summaries.length===1&&x.summaries[0].summary==="A confirmed summary.":x.summaries.length===0&&x.notes.includes("Saved details unavailable");
     else if(name==="valid")pass=x.id==="expected"&&x.title===expectedRecord.title&&x.revision===2&&!x.pending&&!x.threw;
     else pass=x.id==="expected"&&x.title==="Original"&&x.revision===1&&!x.threw&&(/identity could not be confirmed/.test(x.message)||x.errors.some(s=>/identity could not be confirmed/.test(s)))&&(kind!=="save"||x.pending);
     results.push({kind,name,pass,...x});
   }
 }
 const x=await make(html,"foreign-job",[good]).run();results.push({kind:"foreign-job",name:"wrong",pass:x.threw&&x.calls.length===0&&!x.result,...x});
 const receipt={ok:true,id:"expected",updated_at:2,source_changed:false};
 for(const [name,ack,valid] of [
   ["valid unchanged",receipt,true],["valid changed",{...receipt,source_changed:true},true],
   ["wrong identity",{...receipt,id:"foreign"},false],["missing identity",{...receipt,id:undefined},false],
   ["null",null,false],["false success",{...receipt,ok:false},false],["missing success",{...receipt,ok:undefined},false],
   ["string success",{...receipt,ok:"true"},false],["same revision",{...receipt,updated_at:1},false],
   ["older revision",{...receipt,updated_at:0},false],["string revision",{...receipt,updated_at:"2"},false],
   ["boolean revision",{...receipt,updated_at:true},false],["nonfinite revision",{...receipt,updated_at:Infinity},false],
   ["missing revision",{...receipt,updated_at:undefined},false],["missing invalidation flag",{...receipt,source_changed:undefined},false],
   ["string invalidation flag",{...receipt,source_changed:"false"},false]
 ]){
   const x=await make(html,"save",[ack,good]).run();
   const pass=valid?x.title==="Updated"&&x.revision===2&&!x.pending&&x.calls.map(c=>c[0]).join()==="PUT,GET"&&!x.threw:
    x.title==="Original"&&x.revision===1&&!x.pending&&!x.threw&&x.calls.map(c=>c[0]).join()==="PUT"&&x.message.includes("Save not confirmed")&&x.message.includes("may have saved");
   results.push({kind:"save acknowledgement",name,pass,...x});
 }

 for(const kind of ["highlights","generate","el","summary"]){
   const target=kind==="generate"?"en":kind;
   const cases=[
     ["valid",source,true],["same revision",{...source,updated_at:1},false],
     ["old revision",{...source,updated_at:0},false],["missing revision",{...source,updated_at:undefined},false],
     ["string revision",{...source,updated_at:"2"},false],["nonfinite revision",{...source,updated_at:Infinity},false],
     ["changed title",{...source,title:"Foreign source"},false],["changed language",{...source,language:"el"},false],
     ["changed method",{...source,method:"other"},false],["changed source text",{...source,segments:[{...source.segments[0],text:"Other words"}]},false],
     ["changed speaker",{...source,segments:[{...source.segments[0],speaker:"Other speaker"}]},false],
     ["changed timing",{...source,segments:[{...source.segments[0],end:2}]},false],
     ["missing segments",{...source,segments:[]},false],
     ["missing output",target==="highlights"?{...source,highlights:null}:target==="summary"?{...source,summary:null}:{...source,translations:{}},false],
     ["wrong shape",target==="highlights"?{...source,highlights:{source_segment_count:1,excerpts:null}}:target==="summary"?{...source,summary:{summary:null,key_points:[],chapters:[]}}:{...source,translations:{[target]:[{start:0,end:2,text:"wrong timing"}]}},false]
   ];
   for(const [name,reply,valid] of cases){
     const x=await make(html,kind,[reply]).run();
     const pass=valid?x.revision===2&&x.title==="Original"&&!x.threw&&/saved/i.test(x.message):
       x.revision===1&&x.title==="Original"&&!x.threw&&/Reload the saved transcript before retrying/.test(x.message);
     results.push({kind:"enhancement "+target,name,pass,...x});
   }
 }
 // Every enhancement response adopts a complete record, including non-target
 // outputs. A bad optional field must not replace the current saved revision.
 for(const kind of ["highlights","generate","el","summary"]){
   for(const [name,reply] of [
     ["malformed summary chapter",{...source,summary:{...source.summary,chapters:[null]}}],
     ["malformed summary point",{...source,summary:{...source.summary,key_points:[42]}}],
     ["malformed translation text",{...source,translations:{...source.translations,en:[{start:0,end:1,text:null}]}}],
     ["unsupported translation target",{...source,translations:{...source.translations,fr:source.translations.en}}],
     ["misbound highlight text",{...source,highlights:{...source.highlights,excerpts:[{...source.highlights.excerpts[0],text:"Άλλο κείμενο"}]}}],
     ["malformed highlight warnings",{...source,highlights:{...source.highlights,warnings:42}}]
   ]){
     const x=await make(html,kind,[reply]).run();
     results.push({kind:"whole enhancement receipt "+kind,name,pass:x.revision===1&&x.title==="Original"&&!x.threw&&x.downloads.length===0&&x.highlightViews.length===0&&x.message.includes("Reload the saved transcript before retrying"),...x});
   }
   const x=await make(html,kind,[source]).run();
   results.push({kind:"whole enhancement receipt "+kind,name:"valid saved highlight view refreshed",pass:x.revision===2&&!x.threw&&x.errors.length===0&&x.highlightViews.length===1&&x.highlightViews[0]?.excerpts[0].text==="Original",...x});
 }
 // A successful single-output mutation cannot silently erase or change any
 // previously saved non-target output, even when the new record is valid.
 for(const kind of ["highlights","generate","el","summary"]){
   const target=kind==="generate"?"en":kind;
   const initial={summary:source.summary,highlights:source.highlights,translations:{...source.translations}};
   if(target==="summary")initial.summary=null;
   else if(target==="highlights")initial.highlights=null;
   else delete initial.translations[target];
   for(const other of ["en","el","summary","highlights"].filter(value=>value!==target)){
     for(const mode of ["missing","changed"]){
       const reply=JSON.parse(JSON.stringify(source));
       if(other==="summary")reply.summary=mode==="missing"?null:{...reply.summary,summary:"Different draft."};
       else if(other==="highlights")reply.highlights=mode==="missing"?null:{...reply.highlights,warnings:["Different warning."]};
       else if(mode==="missing")delete reply.translations[other];
       else reply.translations[other][0].text="Different / Άλλο";
       const x=await make(html,kind,[reply],initial).run();
       results.push({kind:"retained output "+target,name:mode+" "+other,pass:x.revision===1&&!x.threw&&x.downloads.length===0&&x.highlightViews.length===0&&x.message.includes("Reload the saved transcript before retrying"),...x});
     }
   }
   const reordered=JSON.parse(JSON.stringify(source,(_key,value)=>value&&typeof value==="object"&&!Array.isArray(value)?Object.fromEntries(Object.entries(value).reverse()):value));
   const x=await make(html,kind,[reordered],initial).run();
   results.push({kind:"retained output "+target,name:"preserved with reordered object members",pass:x.revision===2&&!x.threw&&/saved/i.test(x.message),...x});
 }
 // The API contract retains legacy text values, including empty strings.
 for(const kind of ["generate","el"]){
   const target=kind==="generate"?"en":"el";
   const reply={...source,translations:{...source.translations,[target]:[{start:0,end:1,text:""}]}};
   const x=await make(html,kind,[reply]).run();
   results.push({kind:"enhancement "+target,name:"legacy empty target",pass:x.revision===2&&!x.threw&&/saved/i.test(x.message),...x});
 }

 // A successful HTTP/JSON read with the right ID is not a valid saved record
 // if its source cannot be rendered, its revision is invalid, or a derived
 // payload is structurally unsafe. Keep the prior editor or job receipt.
 const invalidRecords=[
   ["missing segments",{...good,segments:undefined}],
   ["empty segments",{...good,segments:[]}],
   ["null segment",{...good,segments:[null]}],
   ["string time",{...good,segments:[{start:"0",end:1,text:"Updated"}]}],
   ["backwards interval",{...good,segments:[{start:2,end:1,text:"Updated"}]}],
   ["negative time",{...good,segments:[{start:-1,end:1,text:"Updated"}]}],
   ["oversize time",{...good,segments:[{start:0,end:604801,text:"Updated"}]}],
   ["nonfinite time",{...good,segments:[{start:0,end:Infinity,text:"Updated"}]}],
   ["invalid text",{...good,segments:[{start:0,end:1,text:null}]}],
   ["invalid speaker",{...good,segments:[{start:0,end:1,text:"Updated",speaker:12}]}],
   ["invalid title",{...good,title:12}],["invalid language",{...good,language:null}],
   ["invalid method",{...good,method:null}],["missing revision",{...good,updated_at:undefined}],
   ["string revision",{...good,updated_at:"2"}],["negative revision",{...good,updated_at:-1}],
   ["nonfinite revision",{...good,updated_at:Infinity}],
   ["missing translations",{...good,translations:undefined}],
   ["invalid translation shape",{...good,translations:[]}],
   ["invalid translation times",{...good,translations:{el:[{start:0,end:2,text:"Ενημέρωση"}]}}],
   ["missing summary",{...good,summary:undefined}],
   ["invalid chapter",{...good,summary:{summary:"Draft",key_points:[],chapters:[null]}}],
   ["invalid highlight shape",{...good,highlights:{}}],
   ["invalid highlight index",{...source,highlights:{...source.highlights,excerpts:[{...source.highlights.excerpts[0],segment_indices:[1]}]}}],
   ["invalid highlight warnings",{...source,highlights:{...source.highlights,warnings:"bad"}}]
 ];
 for(const [name,reply] of invalidRecords){
   for(const kind of ["open-dirty","result","recover","save"]){
     const x=await make(html,kind,kind==="save"?[receipt,reply]:[reply]).run();
     const pass=kind==="open-dirty"?x.title==="Unsaved edits"&&x.revision===1&&!x.threw&&x.errors.some(s=>s.includes("details could not be confirmed")):
       kind==="result"?x.downloads.length===1&&x.summaries.length===0&&x.notes.includes("Saved details unavailable"):
       kind==="recover"?x.threw&&!x.recovered:
       x.title==="Original"&&x.revision===1&&x.pending&&!x.threw&&x.message.includes("could not be refreshed");
     results.push({kind:"saved read "+kind,name,pass,...x});
   }
 }
 const legacy={...good,updated_at:null,summary:{},segments:[
   {start:2,end:3,text:"",speaker:""},{start:0,end:1,text:"Ελληνικά"}]};
 for(const kind of ["open","recover"]){
   const x=await make(html,kind,[legacy]).run();
   results.push({kind,name:"readable legacy order, empty text and null revision",
     pass:kind==="open"?x.title==="Updated"&&x.revision===null&&!x.threw:x.recovered?.segments===2&&!x.threw,...x});
 }
 for(const [name,reply] of [["null revision",{...good,updated_at:null}],["older revision",{...good,updated_at:0}],["between revisions",{...good,updated_at:1.5}]]){
   const x=await make(html,"save",[receipt,reply]).run();
   results.push({kind:"save stale read",name,pass:x.pending&&x.revision===1&&x.title==="Original"&&x.message.includes("could not be refreshed"),...x});
 }
 for(const [name,reply] of [["malformed read",{...good,segments:[]}],["older read",{...good,updated_at:1.5}]]){
   const x=await make(html,"save-retry",[receipt,reply,good]).run();
   results.push({kind:"save retry",name,pass:!x.pending&&x.revision===2&&x.title==="Updated"&&x.calls.map(c=>c[0]).join()==="PUT,GET,GET",...x});
 }
 for(const [name,replies,valid] of [["two stale reads",[{...good,updated_at:1},{...good,updated_at:1}],false],
   ["intermediate stale reads",[{...good,updated_at:1.5},{...good,updated_at:1.5}],false],
   ["fresh second read",[{...good,updated_at:1},good],true]]){
   const x=await make(html,"open-stale",replies).run();
   results.push({kind:"open stale",name,pass:valid?x.revision===2&&x.title==="Updated"&&x.calls.length===2:
     x.revision===1&&x.title==="Original"&&x.calls.length===2&&x.errors.some(s=>s.includes("saved version has not arrived")),...x});
 }

 // The read-only library supports legacy summary={} as missing, and the
 // generation endpoint allows it. Browser actions and exports must agree.
 for(const [name,value,present] of [["legacy empty object",{},false],["null",null,false],["real summary",good.summary,true]]){
   const record={...good,summary:value};
   const open=await make(html,"open",[record]).run();
   results.push({kind:"legacy summary",name:name+" open",pass:open.revision===2&&!open.threw&&open.summaryDisabled===present&&open.summaryLabel===(present?"Summary saved":"Create AI summary & chapters")&&open.downloads.at(-1)?.record.summary===present,...open});
   const recovered=await make(html,"recover",[record]).run();
   results.push({kind:"legacy summary",name:name+" recovery",pass:!recovered.threw&&recovered.recovered?.extras.summary===present,...recovered});
   const shown=await make(html,"result",[record]).run();
   results.push({kind:"legacy summary",name:name+" result",pass:!shown.threw&&shown.downloads.at(-1)?.record.summary===present,...shown});
   const saved=await make(html,"save",[receipt,record]).run();
   results.push({kind:"legacy summary",name:name+" save",pass:!saved.threw&&!saved.pending&&saved.revision===2&&saved.summaryDisabled===present&&saved.downloads.at(-1)?.record.summary===present,...saved});
 }
 for(const value of [{},null]){
   const record={...source,updated_at:1,summary:value,translations:{},highlights:null};
   const reply={...record,updated_at:2,summary:source.summary};
   const x=await make(html,"open-summary",[record,reply]).run();
   results.push({kind:"legacy summary",name:"generate from "+JSON.stringify(value),pass:x.openSummaryEnabled&&x.revision===2&&!x.threw&&x.summaryDisabled&&x.calls.map(c=>c[0]).join()==="GET,POST"&&x.downloads.at(-1)?.record.summary===true,...x});
 }
 // A polling receipt can be older than a real saved library edit. The
 // successful detail GET must supply every visible result field consistently.
 const changed={...good,title:"Νέος τίτλος",language:"el",method:"edited_source",
   segments:[{start:0,end:1,text:"Πρώτο",speaker:"Α"},{start:1,end:3,text:"Δεύτερο"}],
   processing_metadata:{warnings:["New saved warning"]},summary:null};
 for(const [kind,name,record] of [
   ["result","changed source, no remaining outputs",changed],
   ["result","changed source with a summary",{...changed,summary:good.summary}],
   ["result-supplied","already confirmed record with no advertised outputs",changed],
   ["result-supplied","already confirmed record with summary",{...changed,summary:good.summary}]
 ]){
   const x=await make(html,kind,[record]).run();
   const pass=!x.threw&&x.meta==="Νέος τίτλος · el · edited source · 2 segments"&&
     x.preview==="Α: Πρώτο\nΔεύτερο"&&x.warningViews.at(-1)?.[0]==="New saved warning"&&
     x.resultSnapshot?.title===record.title&&x.resultSnapshot?.preview===x.preview&&
     x.resultSnapshot?.extras.summary===!!record.summary&&x.resultSnapshot?.extras.speakers===true&&
     x.downloads.at(-1)?.record.summary===!!record.summary&&x.calls.length===(kind==="result"?1:0);
   results.push({kind:"consistent result snapshot",name,pass,...x});
 }
 // This is the exact normal server edit contract: title/text/speaker change,
 // timestamps, language and method remain, derived outputs are invalidated.
 const edited={...good,title:"Edited title",segments:[{start:0,end:1,text:"Edited speech / Ελληνικά",speaker:"Reader"}],summary:null,processing_metadata:{warnings:[]}};
 const edit=await make(html,"result",[edited]).run();
 results.push({kind:"consistent result snapshot",name:"ordinary committed source edit",pass:!edit.threw&&edit.meta==="Edited title · en · whisper · 1 segments"&&edit.preview==="Reader: Edited speech / Ελληνικά"&&edit.warningViews.at(-1)?.length===0&&edit.downloads.at(-1)?.record.summary===false&&edit.resultSnapshot?.extras.summary===false,...edit});
 const rejected=await make(html,"result",[{...changed,id:"foreign"}]).run();
 results.push({kind:"consistent result snapshot",name:"invalid detail retains original receipt",pass:!rejected.threw&&rejected.preview==="Old speech"&&rejected.resultSnapshot?.title==="Original"&&rejected.warningViews.at(-1)?.[0]==="Old warning"&&rejected.notes.includes("Saved details unavailable"),...rejected});
 const newest={...good,title:"Newest saved title",segments:[{start:0,end:1,text:"Newest saved words"}]};
 const race=await make(html,"result-race",[newest,good]).run();
 results.push({kind:"consistent result snapshot",name:"older deferred request cannot replace newer result",pass:!race.threw&&race.meta.startsWith("Newest saved title")&&race.preview==="Newest saved words"&&race.resultSnapshot?.title==="Newest saved title"&&race.calls.length===1,...race});
 return results;
}
const html=readFileSync(new URL("../static/index.html",import.meta.url),"utf8");
const results=await run(html);
for(const result of results)console.log(JSON.stringify(result));
if(results.some(r=>!r.pass))process.exitCode=1;
