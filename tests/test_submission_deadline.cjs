"use strict";
const assert=require("node:assert/strict");
const http=require("node:http");
const fs=require("node:fs");
const path=require("node:path");
const {once}=require("node:events");

// Execute the exact inline production request helpers over native HTTP/Fetch.
// Accelerate only the 15-second deadline, not the network or response parsing.
async function run(source){
  const start=source.indexOf(" async function readError(");
  const end=source.indexOf(" // Bound the entire status GET",start);
  assert.ok(start>=0&&end>start,"production request helper anchors");
  const block=source.slice(start,end);
  const timers=new Set();
  const arm=(fn,ms)=>{assert.equal(ms,15000);const t=setTimeout(fn,150);timers.add(t);return t;};
  const disarm=t=>{clearTimeout(t);timers.delete(t);};
  const request=new Function("fetch","AbortController","setTimeout","clearTimeout",block+"\nreturn typeof submitRequest==='function'?submitRequest:api;")(fetch,AbortController,arm,disarm);
  const hits=[];
  const server=http.createServer((req,res)=>{
    hits.push([req.method,req.url]);req.resume();
    const [mode,kind]=req.url.slice(1).split("/");
    const status=kind==="rejection"||kind==="error-body"?422:200;
    const body=status===422?JSON.stringify({detail:"Invalid input"}):JSON.stringify({id:"ab".repeat(16)});
    const headers=()=>res.writeHead(status,{"Content-Type":"application/json"});
    if(kind==="headers"){
      setTimeout(()=>{if(!res.destroyed){headers();res.end(body);}},450);
    }else if(kind==="body"||kind==="error-body"){
      headers();res.write(body.slice(0,5));
      setTimeout(()=>{if(!res.destroyed)res.end(body.slice(5));},450);
    }else{headers();res.end(body);}
  });
  server.listen(0,"127.0.0.1");await once(server,"listening");
  const base="http://127.0.0.1:"+server.address().port;
  const tests=[
    ["link/headers","timeout"],["batch/headers","timeout"],
    ["link/body","timeout"],["batch/body","timeout"],
    ["upload/headers","success"],["upload/body","timeout"],
    ["upload/error-body","timeout"],["link/error-body","timeout"],
    ["link/success","success"],["batch/success","success"],["upload/success","success"],
    ["link/rejection","rejection"],["upload/rejection","rejection"]
  ];
  const results=[];
  try{
    for(const [route,want] of tests){
      let outcome;
      try{const r=await request(base+"/"+route,{method:"POST",body:"test"},route.startsWith("upload/"));outcome=r?.id==="ab".repeat(16)?"success":"invalid";}
      catch(e){outcome=e.message==="Submission acknowledgement timed out"&&!e.httpStatus?"timeout":e.httpStatus===422&&e.message==="Invalid input"?"rejection":String(e);}
      const count=hits.filter(([method,url])=>method==="POST"&&url==="/"+route).length;
      results.push({route,want,outcome,posts:count,timers:timers.size,pass:outcome===want&&count===1&&timers.size===0});
    }
  }finally{server.closeAllConnections();server.close();}
  return results;
}
module.exports=run;
if(require.main===module){
  const source=fs.readFileSync(process.argv[2]||path.join(__dirname,"../static/index.html"),"utf8");
  run(source).then(results=>{for(const r of results)console.log((r.pass?"PASS ":"FAIL ")+JSON.stringify(r));if(results.some(r=>!r.pass))process.exitCode=1;}).catch(e=>{console.error(e);process.exitCode=1;});
}
