import {readFileSync} from "node:fs";
import assert from "node:assert/strict";

export async function runLibraryPageIntegrity(html){
  const source=html.slice(html.indexOf(" let libraryQuery="),html.indexOf(" async function viewSavedBatch"));
  const id=n=>n.toString(16).padStart(32,"0");
  const row=(n,t=10)=>({id:id(n),title:"Transcript "+n,language:"el",preview:"κείμενο",created_at:t});
  const page=(items,next_cursor=null)=>({items,next_cursor});
  const cursor=x=>({id:x.id,created_at:x.created_at===null?-1:x.created_at});
  const one=row(3),two=row(2),three=row(1,null);
  class Params{constructor(values){this.values=values;}set(k,v){this.values[k]=v;}toString(){return Object.entries(this.values).map(([k,v])=>k+"="+encodeURIComponent(v)).join("&");}}
  function node(){return {value:"",hidden:true,disabled:false,children:[],_text:"",
    get textContent(){return this._text;},set textContent(v){this._text=String(v);this.children=[];},
    append(...items){this.children.push(...items);},appendChild(item){this.children.push(item);},replaceChildren(...items){this.children=items;this._text="";}};}
  function setup(){
    const nodes=Object.fromEntries(["library-search","library-more","library-items","library-page-message"].map(x=>[x,node()]));
    const queue=[],urls=[],opened=[];
    const api=async url=>{urls.push(url);const value=queue.shift();if(value instanceof Error)throw value;return await value;};
    const load=new Function("$","readStatus","document","addButton","openEditor","URLSearchParams",
      source+"\nreturn loadLibraryPage;")(x=>nodes[x],api,{createElement:node},(target,title,fn)=>{target.open=fn;},x=>opened.push(x),Params);
    return {nodes,queue,urls,opened,load,items:()=>nodes["library-items"].children,feedback:()=>nodes["library-page-message"].textContent};
  }
  const tests=[];
  async function check(name,fn){try{await fn();tests.push({name,pass:true});}catch(e){tests.push({name,pass:false,error:e.message});}}
  const ok=(v,m)=>{if(!v)throw Error(m);};
  async function seeded(){const c=setup();c.queue.push(page([one],cursor(one)));ok(await c.load(false),"seed failed");return c;}
  await check("valid first page and navigation",async()=>{const c=await seeded();ok(c.items().length===1,"row missing");c.items()[0].open();ok(c.opened[0]===one.id,"wrong ID");});
  await check("equal time and damaged timestamp pagination",async()=>{const c=await seeded();c.queue.push(page([two,three]));ok(await c.load(true),"valid append rejected");ok(c.items().length===3&&c.urls[1].includes("before_id="+one.id)&&c.nodes["library-more"].hidden,"append wrong");});
  await check("damaged timestamp cursor uses -1",async()=>{const c=setup();c.queue.push(page([row(3,null)],cursor(row(3,null))),page([row(2,null)]));ok(await c.load(false)&&await c.load(true)&&c.urls[1].includes("before_created_at=-1"),"damaged timestamp pagination failed");});
  await check("empty initial page",async()=>{const c=setup();c.queue.push(page([]));ok(await c.load(false)&&c.nodes["library-items"].textContent.includes("No saved"),"empty result incorrect");});
  await check("empty terminal append",async()=>{const c=await seeded();c.queue.push(page([]));ok(await c.load(true)&&c.items().length===1&&c.nodes["library-more"].hidden,"empty append incorrect");});
  for(const [name,value] of [
    ["null row",page([two,null])],["bad ID",page([{...two,id:"../wrong"}])],["duplicate IDs",page([two,two])],
    ["bad title",page([{...two,title:null}])],["bad language",page([{...two,language:4}])],["bad preview",page([{...two,preview:4}])],
    ["invalid time",page([{...two,created_at:NaN}])],["negative time",page([{...two,created_at:-1}])],
    ["out of order",page([two,one])],["cursor mismatch ID",page([two],cursor(one))],["cursor mismatch time",page([two],{id:two.id,created_at:1})],
    ["missing cursor",{items:[two]}],["empty page with cursor",page([],cursor(two))],
    ["oversized page",page(Array.from({length:51},(_,i)=>row(100-i)))],["network error",new Error("offline")]
  ])await check("refresh preserves page: "+name,async()=>{const c=await seeded(),old=c.items()[0];c.queue.push(value);ok(await c.load(false)===false,"invalid refresh accepted");ok(c.items().length===1&&c.items()[0]===old&&c.feedback().includes("outdated")&&!c.nodes["library-more"].disabled,"prior page lost");});
  for(const [name,value] of [["repeat previous item",page([one])],["newer timestamp",page([row(2,11)])],["partial invalid append",page([two,null])],["non advancing cursor",page([two],cursor(one))]])
    await check("append atomic: "+name,async()=>{const c=await seeded(),old=c.items()[0];c.queue.push(value);ok(await c.load(true)===false,"bad append accepted");ok(c.items().length===1&&c.items()[0]===old&&!c.nodes["library-more"].hidden,"append changed prior page");c.queue.push(page([two]));ok(await c.load(true)&&c.items().length===2,"retry lost original cursor");});
  await check("changed search failure",async()=>{const c=await seeded();c.nodes["library-search"].value="new";c.queue.push(new Error("offline"));ok(await c.load(false)===false&&c.items().length===1&&c.nodes["library-more"].hidden,"changed search failure state");c.queue.push(page([two]));ok(await c.load(true)&&!c.urls[2].includes("before_id")&&c.items().length===1,"changed search retry used old cursor");});
  await check("superseded response",async()=>{const c=await seeded();let finish;c.queue.push(new Promise(r=>finish=r));const older=c.load(false);c.nodes["library-search"].value="new";c.queue.push(page([two]));ok(await c.load(false),"new page failed");finish(page([one]));ok(await older===false&&c.items().length===1,"stale request applied");c.items()[0].open();ok(c.opened[0]===two.id,"wrong visible record");});
  return tests;
}

const results=await runLibraryPageIntegrity(readFileSync(new URL("../static/index.html",import.meta.url),"utf8"));
for(const t of results)console.log(t.pass?"PASS":"FAIL",t.name,t.error||"");
assert.equal(results.filter(t=>t.pass).length,results.length);
