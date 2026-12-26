import {readFileSync} from "node:fs";
import assert from "node:assert/strict";

export async function runRestoreTests(html){
 const begin=' $("library-restore-btn").addEventListener("click",async()=>{';
 const finish=' $("diagnostics-btn").addEventListener';
 const i=html.indexOf(begin),j=html.indexOf(finish,i);
 if(i<0||j<0)throw Error("restore handler not found");
 const declaration=" let libraryRestorePending=false;";
 const code=(html.slice(0,i).endsWith(declaration+"\n")?declaration+"\n":"")+html.slice(i,j);
 const ok={ok:true,total:3,imported:2,already_present:1};
 function fixture(reply,options={}){
   const file={name:"backup.zip"};
   let handler,posts=0,refresh=0,confirmations=0;
   const nodes={"library-restore-btn":{disabled:false,addEventListener:(event,fn)=>{handler=fn;}},
     "library-restore-file":{files:options.noFile?[]:[file],value:"backup.zip",disabled:false},
     "library-feedback":{textContent:""}};
   class Form {set(k,v){if(k!=="file"||v!==file)throw Error("wrong file");}}
   const api=async(url,request)=>{
     posts++;
     if(url!=="/api/library/restore"||request.method!=="POST")throw Error("wrong request");
     if(options.failure)throw options.failure;
     return typeof reply==="function"?await reply():reply;
   };
   const load=async()=>{refresh++;if(options.refreshFail)throw Error("refresh failed");};
   new Function("$","confirm","FormData","api","loadLibrary",code)(id=>nodes[id],
     ()=>{confirmations++;return !options.cancel;},Form,api,load);
   return {run:()=>handler(),state:()=>({posts,refresh,confirmations,value:nodes["library-restore-file"].value,
     button:nodes["library-restore-btn"].disabled,input:nodes["library-restore-file"].disabled,
     message:nodes["library-feedback"].textContent})};
 }
 const tests=[];
 function test(name,fn){tests.push([name,fn]);}
 function check(value){if(!value)throw Error("assertion failed");}
 function settled(s){check(!s.button&&!s.input);}
 for(const [name,receipt] of [["valid",ok],["empty",{ok:true,total:0,imported:0,already_present:0}],
    ["duplicates",{ok:true,total:3,imported:0,already_present:3}]]){
   test(name,async()=>{const f=fixture(receipt);await f.run();const s=f.state();
     check(s.posts===1&&s.refresh===1&&s.value===""&&s.message.startsWith("Restore complete:"));settled(s);});
 }
 for(const [name,receipt] of [["null",null],["false",false],["missing status",{total:3,imported:2,already_present:1}],
   ["negative status",{...ok,ok:false}],["string count",{...ok,imported:"2"}],["boolean count",{...ok,already_present:true}],
   ["negative count",{...ok,imported:-1}],["fraction",{...ok,imported:1.5}],["nonfinite",{...ok,total:Infinity}],
   ["unsafe",{ok:true,total:2**53,imported:2**53,already_present:0}],["mismatched total",{...ok,total:4}],
   ["imported exceeds total",{...ok,imported:4}],["missing total",{ok:true,imported:2,already_present:1}]]){
   test(name,async()=>{const f=fixture(receipt);await f.run();const s=f.state();
     check(s.posts===1&&s.refresh===0&&s.value==="backup.zip"&&s.message.startsWith("Restore outcome could not be confirmed:"));settled(s);});
 }
 for(const status of [400,403,409,413,422,408,500,502,504,undefined]){
   test("HTTP "+status,async()=>{const e=Object.assign(Error("test error"),{httpStatus:status});
     const f=fixture(null,{failure:e});await f.run();const s=f.state();
     check(s.posts===1&&s.refresh===0&&s.value==="backup.zip"&&s.message.startsWith(
       [400,403,409,413,422].includes(status)?"Restore rejected:":"Restore outcome could not be confirmed:"));settled(s);});
 }
 test("cancel",async()=>{const f=fixture(ok,{cancel:true});await f.run();const s=f.state();check(s.posts===0&&s.confirmations===1);settled(s);});
 test("no file",async()=>{const f=fixture(ok,{noFile:true});await f.run();const s=f.state();check(s.posts===0&&s.confirmations===0&&s.message.startsWith("Select"));settled(s);});
 test("refresh failure is not failed import",async()=>{const f=fixture(ok,{refreshFail:true});await f.run();const s=f.state();
   check(s.posts===1&&s.refresh===1&&s.value===""&&s.message.startsWith("Restore complete:")&&s.message.includes("refresh failed"));settled(s);});
 test("duplicate in-flight request",async()=>{let resolve;const shared=new Promise(r=>resolve=r);const f=fixture(()=>shared);
   const first=f.run();const pending=f.state();const second=f.run();resolve(ok);await first;
   // Do not await a duplicate unresolved parent request.
   if(f.state().posts===1)await second;
   check(pending.button&&pending.input&&f.state().posts===1&&f.state().confirmations===1);settled(f.state());});
 test("manual retry after uncertain outcome",async()=>{let calls=0;const f=fixture(()=>++calls===1?null:ok);
   await f.run();const before=f.state();await f.run();const after=f.state();
   check(before.value==="backup.zip"&&after.posts===2&&after.refresh===1&&after.value==="");settled(after);});
 const results=[];
 for(const [name,fn] of tests){try{await fn();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}
 return results;
}

const results=await runRestoreTests(readFileSync(new URL("../static/index.html",import.meta.url),"utf8"));
for(const item of results)console.log(item.pass?"PASS":"FAIL",item.name,item.error||"");
assert.equal(results.filter(x=>x.pass).length,results.length);
