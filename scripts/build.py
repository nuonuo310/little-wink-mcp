"""Validate local GIF animations and static images, then build a dependency-free Worker."""
from pathlib import Path
from PIL import Image
from io import BytesIO
import argparse, base64, hashlib, json, os, re, sys, tempfile
ROOT=Path(__file__).resolve().parents[1]
STATIC_FORMATS={".png":("PNG","image/png"),".jpg":("JPEG","image/jpeg"),".jpeg":("JPEG","image/jpeg"),".webp":("WEBP","image/webp")}
def fail(msg): raise ValueError(msg)
def require(ok,msg):
 if not ok: fail(msg)
def inspect_gif(path,matte=None):
 data=path.read_bytes()
 require(0<len(data)<=512*1024, f'{path.name}: GIF must be <=512 KiB')
 require(data.startswith((b'GIF89a',b'GIF87a')), f'{path.name}: not GIF')
 im=Image.open(BytesIO(data)); w,h=im.size
 require(im.format=='GIF' and 1<=w<=512 and 1<=h<=512,f'{path.name}: dimensions exceed 512px')
 require(2<=im.n_frames<=240,f'{path.name}: must have 2–240 frames')
 require(im.info.get('loop')==0,f'{path.name}: must loop forever (loop=0)')
 delays=[]; hashes=set(); transparent=0
 for i in range(im.n_frames):
  im.seek(i); rgba=im.convert('RGBA')
  low,high=rgba.getchannel('A').getextrema()
  transparent+=low==0
  if matte:
   require(low==255 and all(rgba.getpixel(p)==(65,65,66,255) for p in [(0,0),(w-1,0),(0,h-1),(w-1,h-1)]),f"{path.name}: frame {i+1} must have opaque #414142 matte at every corner")
  require(high==255,f'{path.name}: frame {i+1} is fully transparent')
  t=im.info.get('duration',0)
  require(20<=t<=10000 and t%10==0,f'{path.name}: frame {i+1} delay must be 20–10000ms, in 10ms units')
  delays.append(t);hashes.add(hashlib.sha256(rgba.tobytes()).hexdigest())
 require(len(hashes)>1,f'{path.name}: no actual changing pixels')
 require(sum(delays)<=60000,f'{path.name}: loop >60s')
 return data,dict(width=w,height=h,frames=im.n_frames,loopMs=sum(delays),distinctFrames=len(hashes),transparentFrames=transparent,sha256=hashlib.sha256(data).hexdigest(),frameMs=delays)
def inspect_static(path):
 data=path.read_bytes()
 require(0<len(data)<=512*1024, f'{path.name}: image must be <=512 KiB')
 expected,mime=STATIC_FORMATS[path.suffix.lower()]
 with Image.open(BytesIO(data)) as im:
  require(im.format==expected,f'{path.name}: file content does not match extension')
  w,h=im.size
  require(1<=w<=2048 and 1<=h<=2048,f'{path.name}: static image dimensions exceed 2048px')
  require(getattr(im,'n_frames',1)==1 and not getattr(im,'is_animated',False),f'{path.name}: animated PNG/WebP is unsupported; use the original animated GIF instead')
  im.verify()
 with Image.open(BytesIO(data)) as im:
  rgba=im.convert('RGBA')
  low,high=rgba.getchannel('A').getextrema()
  require(high>0,f'{path.name}: image is fully transparent')
 return data,dict(width=w,height=h,frames=1,loopMs=0,distinctFrames=1,transparentFrames=int(low<255),sha256=hashlib.sha256(data).hexdigest(),frameMs=[],mime=mime)

def output_paths(private):
 output=ROOT/('dist-private' if private else 'dist')
 report=output/'asset-report.json' if private else ROOT/'build-asset-report.json'
 return output/'.openai/hosting.json',output/'server/index.js',report

def safe_generated_path(path):
 # Do not follow symlinks in generated-output paths or overwrite nonfiles.
 require(path.is_relative_to(ROOT),'output path must remain inside the project')
 for parent in path.relative_to(ROOT).parents:
  require(not (ROOT/parent).is_symlink(),'unsafe generated-output directory')
 require(not path.is_symlink(),'unsafe generated-output file')
 require(not path.exists() or path.is_file(),'generated-output path is not a file')

def invalidate(paths):
 # Manifest is first: no old deployment manifest can pair with a stale Worker.
 for path in paths: safe_generated_path(path)
 for path in paths: path.unlink(missing_ok=True)

def atomic_write(path,text):
 safe_generated_path(path)
 path.parent.mkdir(parents=True,exist_ok=True)
 safe_generated_path(path)
 fd,name=tempfile.mkstemp(prefix='.little-wink-',dir=path.parent)
 try:
  with os.fdopen(fd,'w',encoding='utf-8') as f: f.write(text)
  os.replace(name,path)
 finally:
  Path(name).unlink(missing_ok=True)

def build(private=False,site=None):
 paths=output_paths(private)
 # Invalidate only this build mode's generated files, even if arguments are invalid.
 invalidate(paths)
 try:
  build_validated(private,site,paths)
 except BaseException:
  invalidate(paths)
  raise

def build_validated(private,site,paths):
 manifest,worker,report_path=paths
 require(not(private and site),'Private test mode cannot produce Sites hosting manifest')
 if site: require(re.fullmatch(r'appgprj_[A-Za-z0-9]+',site),'Use actual new Site ID, not a URL')
 catalog=json.loads((ROOT/'stickers.json').read_text(encoding='utf-8'))
 require(isinstance(catalog,list) and 1<=len(catalog)<=50,'清单为空或超限：请先把自己的表情图片放入 little-surprises/，根据 stickers.example.json 在 stickers.json 填写 1–50 项，再构建。')
 seen_ids=set();seen_labels=set();seen_files=set();out=[];evidence=[];total=0
 for item in catalog:
  require(isinstance(item,dict) and {'id','label','group','use','file'}<=set(item)<={'id','label','group','use','file','matte','backdrop'},'each entry needs id,label,group,use,file and optional matte/backdrop')
  id,label,group,use,file=(item[k] for k in ('id','label','group','use','file'))
  require(all(isinstance(v,str) for v in item.values()),'all fields must be strings')
  require(re.fullmatch(r'[a-z][a-z0-9_]{0,39}',id),'invalid ID')
  require(re.fullmatch(r'[\u3400-\u9fff][\u3400-\u9fff0-9 ·_-]{0,31}',label),'label must be a short Chinese name')
  require(all(v.strip()==v and 1<=len(v)<=limit and not any(ord(c)<32 for c in v) for v,limit in [(group,48),(use,200)]),'invalid group/use')
  require(re.fullmatch(r'[a-zA-Z0-9_-]{1,64}\.(?:gif|png|jpg|jpeg|webp)',file,re.IGNORECASE),'only local GIF/PNG/JPG/JPEG/WebP basenames accepted')
  require(id not in seen_ids and label not in seen_labels and file not in seen_files,'duplicate id/label/file')
  seen_ids.add(id);seen_labels.add(label);seen_files.add(file)
  path=ROOT/'little-surprises'/file
  require(path.is_file() and not path.is_symlink() and path.resolve().parent==(ROOT/'little-surprises').resolve(),f'{file}: missing or unsafe file')
  matte=item.get('matte')
  require(matte is None or matte=='#414142','matte must be #414142 if specified')
  backdrop=item.get('backdrop','gray' if matte else 'transparent')
  require(backdrop in ('transparent','gray'),'backdrop must be transparent or gray')
  require(not matte or backdrop=='gray','a declared matte requires gray backdrop')
  if path.suffix.lower()=='.gif':
   data,meta=inspect_gif(path,matte)
   meta['mime']='image/gif'
   if not matte and meta['transparentFrames']!=meta['frames']:
    require(private,f'{file}: decoded transparency missing in one or more frames; replace with real transparent GIF')
    print(f'PRIVATE TEST ONLY: {file} has {meta["transparentFrames"]}/{meta["frames"]} transparent frames',file=sys.stderr)
  else:
   require(matte is None,'matte is only supported for animated GIF; static photos retain their original background')
   data,meta=inspect_static(path)
  total+=len(data)
  out.append({**{k:item[k] for k in ('id','label','group','use')},'loopMs':meta['loopMs'],'backdrop':backdrop,'mime':meta['mime'],'image':base64.b64encode(data).decode('ascii')})
  evidence.append({'id':id,**meta,'bytes':len(data),'backdrop':backdrop,**({'matte':matte} if matte else {})})
 require(total<=2*1024*1024,'total image bytes exceed 2 MiB')
 widget=(ROOT/'src/widget.html').read_text(encoding='utf-8')
 src=(ROOT/'src/worker.js').read_text(encoding='utf-8')
 def safe_json(obj): return json.dumps(obj,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
 # Replace each sentinel in the original template exactly once, in a single pass.
 # User-provided text that happens to resemble a sentinel remains inert JSON data.
 replacements={'/*__CATALOG__*/null':safe_json(out),'/*__WIDGET__*/null':safe_json(widget)}
 require(all(src.count(marker)==1 for marker in replacements),'invalid Worker source template')
 pattern='|'.join(re.escape(marker) for marker in replacements)
 built=re.sub(pattern,lambda match:replacements[match.group(0)],src)
 atomic_write(worker,built)
 atomic_write(report_path,json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
 # Hosting manifest is the last output, and is never written in private-test mode.
 if site:
  atomic_write(manifest,json.dumps({'project_id':site,'capabilities':['mcp']},indent=2)+'\n')
 print(f'Built {len(out)} stickers, {total} raw bytes; '+('PRIVATE TEST ONLY' if private else 'asset validation passed (animated GIF rules retained; static image contents checked)'))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--private-test',action='store_true');p.add_argument('--site-project-id');args=p.parse_args()
 try: build(args.private_test,args.site_project_id)
 except (ValueError,OSError,KeyError,TypeError) as e:
  print('BUILD BLOCKED:',e,file=sys.stderr);sys.exit(1)
