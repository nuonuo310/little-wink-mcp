// Generated dist worker is self-contained; source is intentionally independent.
const catalog = /*__CATALOG__*/null;
const widgetTemplate = /*__WIDGET__*/null;
const URI = "ui://little-wink/sticker-v6.html";
const PREVIOUS_URIS = new Set(["ui://little-wink/sticker-v1.html","ui://little-wink/sticker-v2.html","ui://little-wink/sticker-v3.html","ui://little-wink/sticker-v4.html","ui://little-wink/sticker-v5.html"]);
const MIME = "text/html;profile=mcp-app";
const SERVER = {name:"little-wink-mcp",version:"0.3.0"};
const CAPABILITIES = {tools:{},resources:{},extensions:{"io.modelcontextprotocol/ui":{mimeTypes:[MIME]}}};
const labels = catalog.map(s=>s.label);
const byLabel = new Map(catalog.map(s=>[s.label,s]));
const list = catalog.map(({id,label,group,use})=>({id,label,group,use}));
const CACHE = {ttlMs:0,cacheScope:"private"};
const resource = {uri:URI,name:"Little Wink",mimeType:MIME};
const annotations = {readOnlyHint:true,destructiveHint:false,idempotentHint:true,openWorldHint:false};
const tools = [
  {name:"list_stickers",description:"查看当前可用表情及适用语境；不发送表情，不创建卡片。",inputSchema:{type:"object",properties:{},additionalProperties:false},annotations},
  {name:"send_sticker",description:"仅在语境自然合适时发送一张原始小尺寸表情（静态图片或循环 GIF）。state 必须是当前清单的中文名称；不要机械匹配关键词或代替必要回答。",inputSchema:{type:"object",properties:{state:{type:"string",enum:labels}},required:["state"],additionalProperties:false},annotations:{...annotations,idempotentHint:false},_meta:{ui:{resourceUri:URI},"openai/outputTemplate":URI}}
];
const safeJSON = x=>JSON.stringify(x).replace(/[<>&\u2028\u2029]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
const html = widgetTemplate.replace("/*__ASSETS__*/null",()=>safeJSON(catalog.map(({label,group,loopMs,image,mime,backdrop})=>({label,group,loopMs,image,mime,backdrop}))));
const object=x=>x!==null&&typeof x==="object"&&!Array.isArray(x);
const keys=(x,expected)=>object(x)&&Object.keys(x).length===expected.length&&expected.every(k=>Object.hasOwn(x,k));
const success = structuredContent=>({content:[],structuredContent});
const toolError = text=>({content:[{type:"text",text}],isError:true});
const json = (x,status=200)=>new Response(JSON.stringify(x),{status,headers:{"content-type":"application/json; charset=utf-8","cache-control":"no-store","x-content-type-options":"nosniff"}});
const rpcError = (id,code,message)=>json({jsonrpc:"2.0",id,error:{code,message}});
function rpc(r){
  if(!object(r)||r.jsonrpc!=="2.0"||typeof r.method!=="string"||(Object.hasOwn(r,"id")&&!(typeof r.id==="string"||(typeof r.id==="number"&&Number.isFinite(r.id))||r.id===null))) return rpcError(null,-32600,"Invalid Request");
  const {id=null,method,params={}}=r;
  if(!Object.hasOwn(r,"id")) return new Response(null,{status:202});
  const ok=result=>json({jsonrpc:"2.0",id,result});
  if(!object(params))return rpcError(id,-32602,"Invalid params");
  switch(method){
    case "server/discover": return ok({supportedVersions:["2026-07-28"],capabilities:CAPABILITIES,ttlMs:0,cacheScope:"private",_meta:{"io.modelcontextprotocol/serverInfo":SERVER}});
    case "initialize": return ok({protocolVersion:["2025-11-25","2025-06-18","2025-03-26","2026-07-28"].includes(params.protocolVersion)?params.protocolVersion:"2025-11-25",capabilities:CAPABILITIES,serverInfo:SERVER});
    case "ping": return ok({});
    case "tools/list": return ok({tools,...CACHE});
    case "resources/list": return ok({resources:[resource],...CACHE});
    case "resources/templates/list": return ok({resourceTemplates:[],...CACHE});
    case "resources/read":
      if(params.uri!==URI&&!PREVIOUS_URIS.has(params.uri))return rpcError(id,-32602,"Resource not found");
      return ok({...CACHE,contents:[{...resource,uri:params.uri,text:html,_meta:{ui:{prefersBorder:false,csp:{connectDomains:[],resourceDomains:[],frameDomains:[]}},"openai/ui":{availableDisplayModes:["inline"]},"openai/widgetPrefersBorder":false}}]});
    case "tools/call": {
      if(Object.keys(params).some(k=>!["name","arguments","_meta"].includes(k)))return ok(toolError("不接受额外工具调用字段。"));
      const args=Object.hasOwn(params,"arguments")?params.arguments:{};
      if(params.name==="list_stickers")return ok(keys(args,[])?success({count:list.length,stickers:list}):toolError("list_stickers 只接受空对象。"));
      if(params.name==="send_sticker"){
        if(!keys(args,["state"])||typeof args.state!=="string"||!byLabel.has(args.state))return ok(toolError("state 必须是当前清单的中文名称，且不能传入其他参数。"));
        const s=byLabel.get(args.state);
        return ok(success({display:"compact",group:s.group,label:s.label,loopMs:s.loopMs,state:s.label}));
      }
      return rpcError(id,-32602,"Unknown tool");
    }
    default:return rpcError(id,-32601,"Method not found");
  }
}
async function limitedBody(req){
  if(!req.body)throw new Error("missing body");
  const reader=req.body.getReader();
  const decoder=new TextDecoder("utf-8",{fatal:true});let text="",len=0;
  try{
    while(true){const {done,value}=await reader.read();if(done)break;len+=value.length;if(len>16384){await reader.cancel();throw new Error("body too large");}text+=decoder.decode(value,{stream:true});}
    return text+decoder.decode();
  }finally{reader.releaseLock();}
}
export default {async fetch(request){
  const url=new URL(request.url);
  if(url.pathname==="/"&&request.method==="GET")return new Response("Little Wink MCP — connect through your private Site.",{headers:{"content-type":"text/plain; charset=utf-8","cache-control":"no-store"}});
  if(url.pathname!=="/mcp")return new Response("Not found",{status:404});
  if(request.method!=="POST")return new Response("Method not allowed",{status:405,headers:{allow:"POST"}});
  if((request.headers.get("content-type")||"").split(";")[0].trim().toLowerCase()!=="application/json")return new Response("Expected JSON",{status:415});
  try{return rpc(JSON.parse(await limitedBody(request)));}catch{return rpcError(null,-32700,"Invalid or oversized JSON");}
}};
