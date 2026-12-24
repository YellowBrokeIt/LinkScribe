"use strict";
// Controlled XHR event/clock regression; no native browser network claim.
function run(source){
 const start=source.indexOf(" async function readError("),end=source.indexOf(" // Bound the entire status GET",start);
 if(start<0||end<=start)throw Error("missing production anchors");
 const block=source.slice(start,end);
 const cases=[
 ["idle before first byte",[[120001,"tick"]],"Upload progress timed out",1],
 ["unchanged progress does not extend idle",[[60000,"progress",4],[60000,"progress",4],[60001,"tick"]],"Upload progress timed out",1],
 ["slow advancing upload succeeds",[[100000,"progress",1],[100000,"progress",2],[100000,"sent"],[100000,"headers",200],[14000,"complete",200,'{"id":"abc"}']],"abc",0],
 ["header timeout after send",[[110000,"progress",1],[110000,"sent"],[120001,"tick"]],"Upload acknowledgement headers timed out",1],
 ["repeat send notification does not extend",[[1,"sent"],[119999,"sent"],[2,"tick"]],"Upload acknowledgement headers timed out",1],
 ["response body absolute deadline",[[1,"sent"],[1,"headers",200],[14000,"headers",200],[1001,"tick"]],"Submission acknowledgement timed out",1],
 ["early rejection",[[1,"headers",413],[1,"complete",413,'{"detail":"Too large"}']],"413:Too large",0],
 ["malformed rejection",[[1,"headers",422],[1,"complete",422,"oops"]],"422:HTTP 422",0],
 ["server error",[[1,"headers",503],[1,"complete",503,'{"detail":"Busy"}']],"503:Busy",0],
 ["connection failure",[[1,"error"]],"Upload connection interrupted",0],
 ["external abort",[[1,"abort"]],"Upload connection interrupted",0],
 ["late success after timeout ignored",[[120001,"tick"],[1,"complete",200,'{"id":"abc"}']],"Upload progress timed out",1],
 ["upload progress after headers ignored",[[1,"headers",200],[14000,"progress",5],[1001,"tick"]],"Submission acknowledgement timed out",1],
 ["invalid JSON response",[[1,"headers",200],[1,"complete",200,"oops"]],"invalid JSON",0],
 ["synchronous send failure",[],"send failure",0]
 ];
 return Promise.all(cases.map(async ([name,events,want,aborts])=>{
   let now=0,id=0,instance,fetches=0;const timers=new Map();
   const set=(fn,ms)=>{timers.set(++id,{fn,at:now+ms});return id;};
   const clear=i=>timers.delete(i);
   const advance=ms=>{const target=now+ms;while(true){const next=[...timers].sort((a,b)=>a[1].at-b[1].at)[0];if(!next||next[1].at>target)break;now=next[1].at;timers.delete(next[0]);next[1].fn();}now=target;};
   class Events{constructor(){this.handlers={};}addEventListener(e,fn){(this.handlers[e]??=[]).push(fn);}emit(e,data={}){for(const fn of this.handlers[e]||[])fn(data);}}
   class XHR extends Events{
     constructor(){super();instance=this;this.upload=new Events();this.readyState=0;this.status=0;this.headers={};this.sends=0;this.aborts=0;}
     open(method,url,async){this.method=method;this.url=url;this.async=async;this.readyState=1;}
     setRequestHeader(k,v){this.headers[k]=v;}
     send(body){this.sends++;this.body=body;if(name==="synchronous send failure")throw Error("send failure");}
     abort(){this.aborts++;this.emit("abort");}
   }
   const body={owned:true},opts={method:"POST",headers:{"X-LinkScribe-Submission-Key":"a".repeat(32)},body};
   class Controller{constructor(){this.signal={};}abort(){}}
   const fn=new Function("fetch","AbortController","XMLHttpRequest","setTimeout","clearTimeout",block+"\nreturn submitRequest;")(async()=>{fetches++;throw Error("unexpected fetch");},Controller,XHR,set,clear);
   let outcome;
   const pending=fn("/api/upload",opts,true).then(r=>outcome=r?.id||"invalid",e=>outcome=e.httpStatus?e.httpStatus+":"+e.message:e instanceof SyntaxError?"invalid JSON":e.message);
   for(const [ms,event,a,b] of events){advance(ms);if(!instance)continue;if(event==="progress")instance.upload.emit("progress",{loaded:a});else if(event==="sent")instance.upload.emit("load");else if(event==="headers"){instance.status=a;instance.readyState=2;instance.emit("readystatechange");}else if(event==="complete"){instance.status=a;instance.responseText=b;instance.readyState=4;instance.emit("readystatechange");instance.emit("load");}else if(event!=="tick")instance.emit(event);}
   await pending;
   const pass=outcome===want&&instance?.aborts===aborts&&instance?.sends===1&&instance?.body===body&&instance?.headers["X-LinkScribe-Submission-Key"]===opts.headers["X-LinkScribe-Submission-Key"]&&fetches===0&&timers.size===0;
   return {name,want,outcome,pass};
 }));
}
module.exports=run;
if(require.main===module){const fs=require("node:fs"),path=require("node:path");run(fs.readFileSync(process.argv[2]||path.join(__dirname,"../static/index.html"),"utf8")).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+JSON.stringify(r));if(results.some(r=>!r.pass))process.exitCode=1;}).catch(e=>{console.error(e);process.exitCode=1;});}
