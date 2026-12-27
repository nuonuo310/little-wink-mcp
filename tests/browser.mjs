// Optional local Chromium integration test; not a ChatGPT host and not an actual iPhone.
import assert from "node:assert/strict";
import crypto from "node:crypto";
import fs from "node:fs";
import {createRequire} from "node:module";
import worker from "../dist-private/server/index.js";
const require=createRequire(import.meta.url);
const {chromium}=require("playwright");
const rpc=async(method,params)=>(await (await worker.fetch(new Request("http://local.invalid/mcp",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify({jsonrpc:"2.0",id:1,method,params})}))).json()).result;
const uri=(await rpc("tools/list",{})).tools[1]._meta.ui.resourceUri;
const html=(await rpc("resources/read",{uri})).contents[0].text;
const report=JSON.parse(fs.readFileSync(new URL("../dist-private/asset-report.json",import.meta.url)));
const list=(await rpc("tools/call",{name:"list_stickers",arguments:{}})).structuredContent.stickers;
const browser=await chromium.launch(process.env.CHROMIUM_PATH?{executablePath:process.env.CHROMIUM_PATH,headless:true}:{headless:true});
try{
 const outcomes=[];
 for(const profile of [{name:"desktop viewport",viewport:{width:1280,height:800},deviceScaleFactor:1},{name:"mobile viewport (not iPhone)",viewport:{width:390,height:844},deviceScaleFactor:2,isMobile:true,hasTouch:true}]){
  const context=await browser.newContext(profile);
  await context.route("**/*",route=>route.abort());
  // Each card gets a fresh sandbox to check one result per instance.
  for(const s of list){
    const page=await context.newPage(),errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    const result=await rpc("tools/call",{name:"send_sticker",arguments:{state:s.label}});
    await page.setContent('<meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0;background:white}iframe{border:0;display:block;width:100%;height:112px}</style>');
    await page.evaluate(({html,result})=>{
     const frame=document.createElement("iframe");frame.sandbox="allow-scripts";
     window.addEventListener("message",event=>{
      if(event.source!==frame.contentWindow)return;
      const m=event.data;
      if(m.method==="ui/initialize")frame.contentWindow.postMessage({jsonrpc:"2.0",id:m.id,result:{protocolVersion:"2026-01-26"}},"*");
      if(m.method==="ui/notifications/initialized")frame.contentWindow.postMessage({jsonrpc:"2.0",method:"ui/notifications/tool-result",params:result},"*");
     });
     frame.srcdoc=html;document.body.append(frame);
    },{html,result});
    const img=page.frameLocator("iframe").locator("#sticker");
    await img.waitFor({state:"visible",timeout:5000});
    await img.evaluate(el=>el.decode());
    const geom=await img.evaluate(el=>({left:el.offsetLeft,top:el.offsetTop,w:el.getBoundingClientRect().width,h:el.getBoundingClientRect().height,src:el.src,naturalW:el.naturalWidth,naturalH:el.naturalHeight}));
    assert.equal(geom.left,16);assert.equal(geom.top,0);assert.equal(geom.w,112);assert.equal(geom.h,112);assert.ok(geom.src.startsWith("data:"+report.find(x=>x.id===s.id).mime+";base64,"));
    const box=await img.boundingBox();assert.ok(box);
    const hashes=new Set();
    // Sample across more than one full encoded period.
    for(let i=0;i<8;i++){
     const bytes=await page.screenshot({clip:box,animations:"allow"});
     hashes.add(crypto.createHash("sha256").update(bytes).digest("hex"));
     await page.waitForTimeout(Math.max(25,Math.ceil(result.structuredContent.loopMs/6)));
    }
    if(result.structuredContent.loopMs>0)assert.ok(hashes.size>1,"animation pixels never changed: "+s.label);else assert.equal(hashes.size,1,"static image pixels changed: "+s.label);assert.deepEqual(errors,[]);
    const summary={profile:profile.name,label:s.label,css:[geom.w,geom.h],left:geom.left,natural:[geom.naturalW,geom.naturalH],distinctScreenshots:hashes.size,samples:8,errors:errors.length};outcomes.push(summary);console.log(JSON.stringify(summary));
    await page.close();
  }
  await context.close();
 }
 fs.writeFileSync(new URL("../dist-private/browser-report.json",import.meta.url),JSON.stringify(outcomes,null,2)+"\n");
 console.log("BROWSER_LOCAL_PASS",outcomes.length);
}finally{await browser.close()}
