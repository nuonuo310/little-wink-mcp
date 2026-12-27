import json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[1]
class BuildTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
  for d in ['src','scripts']:shutil.copytree(ROOT/d,self.root/d)
  (self.root/'little-surprises').mkdir()
  # Original synthetic exercise GIF, created only in temporary test directory.
  frames=[]
  for x in [2,10,18]:
   im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((x,5,x+5,11),fill=(255,120,80,255));frames.append(im)
  frames[0].save(self.root/'little-surprises'/'my.gif',save_all=True,append_images=frames[1:],duration=[100,200,300],loop=0,disposal=2)
  self.catalog=[{'id':'my','label':'小方块','group':'测试','use':'用于独立测试','file':'my.gif'}]
 def tearDown(self):self.temp.cleanup()
 def run_build(self,*args):
  (self.root/'stickers.json').write_text(json.dumps(self.catalog,ensure_ascii=False))
  return subprocess.run([sys.executable,str(self.root/'scripts/build.py'),*args],capture_output=True,text=True)
 def test_custom_manifest_success(self):
  r=self.run_build();self.assertEqual(r.returncode,0,r.stderr)
  self.assertFalse((self.root/'dist/.openai/hosting.json').exists())
  # Node imports generated Worker and confirms changed count + enum + result.
  dist=self.root/'dist/server/index.js'
  script=f'''
  import worker from {json.dumps(dist.as_uri())};
  const rpc=async(method,params)=> (await (await worker.fetch(new Request("http://local.invalid/mcp",{{method:"POST",headers:{{"content-type":"application/json"}},body:JSON.stringify({{jsonrpc:"2.0",id:1,method,params}})}}))).json()).result;
  const tools=(await rpc("tools/list",{{}})).tools;
  const list=(await rpc("tools/call",{{name:"list_stickers",arguments:{{}}}})).structuredContent;
  const send=(await rpc("tools/call",{{name:"send_sticker",arguments:{{state:"小方块"}}}})).structuredContent;
  if(JSON.stringify(tools[1].inputSchema.properties.state.enum)!=='["小方块"]'||list.count!==1||send.loopMs!==600||send.group!=="测试")process.exit(1);
  '''
  p=subprocess.run(['node','--input-type=module','-e',script],capture_output=True,text=True)
  self.assertEqual(p.returncode,0,p.stderr)
 def test_unsafe_path(self):
  self.catalog[0]['file']='../my.gif';self.assertNotEqual(self.run_build().returncode,0)
 def test_duplicate(self):
  self.catalog.append(dict(self.catalog[0]));self.assertNotEqual(self.run_build().returncode,0)
 def test_invalid_label(self):
  self.catalog[0]['label']='https://wrong';self.assertNotEqual(self.run_build().returncode,0)
 def test_static_gif(self):
  Image.new('RGBA',(32,32)).save(self.root/'little-surprises/my.gif')
  self.assertNotEqual(self.run_build().returncode,0)
 def test_private_cannot_generate_hosting(self):
  self.assertNotEqual(self.run_build('--private-test','--site-project-id','appgprj_example').returncode,0)
  self.assertFalse((self.root/'dist-private/.openai/hosting.json').exists())
 def test_opaque_blocked(self):
  a=Image.new('RGB',(32,32),'red');b=Image.new('RGB',(32,32),'blue')
  a.save(self.root/'little-surprises/my.gif',save_all=True,append_images=[b],duration=100,loop=0)
  self.assertNotEqual(self.run_build().returncode,0)
  self.assertEqual(self.run_build('--private-test').returncode,0)
  self.assertFalse((self.root/'dist-private/.openai/hosting.json').exists())
 def test_declared_matte_accepted(self):
  frames=[]
  for x in [2,10,18]:
   im=Image.new('RGB',(32,32),(65,65,66));ImageDraw.Draw(im).rectangle((x,5,x+5,11),fill=(255,120,80));frames.append(im)
  frames[0].save(self.root/'little-surprises/my.gif',save_all=True,append_images=frames[1:],duration=[100,200,300],loop=0,disposal=1)
  self.catalog[0]['matte']='#414142'
  r=self.run_build();self.assertEqual(r.returncode,0,r.stderr)
  report=json.loads((self.root/'build-asset-report.json').read_text())[0]
  self.assertEqual(report['matte'],'#414142')
  self.assertEqual(report['transparentFrames'],0)
 def test_declared_matte_rejects_transparent(self):
  self.catalog[0]['matte']='#414142';self.assertNotEqual(self.run_build().returncode,0)
 def test_declared_matte_rejects_wrong_color(self):
  a=Image.new('RGB',(32,32),'red');b=Image.new('RGB',(32,32),'blue')
  a.save(self.root/'little-surprises/my.gif',save_all=True,append_images=[b],duration=100,loop=0)
  self.catalog[0]['matte']='#414142';self.assertNotEqual(self.run_build().returncode,0)
 def test_unknown_matte_rejected(self):
  self.catalog[0]['matte']='#000000';self.assertNotEqual(self.run_build().returncode,0)
 def test_transparent_gray_backdrop_accepted(self):
  self.catalog[0]['backdrop']='gray'
  r=self.run_build();self.assertEqual(r.returncode,0,r.stderr)
  report=json.loads((self.root/'build-asset-report.json').read_text())[0]
  self.assertEqual(report['backdrop'],'gray')
  self.assertEqual(report['transparentFrames'],report['frames'])
 def test_invalid_backdrop_rejected(self):
  self.catalog[0]['backdrop']='url(https://example.invalid/x)'
  self.assertNotEqual(self.run_build().returncode,0)
 def test_matte_cannot_claim_transparent_backdrop(self):
  self.catalog[0]['matte']='#414142';self.catalog[0]['backdrop']='transparent'
  self.assertNotEqual(self.run_build().returncode,0)
 def test_build_manifest_valid_id_only(self):
  self.assertNotEqual(self.run_build('--site-project-id','https://somewhere.invalid').returncode,0)
  r=self.run_build('--site-project-id','appgprj_example');self.assertEqual(r.returncode,0,r.stderr)
  self.assertEqual(json.loads((self.root/'dist/.openai/hosting.json').read_text()),{'project_id':'appgprj_example','capabilities':['mcp']})
  # Invalid rebuild cannot leave the generated hosting manifest behind.
  self.catalog[0]['file']='nonexistent.gif'
  self.assertNotEqual(self.run_build('--site-project-id','appgprj_example').returncode,0)
  self.assertFalse((self.root/'dist/.openai/hosting.json').exists())
if __name__=='__main__':unittest.main(verbosity=2)
