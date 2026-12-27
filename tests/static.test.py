"""Synthetic mixed-image regression; never uses real user images."""
import hashlib,json,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1]
class StaticTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.root=Path(self.temp.name)
  for d in ('scripts','src'):shutil.copytree(ROOT/d,self.root/d)
  (self.root/'package.json').write_text('{"type":"module"}')
  self.assets=self.root/'little-surprises';self.assets.mkdir()
  self.item={'id':'still','label':'静态梗图','group':'测试','use':'合成测试','file':'still.png'}
 def write(self,filename='still.png',fmt='PNG',size=(96,48),mode='RGB'):
  im=Image.new(mode,size,(230,50,100,100) if mode=='RGBA' else (230,50,100))
  im.save(self.assets/filename,format=fmt)
  return self.assets/filename
 def build(self,*args,catalog=None):
  (self.root/'stickers.json').write_text(json.dumps(catalog if catalog is not None else [self.item],ensure_ascii=False),encoding='utf-8')
  return subprocess.run([sys.executable,str(self.root/'scripts/build.py'),*args],capture_output=True,text=True)
 def success(self,*args,catalog=None):
  r=self.build(*args,catalog=catalog);self.assertEqual(r.returncode,0,r.stderr)
  return json.loads((self.root/'build-asset-report.json').read_text())
 def fail_closed(self,*args,catalog=None):
  r=self.build(*args,catalog=catalog);self.assertNotEqual(r.returncode,0,r.stdout)
  self.assertFalse((self.root/'dist/server/index.js').exists())
  self.assertFalse((self.root/'dist/.openai/hosting.json').exists())
  self.assertFalse((self.root/'build-asset-report.json').exists())
 def test_opaque_png(self):
  path=self.write();m=self.success()[0];self.assertEqual((m['width'],m['height'],m['frames'],m['loopMs'],m['mime']),(96,48,1,0,'image/png'));self.assertEqual(m['sha256'],hashlib.sha256(path.read_bytes()).hexdigest())
 def test_partial_alpha_png_gray_backdrop(self):
  self.write(mode='RGBA');self.item['backdrop']='gray';m=self.success()[0];self.assertEqual(m['transparentFrames'],1);self.assertEqual(m['backdrop'],'gray')
 def test_jpg_and_jpeg(self):
  for ext in ['jpg','jpeg']:
   with self.subTest(ext=ext):
    self.item['file']=f'still.{ext}';self.write(self.item['file'],'JPEG');self.assertEqual(self.success()[0]['mime'],'image/jpeg')
 def test_static_webp(self):
  self.item['file']='still.webp';self.write('still.webp','WEBP');self.assertEqual(self.success()[0]['mime'],'image/webp')
 def test_static_larger_than_gif_limit(self):
  self.write(size=(1800,1024));self.assertEqual(self.success()[0]['width'],1800)
 def test_dimensions_over_limit(self):
  self.write(size=(2049,1));self.fail_closed()
 def test_bytes_over_limit(self):
  self.write();p=self.assets/'still.png';p.write_bytes(p.read_bytes()+b'\0'*(512*1024));self.fail_closed()
 def test_mismatched_extension(self):
  self.write(fmt='JPEG');self.fail_closed()
 def test_truncated_png(self):
  path=self.write();path.write_bytes(path.read_bytes()[:40]);self.fail_closed()
 def test_svg_and_url_rejected(self):
  (self.assets/'still.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>bad()</script></svg>')
  for file in ['still.svg','https://example.invalid/meme.png','../still.png']:
   with self.subTest(file=file):
    self.item['file']=file;self.fail_closed()
 def test_animated_png_and_webp_rejected_not_flattened(self):
  for ext,fmt in [('png','PNG'),('webp','WEBP')]:
   with self.subTest(ext=ext):
    self.item['file']=f'still.{ext}'
    a=Image.new('RGB',(24,32),'red');b=Image.new('RGB',(24,32),'green')
    a.save(self.assets/self.item['file'],format=fmt,save_all=True,append_images=[b],duration=100,loop=0)
    with Image.open(self.assets/self.item['file']) as im:self.assertGreater(im.n_frames,1)
    self.fail_closed()
 def test_fully_transparent_rejected(self):
  Image.new('RGBA',(32,32)).save(self.assets/'still.png');self.fail_closed()
 def test_static_matte_rejected(self):
  self.write();self.item['matte']='#414142';self.fail_closed()
 def test_static_build_failure_invalidates_prior_build(self):
  self.write();self.success('--site-project-id','appgprj_synthetic')
  (self.assets/'still.png').write_bytes(b'broken');self.fail_closed('--site-project-id','appgprj_synthetic')
 def test_mixed_catalog_and_static_removal(self):
  still=self.write()
  frames=[]
  for x in [1,12]:
   im=Image.new('RGBA',(32,32));ImageDraw.Draw(im).rectangle((x,4,x+4,10),fill=(255,70,70,255));frames.append(im)
  frames[0].save(self.assets/'move.gif',save_all=True,append_images=frames[1:],duration=[120,180],loop=0,disposal=2)
  anim={**self.item,'id':'move','label':'动图','file':'move.gif'}
  m=self.success(catalog=[self.item,anim]);self.assertEqual([x['loopMs'] for x in m],[0,300])
  before=(self.root/'dist/server/index.js').read_text()
  self.assertIn('image/png',before);self.assertIn('image/gif',before)
  self.success(catalog=[anim]);after=(self.root/'dist/server/index.js').read_text()
  import base64
  self.assertNotIn(base64.b64encode(still.read_bytes()).decode(),after);self.assertTrue(still.exists())
if __name__=='__main__':unittest.main(verbosity=2)
