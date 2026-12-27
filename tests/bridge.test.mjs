import test from "node:test";
import assert from "node:assert/strict";
import vm from "node:vm";
import fs from "node:fs";
import worker from "../dist-private/server/index.js";
const rpc=async(method,params)=>(await (await worker.fetch(new Request("http://local.invalid/mcp",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({jsonrpc:"2.0",id:1,method,params})}))).json()).result;
const uri=(await rpc("tools/list",{})).tools[1]._meta.ui.resourceUri;
const html=(await rpc("resources/read",{uri})).contents[0].text;
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
const report=JSON.parse(fs.readFileSync(new URL("../dist-private/asset-report.json",import.meta.url)));
const list=JSON.parse(fs.readFileSync(new URL("../stickers.json",import.meta.url)));
const start=()=>{
 const events=[],sent=[],img={hidden:true,alt:"",addEventListener(){},setAttribute(k,v){this[k]=v},removeAttribute(k){delete this[k]}};
 const parent={postMessage(x,origin){sent.push({x,origin})}};
 const window={parent,addEventListener:(type,fn)=>{assert.equal(type,"message");events.push(fn)}};
 vm.runInNewContext(script,{window,document:{getElementById:()=>img}});
 const receive=(message,source=parent)=>events[0]({source,data:{jsonrpc:"2.0",...message}});
 const init=()=>receive({id:"little-wink-init",result:{protocolVersion:"2026-01-26"}});
 return {img,sent,receive,init};
};
for(const s of list)test("bridge renders one exact sticker after handshake: "+s.label,async()=>{
 const b=start(),r=await rpc("tools/call",{name:"send_sticker",arguments:{state:s.label}});
 assert.equal(b.sent[0].x.method,"ui/initialize");assert.equal(b.img.hidden,true);
 b.receive({method:"ui/notifications/tool-result",params:r});assert.equal(b.img.hidden,true);
 b.init();assert.equal(b.sent[1].x.method,"ui/notifications/initialized");assert.equal(b.sent[2].x.params.height,112);
 b.receive({method:"ui/notifications/tool-result",params:r},{});
 assert.equal(b.img.hidden,true);
 b.receive({method:"ui/notifications/tool-result",params:r});
 assert.equal(b.img.hidden,false);assert.equal(b.img.alt,s.label);assert.equal(b.img["data-backdrop"],s.backdrop??(s.matte?"gray":"transparent"));
 const original=fs.readFileSync(new URL("../little-surprises/"+s.file,import.meta.url));
 assert.equal(b.img.src,"data:"+report.find(x=>x.id===s.id).mime+";base64,"+original.toString("base64"));
 const originalSrc=b.img.src;
 const r2=await rpc("tools/call",{name:"send_sticker",arguments:{state:(list.find(k=>k.id!==s.id)??s).label}});
 b.receive({method:"ui/notifications/tool-result",params:r2});assert.equal(b.img.src,originalSrc);
 b.receive({method:"ui/resource-teardown",id:9,params:{}});assert.equal(b.img.hidden,true);assert.equal(b.img.src,undefined);
});
test("unknown label, missing result and error do not show default or fallback image",()=>{
 const b=start();b.init();
 for(const params of [{isError:true},{structuredContent:{display:"compact",state:"unknown"}},{structuredContent:{display:"compact",state:"探头",label:"探头",group:"fake",loopMs:2800}},null])b.receive({method:"ui/notifications/tool-result",params});
 assert.equal(b.img.hidden,true);assert.equal(b.img.src,undefined);
});
test("geometry and CSP are declared",()=>{
 assert.match(html,/padding-left:16px/);assert.match(html,/width:112px;height:112px/);assert.match(html,/img-src data:/);assert.match(html,/background:transparent/);assert.doesNotMatch(html,/<img[^>]+src=/);
});

test("fixed gray rounded backing is limited to the 112px image, not the outer chat container",()=>{
 const style=html.match(/<style>([\s\S]*?)<\/style>/)[1];
 const outer=style.match(/html,body\{([^}]+)\}/)[1];
 const img=style.match(/#sticker\{([^}]+)\}/)[1];
 assert.match(outer,/background:transparent/);
 assert.match(img,/width:112px;height:112px/);
 assert.match(img,/background:transparent;border-radius:0;border:0/);
 assert.match(style,/#sticker\[data-backdrop="gray"\]\{background:#414142;border-radius:8px\}/);
 assert.match(img,/image-rendering:auto/);
 assert.match(style,/#sticker\[hidden\]\{display:none\}/);
});
test("previous UI URI remains readable while tool advertises current style",async()=>{
 assert.equal(uri,"ui://little-wink/sticker-v6.html");
 for(const oldURI of ["ui://little-wink/sticker-v1.html","ui://little-wink/sticker-v2.html","ui://little-wink/sticker-v3.html","ui://little-wink/sticker-v4.html","ui://little-wink/sticker-v5.html"]){
  const previous=(await rpc("resources/read",{uri:oldURI})).contents[0];
  assert.equal(previous.uri,oldURI);
  assert.equal(previous.text,html);
 }
 const listed=(await rpc("resources/list",{})).resources;
 assert.deepEqual(listed.map(x=>x.uri),[uri]);
});
