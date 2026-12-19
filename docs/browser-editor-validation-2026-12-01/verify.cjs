// Run: node docs/browser-editor-validation-2026-12-01/verify.cjs [static/index.html]
// Executes actual inline editor handlers with a simulated DOM and API; not Chromium.
const fs=require("node:fs");
async function verify(html){
  const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
  const between=(a,b)=>{const start=html.indexOf(a),end=html.indexOf(b,start);assert(start>=0&&end>start,"source markers missing");return html.slice(start,end)};
  const code=between(" function "+(html.includes("function rememberEditorSource")?"rememberEditorSource":"markEditorDirty")," async function showResults")
     +between(" async function openEditor"," $(\"editor-prev\").addEventListener")
     +between(" $(\"editor-highlights\").addEventListener"," $(\"editor-delete\").addEventListener");
  const factory=new Function("env",[
    'const {$,api}=env;const perPage=30;let editing=null,editorPage=0,editorSession=0,editorRevision=0,editorSaving=false,editorDirty=false,editorSavedSource=null,tab="library",resultJob=null;',
    'const confirm=()=>true;const renderDownloads=()=>{},renderWarnings=()=>{},renderHighlights=()=>{},showEditorPage=()=>{},loadLibrary=()=>{},showResults=async()=>{},showStatus=()=>{};',
    code,
    'return {openEditor, editText:(i,text)=>{editing.segments[i].text=text;markEditorDirty()}, editTitle:title=>{$("edit-title").value=title;$("edit-title").listeners.input()}, save:()=>$("editor-save").listeners.click(), highlights:()=>$("editor-highlights").listeners.click()};'
  ].join("\n"));
  const clone=x=>JSON.parse(JSON.stringify(x));
  const make=(title,texts)=>({id:"test",title,segments:texts.map(text=>({text})),updated_at:1});
  const run=(record)=>{
    const elements={},state={record:clone(record),puts:0,body:null,duringPut:null};
    const $=id=>elements[id]??(elements[id]={value:"",textContent:"",hidden:true,listeners:{},addEventListener(name,fn){this.listeners[name]=fn},scrollIntoView(){}});
    const api=async(url,options)=>{
      if(options?.method==="POST")return clone(state.record);
      if(options?.method!=="PUT")return clone(state.record);
      const body=JSON.parse(options.body);state.puts++;state.body=body;
      if(body.title!==state.record.title&&!body.title.trim())throw Error("Title must be 1–180 characters.");
      if(body.segments.some((s,i)=>s.text!==state.record.segments[i].text&&!s.text.trim()))throw Error("Invalid segment text or speaker label.");
      state.record={...state.record,title:body.title,segments:body.segments,updated_at:state.record.updated_at+1};
      if(state.duringPut){const cb=state.duringPut;state.duringPut=null;cb()}
      return {updated_at:state.record.updated_at,source_changed:true};
    };
    return {...factory({$,api}),state,message:()=>$("editor-message").textContent};
  };
  const tests=[
    ["ordinary blank title",async()=>{const e=run(make("Original",["spoken"]));await e.openEditor("test");e.editTitle("");await e.save();assert(e.message()==="A title is required."&&e.state.puts===0,"blank title must fail locally");}],
    ["ordinary blank segment",async()=>{const e=run(make("Original",["spoken"]));await e.openEditor("test");e.editText(0," ");await e.save();assert(e.message()==="Every segment needs text."&&e.state.puts===0,"blank text must fail locally");}],
    ["unchanged legacy values",async()=>{const title="Long\n"+"γ".repeat(480),e=run(make(title,[" ","α".repeat(25000),"spoken"]));await e.openEditor("test");e.editText(2,"corrected");await e.save();assert(e.state.puts===1&&e.state.body.title===title&&e.state.body.segments[0].text===" "&&e.state.body.segments[1].text.length===25000,"legacy values were lost");}],
    ["legacy blank changed",async()=>{const e=run(make("Original",[" "]));await e.openEditor("test");e.editText(0,"");await e.save();assert(e.message()==="Every segment needs text."&&e.state.puts===0,"changed blank must fail");}],
    ["unchanged legacy blank title",async()=>{const e=run(make(" ",["spoken"]));await e.openEditor("test");e.editText(0,"corrected");await e.save();assert(e.state.puts===1&&e.state.body.title===" ","unchanged legacy title must be retained");}],
    ["baseline refreshed after successful save",async()=>{const e=run(make("Original",[" "]));await e.openEditor("test");e.editText(0,"corrected");await e.save();e.editText(0," ");await e.save();assert(e.state.puts===1&&e.message()==="Every segment needs text.","saved baseline must update");}],
    ["baseline refreshed while newer edit is in flight",async()=>{const e=run(make("Original",[" "]));await e.openEditor("test");e.editText(0,"corrected");e.state.duringPut=()=>e.editText(0," ");await e.save();assert(e.message().includes("Your newer edits"),"newer edit message lost");await e.save();assert(e.state.puts===1&&e.message()==="Every segment needs text.","baseline not updated for earlier save");}],
    ["reopen refreshes baseline",async()=>{const e=run(make("Original",[" "]));await e.openEditor("test");e.state.record=make("Different",["spoken"]);await e.openEditor("test");e.editText(0," ");await e.save();assert(e.state.puts===0&&e.message()==="Every segment needs text.","stale baseline after reopen");}],
    ["highlight refresh updates baseline",async()=>{const e=run(make("Original",[" "]));await e.openEditor("test");e.state.record=make("Different",["spoken"]);await e.highlights();e.editText(0," ");await e.save();assert(e.state.puts===0&&e.message()==="Every segment needs text.","stale baseline after highlights");}]
  ];
  const results=[];
  for(const [name,fn] of tests){try{await fn();results.push({name,pass:true})}catch(e){results.push({name,pass:false,error:e.message})}}
  return results;
}
if(require.main===module)verify(fs.readFileSync(process.argv[2]||"static/index.html","utf8")).then(results=>{console.log(JSON.stringify(results,null,2));if(results.some(r=>!r.pass))process.exitCode=1;});
module.exports=verify;
