import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import crypto from "node:crypto";
import worker from "../dist-private/server/index.js";
const source = JSON.parse(fs.readFileSync(new URL("../stickers.json",import.meta.url)));
const report = JSON.parse(fs.readFileSync(new URL("../dist-private/asset-report.json",import.meta.url)));
const labels=source.map(x=>x.label);
const call=async(method,params={},id=1)=>{
 const response=await worker.fetch(new Request("http://local.invalid/mcp",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({jsonrpc:"2.0",id,method,params})}));
 assert.equal(response.status,200);assert.equal(response.headers.get("cache-control"),"no-store");
 const rpc=await response.json();assert.equal(rpc.id,id);return rpc;
};
const run=async(name,args)=> (await call("tools/call",{name,arguments:args})).result;
const list=async()=> (await call("tools/list")).result;
test("discovery advertises Sites version, UI resources and private caching",async()=>{
 const r=(await call("server/discover")).result;
 assert.deepEqual(r.supportedVersions,["2026-07-28"]);assert.equal(r.cacheScope,"private");assert.equal(r.ttlMs,0);assert.ok(r.capabilities.resources);assert.ok(r.capabilities.extensions["io.modelcontextprotocol/ui"]);
});
test("exact two tools and enum derived from same manifest, no card on list",async()=>{
 const r=await list();assert.deepEqual(r.tools.map(t=>t.name),["list_stickers","send_sticker"]);
 assert.deepEqual(r.tools[1].inputSchema.properties.state.enum,labels);assert.equal(r.tools[1].inputSchema.additionalProperties,false);
 assert.equal(r.tools[0]._meta,undefined);
 const output=await run("list_stickers",{});assert.deepEqual(Object.keys(output.structuredContent).sort(),["count","stickers"]);assert.equal(output.structuredContent.count,source.length);assert.deepEqual(output.structuredContent.stickers,source.map(({id,label,group,use})=>({id,label,group,use})));assert.deepEqual(output.content,[]);assert.equal(output._meta,undefined);
});
for(const s of source)test("valid send: "+s.label,async()=>{
 const r=await run("send_sticker",{state:s.label});
 assert.deepEqual(r,{content:[],structuredContent:{display:"compact",group:s.group,label:s.label,loopMs:report.find(x=>x.id===s.id).loopMs,state:s.label}});
});
for(const args of [{},{state:"不在清单"},{state:"peek"},{state:"https://example.invalid/gif"},{state:"探头",url:"https://example.invalid"},{state:"探头",chat:"irrelevant"},{state:"探头",identity:"irrelevant"},{state:["探头"]},null,[],{state:"__proto__"},{state:"constructor"},{state:" 探头"},{state:"探头",display:"compact"}])test("reject send: "+JSON.stringify(args),async()=>{
 const r=await run("send_sticker",args);assert.equal(r.isError,true);assert.equal(r.structuredContent,undefined);assert.equal(r._meta,undefined);
});
test("extra call envelope fields are rejected",async()=>{assert.equal((await call("tools/call",{name:"send_sticker",arguments:{state:labels[0]},chat:"irrelevant"})).result.isError,true);});
test("list fails on additional inputs",async()=>{for(const args of [{state:"探头"},[],null,{url:"https://example.invalid"}])assert.equal((await run("list_stickers",args)).isError,true);});
test("old tool names not exposed",async()=>{for(const name of ["get_sticker","check_sticker_image","check_card","preview_small_sticker"])assert.equal((await call("tools/call",{name,arguments:{}})).error.code,-32602);});
test("UI resource matches tool descriptor and contains exact original sticker bytes and allowlisted MIME",async()=>{
 const t=(await list()).tools[1];const uri=t._meta.ui.resourceUri;
 assert.equal(uri,t._meta["openai/outputTemplate"]);
 const lr=(await call("resources/list")).result;assert.deepEqual(lr.resources.map(x=>x.uri),[uri]);
 const res=(await call("resources/read",{uri})).result;assert.equal(res.cacheScope,"private");
 const item=res.contents[0];assert.equal(item.mimeType,"text/html;profile=mcp-app");assert.equal(item._meta.ui.prefersBorder,false);
 assert.deepEqual(item._meta.ui.csp,{connectDomains:[],resourceDomains:[],frameDomains:[]});
 const encoded=item.text.match(/const assets=(\[.*?\]);/s);assert.ok(encoded);
 const assets=JSON.parse(encoded[1]);assert.equal(assets.length,source.length);
 for(const a of assets){
  const s=source.find(i=>i.label===a.label);
  const actual=Buffer.from(a.image,"base64"),expected=fs.readFileSync(new URL("../little-surprises/"+s.file,import.meta.url));
  assert.ok(actual.equals(expected));assert.equal(a.mime,report.find(x=>x.id===s.id).mime);assert.equal(crypto.createHash("sha256").update(actual).digest("hex"),report.find(x=>x.id===s.id).sha256);
 }
 assert.equal((await call("resources/read",{uri:"ui://other/private"})).error.code,-32602);
 assert.equal((await call("resources/read",{uri:"https://example.invalid/"})).error.code,-32602);
});
test("invalid route, method, body and content-type",async()=>{
 const make=(path,init)=>worker.fetch(new Request("http://local.invalid"+path,init));
 assert.equal((await make("/anything")).status,404);assert.equal((await make("/mcp")).status,405);
 assert.equal((await make("/mcp",{method:"POST",body:"x"})).status,415);
 for(const body of ["{",JSON.stringify({jsonrpc:"2.0",id:5,method:"ping",params:{large:"x".repeat(20000)}})]){
  const response=await make("/mcp",{method:"POST",headers:{"content-type":"application/json"},body});assert.equal((await response.json()).error.code,-32700);
 }
 assert.equal((await call("not/a/method")).error.code,-32601);
});
