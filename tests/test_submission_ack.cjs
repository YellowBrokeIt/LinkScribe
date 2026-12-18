// Execute the actual acknowledgement and submit-handler source with controlled transport.
function harness(source, responses, initialTab='link') {
  function extract(a,b) {const i=source.indexOf(a), j=source.indexOf(b,i);if(i<0||j<0)throw Error('Missing source anchor');return source.slice(i,j);}
  const elements=new Map(), statuses=[], calls=[], tracking=[], confirmations=[];
  let handler, allow=false;
  const $=id=>{if(!elements.has(id))elements.set(id,{value:'',checked:false,disabled:false,hidden:false,textContent:'',files:[]});return elements.get(id);};
  $('consent').checked=true;$('url').value='https://example.test/video';$('batch-urls').value='https://example.test/video';$('file').files=[{name:'a.wav'}];
  const form={addEventListener:(type,fn)=>{if(type==='submit')handler=fn;}};
  const fetch=async (url,options)=>{calls.push({url,method:options.method});if(!responses.length)throw Error('Unexpected request');return await responses.shift()();};
  const crypto={getRandomValues:bytes=>bytes.fill(17)};
  const readStatus=async()=>{throw Object.assign(Error('no receipt'),{httpStatus:404});};
  const confirm=message=>{confirmations.push(message);return allow;};
  class FormData {set(){}}
  const showStatus=(title,detail)=>statuses.push({title,detail});
  const setWorking=flag=>{$('submit').disabled=flag;};
  const showStatusUnavailable=e=>{showStatus('Status unavailable',e.message);setWorking(false);};
  const trackJob=async id=>{tracking.push(['job',id]);setWorking(false);};
  const trackBatch=async id=>{tracking.push(['batch',id]);setWorking(false);};
  const code=extract(' let tab=',' let editorSession=')+'\n'+extract(' async function readError(',' // Bound the entire status GET')+'\n'+extract(' form.addEventListener("submit"',' let libraryQuery=')+'\nreturn {select:value=>{tab=value;}};';
  const controller=new Function('$','form','fetch','confirm','FormData','showStatus','setWorking','showStatusUnavailable','trackJob','trackBatch','crypto','readStatus',code)($,form,fetch,confirm,FormData,showStatus,setWorking,showStatusUnavailable,trackJob,trackBatch,crypto,readStatus);
  controller.select(initialTab);
  return {submit:()=>handler({preventDefault(){}}),calls,tracking,statuses,confirmations,select:controller.select,allow:()=>{allow=true;},working:()=>$('submit').disabled};
}
const response=(status,body)=>async()=>({ok:status>=200&&status<300,status,json:async()=>{if(body instanceof Error)throw body;return body;}});
const success=()=>response(200,{id:'confirmed-id'});
const check=(condition,message)=>{if(!condition)throw Error(message);};
async function run(source) {
  const tests=[];
  for(const [name,first] of [
    ['lost headers',async()=>{throw new TypeError('connection lost');}],
    ['lost response body',response(200,new TypeError('terminated'))],
    ['malformed complete acknowledgement',response(200,new SyntaxError('invalid JSON'))],
    ['missing job ID',response(200,{})],
    ['server error',response(500,{detail:'server error'})],
    ['request timeout response',response(408,{detail:'timeout'})],
  ]) tests.push([name,async()=>{
    const h=harness(source,[first,success()]);
    await h.submit();
    check(h.calls.length===1,'no automatic POST replay');
    check(h.tracking.length===0,'must not track unknown ID');
    check(h.statuses.at(-1).title==='Submission not confirmed','must warn of ambiguous acknowledgement');
    check(h.statuses.at(-1).detail.includes('may already be processing'),'must explain possible processing');
    check(!h.working(),'must release controls');
    h.select('batch');await h.submit();
    check(h.confirmations.length===1&&h.calls.length===1,'cancelled confirmation must prevent next POST across tabs');
    h.allow();await h.submit();
    check(h.calls.length===2&&h.tracking[0]?.[0]==='batch','explicit confirmation permits new submission');
  }]);
  tests.push(['definite 422 rejection',async()=>{
    const h=harness(source,[response(422,{detail:'invalid media'}),success()]);
    await h.submit();check(h.statuses.at(-1).title==='Could not start','definite rejection message');
    await h.submit();check(h.confirmations.length===0&&h.calls.length===2,'known rejection may be corrected and resubmitted');
  }]);
  for(const tab of ['link','upload','batch'])tests.push(['normal '+tab,async()=>{
    const h=harness(source,[success()],tab);await h.submit();
    check(h.calls.length===1&&h.tracking[0]?.[1]==='confirmed-id','valid ID tracked exactly once');
    check(h.tracking[0]?.[0]===(tab==='batch'?'batch':'job'),'correct tracker');
  }]);
  tests.push(['concurrent submit guard',async()=>{
    let release;const h=harness(source,[()=>new Promise(r=>{release=r;})]);
    const pending=h.submit();await h.submit();check(h.calls.length===1,'duplicate POST while pending');
    release({ok:true,status:200,json:async()=>({id:'confirmed-id'})});await pending;
    check(h.tracking.length===1,'one tracker');
  }]);
  const results=[];
  for(const [name,fn] of tests){try{await fn();results.push({name,pass:true});}catch(e){results.push({name,pass:false,error:e.message});}}
  return results;
}
if(typeof module!=='undefined'){
  module.exports=run;
  if(require.main===module){
    const fs=require('node:fs'),path=require('node:path');
    run(fs.readFileSync(process.env.LINKSCRIBE_SUBMISSION_SOURCE||path.join(__dirname,'../static/index.html'),'utf8')).then(results=>{
      for(const r of results)console.log((r.pass?'PASS ':'FAIL ')+r.name+(r.error?': '+r.error:''));
      if(results.some(r=>!r.pass))process.exitCode=1;
    }).catch(e=>{console.error(e);process.exitCode=1;});
  }
}
