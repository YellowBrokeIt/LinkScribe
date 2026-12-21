/* Execute exact production result renderer and tracker with controlled GETs. */
"use strict";
async function run(html){
  const block=html.slice(html.indexOf(" async function showResults("),html.indexOf(" function renderBatch("));
  if(!block.includes("async function trackJob("))throw Error("Production functions missing");
  const id="a".repeat(32), other="b".repeat(32);
  const missing=()=>Object.assign(Error("Job expired or not found."),{httpStatus:404});
  const transient=()=>Object.assign(Error("Connection lost"),{statusRetryable:true});
  const library="/api/library/"+id, live="/api/jobs/"+id;
  const record={id,title:"Saved test",language:"el",method:"whisper_audio",
    segments:[{text:"Καλημέρα",speaker:"Speaker 1"},{text:"Second"}],
    translations:{en:[],el:[]},summary:{summary:"draft"},highlights:{},processing_metadata:{warnings:["Saved warning"]}};
  const done={id,status:"done",library_id:id,title:"Live",language:"el",method:"audio",segments:2,preview:"Live",extras:{}};
  const harness=new Function("id","read","other",block+`
    let currentJob=id,resultJob=null;
    const calls=[],nodes={},downloads=[],statuses=[],warnings=[],clears=[],working=[],summary=[],highlights=[];
    const $=key=>nodes[key]??=( {hidden:true,textContent:"",replaceChildren(){},scrollIntoView(){},appendChild(){}} );
    const document={createElement(){return {}}};
    const showStatus=(...a)=>statuses.push(a);
    const setWorking=x=>working.push(x);
    const clearSubmissionReceipt=(...a)=>clears.push(a);
    const renderDownloads=(nav,root,record)=>downloads.push({root,record});
    const renderWarnings=(nav,value)=>warnings.push(value);
    const renderSummary=(nav,value)=>summary.push(value);
    const renderHighlights=(nav,value)=>highlights.push(value);
    const addButton=()=>{};
    const openEditor=()=>{};
    const delay=async()=>{};
    const readStatus=async url=>{calls.push(url);return read(url,()=>{currentJob=other;});};
    const retryStatus=(error,failures)=>!!error.statusRetryable&&failures<=2;
    const showStatusUnavailable=(error,kind)=>{statuses.push(["unavailable",error.message,kind]);setWorking(false);};
    return {track:()=>trackJob(id),refresh:()=>showResults({...resultJob},false),state:()=>({calls,nodes,downloads,statuses,warnings,clears,working,summary,highlights,currentJob,resultJob})};
  `);
  const assert=(ok,message)=>{if(!ok)throw Error(message);};
  const checks=[
    ["normal live result uses its durable saved download root",async()=>{
      const h=harness(id,async()=>done,other);await h.track();const s=h.state();
      assert(s.calls.join()===live&&s.downloads[0].root===library&&s.clears.length===1,"normal live path");
    }],
    ["unbound or foreign library identity does not change the download root",async()=>{
      for(const library_id of [null,other]){
        const h=harness(id,async()=>({...done,library_id}),other);await h.track();
        assert(h.state().downloads[0].root===live,"unbound/foreign download root");
      }
    }],
    ["expired completed job recovers exact library row",async()=>{
      const h=harness(id,async url=>{if(url===live)throw missing();return record;},other);
      await h.track();const s=h.state();
      assert(s.calls.join()===live+","+library&&s.clears.length===1&&s.currentJob===null,"recovery did not complete");
      assert(s.nodes.preview.textContent==="Speaker 1: Καλημέρα\nSecond","preview not preserved");
      assert(s.warnings[0][0]==="Saved warning"&&s.statuses[0][0]==="Saved transcript recovered","warning/status");
      assert(s.downloads.every(x=>x.root===library)&&s.downloads.at(-1).record.translation.join()==="en,el","durable downloads");
      assert(s.summary.at(-1)===record.summary&&s.highlights.at(-1)===record.highlights,"saved details");
      await h.refresh();assert(h.state().downloads.at(-1).root===library,"refresh changed download root");
    }],
    ["unknown job and missing library remain uncertain",async()=>{
      const h=harness(id,async()=>{throw missing();},other);await h.track();const s=h.state();
      assert(s.calls.join()===live+","+library&&s.clears.length===0&&s.statuses.at(-1)[0]==="unavailable","missing was treated as saved");
    }],
    ["wrong library identity never displayed",async()=>{
      const h=harness(id,async url=>{if(url===live)throw missing();return {...record,id:other};},other);
      await h.track();const s=h.state();
      assert(s.calls.length===2&&!s.resultJob&&s.clears.length===0&&s.statuses.at(-1)[0]==="unavailable","foreign record accepted");
    }],
    ["temporary fallback outage is retried using existing policy",async()=>{
      let n=0;const h=harness(id,async url=>{if(url===live)throw missing();if(++n===1)throw transient();return record;},other);
      await h.track();const s=h.state();
      assert(s.calls.join()===[live,library,live,library].join()&&s.clears.length===1,"fallback retry failed");
    }],
    ["superseded lookup cannot clear another receipt",async()=>{
      const h=harness(id,async(url,supersede)=>{if(url===live)throw missing();supersede();return record;},other);
      await h.track();const s=h.state();
      assert(s.currentJob===other&&s.clears.length===0&&!s.resultJob,"stale lookup displayed");
    }],
    ["non-404 live failure does not read library",async()=>{
      const h=harness(id,async()=>{throw Object.assign(Error("Bad request"),{httpStatus:400});},other);
      await h.track();const s=h.state();
      assert(s.calls.join()===live&&!s.resultJob&&s.clears.length===0,"non-404 fallback");
    }],
    ["recovered preview is bounded",async()=>{
      const h=harness(id,async url=>{if(url===live)throw missing();return {...record,segments:[{text:"α".repeat(12000)}]};},other);
      await h.track();assert(h.state().nodes.preview?.textContent.length===11000,"preview not bounded");
    }]
  ];
  const results=[];
  for(const [name,fn] of checks){try{await fn();results.push({name,pass:true});}catch(error){results.push({name,pass:false,error:error.message});}}
  return results;
}
module.exports=run;
if(require.main===module){
  const html=require("node:fs").readFileSync(require("node:path").join(__dirname,"../static/index.html"),"utf8");
  run(html).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+r.name+(r.error?": "+r.error:""));if(results.some(r=>!r.pass))process.exitCode=1;});
}
