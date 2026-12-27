import {readFileSync} from "node:fs";
import assert from "node:assert/strict";

export async function runRestoreRefreshIntegration(html){
  const start=html.indexOf(" let libraryQuery=");
  const end=html.indexOf(" async function viewSavedBatch",start);
  const a=html.indexOf(" let libraryRestorePending=");
  const b=html.indexOf(' $("diagnostics-btn").addEventListener',a);
  if([start,end,a,b].some(i=>i<0))throw Error("production functions missing");
  const source=html.slice(start,end)+html.slice(a,b);
  const tests=[];
  for(const kind of ["success","empty","network failure","invalid JSON structure","superseded by successful search","superseded by failed search","manual refresh failure"]){
    let handler,posts=0,gets=0,resolve,entered;
    const pending=new Promise(r=>resolve=r),started=new Promise(r=>entered=r);
    function element(){return {textContent:"",value:"",hidden:false,disabled:false,children:[],
      append(...items){this.children.push(...items);},appendChild(item){this.children.push(item);},
      replaceChildren(...items){this.children=items;this.textContent="";},addEventListener(type,fn){handler=fn;}};}
    const nodes=Object.fromEntries(["library-search","library-more","library-items","library-page-message","library-restore-btn","library-restore-file","library-feedback"].map(id=>[id,element()]));
    nodes["library-restore-file"].files=[{name:"backup.zip"}];nodes["library-restore-file"].value="backup.zip";
    class Form{set(){}}
    class Params{constructor(values){this.values=values;}set(k,v){this.values[k]=v;}toString(){return Object.entries(this.values).map(([k,v])=>k+"="+encodeURIComponent(v)).join("&");}}
    const page={items:[{id:"00000000000000000000000000000001",title:"Restored",language:"el",created_at:1,preview:"κείμενο"}],next_cursor:null};
    const api=async(url,request)=>{
      if(url==="/api/library/restore"){
        posts++;return {ok:true,total:1,imported:1,already_present:0};
      }
      if(!url.startsWith("/api/library?"))throw Error("unexpected request");
      gets++;
      if(kind==="network failure"||kind==="manual refresh failure")throw Error("offline");
      if(kind==="invalid JSON structure")return {};
      if(kind==="empty")return {items:[],next_cursor:null};
      if(kind.startsWith("superseded")&&gets===1){entered();return pending;}
      if(kind==="superseded by failed search")throw Error("new search failed");
      return page;
    };
    const load=new Function("$","confirm","FormData","api","document","addButton","openEditor","URLSearchParams",
      source+"\nreturn loadLibrary;")(id=>nodes[id],()=>true,Form,api,{createElement:element},()=>{},()=>{},Params);
    try{
      const assertThat=(ok,msg)=>{if(!ok)throw Error(msg);};
      if(kind==="manual refresh failure"){
        const result=await load();
        assertThat(result===false,"manual refresh did not report failure");
        assertThat(posts===0&&!nodes["library-more"].disabled&&nodes["library-items"].textContent.includes("offline"),"manual failure UI incorrect");
      }else{
        const work=handler();
        if(kind.startsWith("superseded")){
          await started;
          nodes["library-search"].value="new";
          await load();
          resolve(page);
        }
        await work;
        const feedback=nodes["library-feedback"].textContent;
        const uncertain=!["success","empty"].includes(kind);
        assertThat(feedback.startsWith("Restore complete:"),"confirmed import lost");
        assertThat(feedback.includes("Library refresh could not be confirmed")===uncertain,"incorrect refresh confirmation: "+feedback);
        assertThat(posts===1&&nodes["library-restore-file"].value===""&&!nodes["library-restore-btn"].disabled&&!nodes["library-restore-file"].disabled,"restore receipt/retry state incorrect");
        assertThat(!nodes["library-more"].disabled,"pagination left disabled");
        if(kind==="success")assertThat(nodes["library-items"].children.length===1,"restored row not rendered");
        if(kind==="empty")assertThat(nodes["library-items"].textContent.includes("No saved"),"empty result lost");
        if(kind==="superseded by failed search")assertThat(nodes["library-items"].textContent.includes("new search failed"),"stale response overwrote newer failure");
      }
      tests.push({kind,pass:true});
    }catch(e){tests.push({kind,pass:false,error:e.message});}
  }
  return tests;
}

const results=await runRestoreRefreshIntegration(readFileSync(new URL("../static/index.html",import.meta.url),"utf8"));
for(const test of results)console.log(test.pass?"PASS":"FAIL",test.kind,test.error||"");
assert.equal(results.filter(t=>t.pass).length,results.length);
