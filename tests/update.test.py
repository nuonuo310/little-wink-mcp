"""Offline regression: changing a catalog cannot leak removed assets or leave a stale build."""
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SITE = "appgprj_synthetic"  # Local fixture, not a real Site.


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("src", "scripts"):
            shutil.copytree(ROOT / name, self.root / name)
        (self.root / "package.json").write_text('{"type":"module"}')
        (self.root / "little-surprises").mkdir()
        self.old = [
            self.make_asset(f"old{i}", f"旧表情{i}", (30 * i, 70, 190, 255), [100, 120])
            for i in range(1, 6)
        ]
        self.new = self.make_asset("new", "新表情", (240, 70, 10, 255), [80, 140, 220])

    def make_asset(self, id, label, color, delays):
        frames = []
        for i in range(len(delays)):
            im = Image.new("RGBA", (32, 32))
            ImageDraw.Draw(im).rectangle((2 + 7 * i, 5, 7 + 7 * i, 10), fill=color)
            frames.append(im)
        path = self.root / "little-surprises" / f"{id}.gif"
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=delays,
                       loop=0, disposal=2)
        return {"id": id, "label": label, "group": "测试", "use": "独立合成测试", "file": path.name}

    def build(self, catalog, *args):
        (self.root / "stickers.json").write_text(json.dumps(catalog, ensure_ascii=False))
        return subprocess.run([sys.executable, str(self.root / "scripts/build.py"), *args],
                              capture_output=True, text=True)

    def ok(self, catalog, *args):
        result = self.build(catalog, *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def bad(self, catalog, *args):
        result = self.build(catalog, *args)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def paths(self, private=False):
        output = self.root / ("dist-private" if private else "dist")
        report = output / "asset-report.json" if private else self.root / "build-asset-report.json"
        return output / "server/index.js", output / ".openai/hosting.json", report

    def assert_no_artifacts(self, private=False):
        for path in self.paths(private):
            self.assertFalse(path.exists(), f"Failed build retained generated artifact: {path.name}")

    def inspect(self, private=False):
        worker = self.paths(private)[0]
        # Call the actual generated Worker with in-memory HTTP Requests; no server/network.
        js = f'''
        import worker from {json.dumps(worker.as_uri())};
        const rpc=async(method,params)=> {{
          const response=await worker.fetch(new Request("http://local.invalid/mcp",{{
            method:"POST",headers:{{"content-type":"application/json"}},
            body:JSON.stringify({{jsonrpc:"2.0",id:1,method,params}})
          }}));
          const value=await response.json();
          if(value.error)throw new Error(JSON.stringify(value.error));
          return value.result;
        }};
        const tools=(await rpc("tools/list",{{}})).tools;
        const enumeration=tools.find(x=>x.name==="send_sticker").inputSchema.properties.state.enum;
        const list=(await rpc("tools/call",{{name:"list_stickers",arguments:{{}}}})).structuredContent;
        const resourceURI=tools.find(x=>x.name==="send_sticker")._meta.ui.resourceUri;
        const html=(await rpc("resources/read",{{uri:resourceURI}})).contents[0].text;
        const assets=JSON.parse(html.match(/const assets=(\\[.*?\\]);/s)[1]);
        const states={json.dumps([s["label"] for s in self.old+[self.new]], ensure_ascii=False)};
        const sends={{}};
        for(const state of states)sends[state]=await rpc("tools/call",{{name:"send_sticker",arguments:{{state}}}});
        console.log(JSON.stringify({{enumeration,list,assets,sends,html}}));
        '''
        result = subprocess.run(["node", "--input-type=module", "-e", js],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_catalog_update_revokes_old_assets_without_deleting_source_files(self):
        self.ok(self.old)
        before = self.inspect()
        self.assertEqual(before["enumeration"], [s["label"] for s in self.old])
        self.assertEqual(before["list"]["count"], 5)
        self.assertEqual(len(before["assets"]), 5)
        # Same directory still contains all five old physical GIFs plus the new one.
        self.ok([self.new])
        after = self.inspect()
        self.assertEqual(after["enumeration"], [self.new["label"]])
        self.assertEqual(after["list"], {"count": 1, "stickers": [
            {k: self.new[k] for k in ("id","label","group","use")}
        ]})
        self.assertEqual(len(after["assets"]), 1)
        actual = base64.b64decode(after["assets"][0]["image"], validate=True)
        self.assertEqual(actual, (self.root / "little-surprises/new.gif").read_bytes())
        self.assertEqual(after["assets"][0]["loopMs"], 440)
        self.assertEqual(after["sends"]["新表情"]["structuredContent"]["loopMs"], 440)
        for old in self.old:
            source = self.root / "little-surprises" / old["file"]
            self.assertTrue(source.is_file())
            self.assertTrue(after["sends"][old["label"]]["isError"])
            self.assertNotIn(base64.b64encode(source.read_bytes()).decode(), after["html"])
        self.assertEqual(len(list((self.root/"little-surprises").glob("*.gif"))), 6)

    def test_failed_asset_rebuild_revokes_all_normal_generated_artifacts(self):
        self.ok([self.new], "--site-project-id", SITE)
        self.assertTrue(all(p.is_file() for p in self.paths()))
        self.bad([{**self.new, "file": "missing.gif"}], "--site-project-id", SITE)
        self.assert_no_artifacts()
        self.ok([self.new])
        self.assertEqual(self.inspect()["enumeration"], ["新表情"])

    def test_bad_site_id_after_success_does_not_leave_a_stale_manifest_or_worker(self):
        self.ok([self.new], "--site-project-id", SITE)
        self.bad([self.new], "--site-project-id", "https://wrong.invalid")
        self.assert_no_artifacts()

    def test_private_failure_does_not_leave_stale_private_worker_or_touch_normal_build(self):
        self.ok([self.new], "--site-project-id", SITE)
        normal = {p: p.read_bytes() for p in self.paths()}
        self.ok(self.old, "--private-test")
        self.assertTrue(self.paths(True)[0].is_file())
        self.bad([{**self.new, "file": "missing.gif"}], "--private-test")
        self.assert_no_artifacts(True)
        for path, data in normal.items():
            self.assertEqual(path.read_bytes(), data)

    def test_template_like_user_text_is_preserved_as_data(self):
        entry = {**self.new, "group":"普通 <script> & 分组",
                 "use":"文本示例 /*__WIDGET__*/null 与 /*__CATALOG__*/null"}
        self.ok([entry])
        result = self.inspect()
        self.assertEqual(result["list"]["stickers"][0]["use"], entry["use"])
        self.assertEqual(result["assets"][0]["group"], entry["group"])
        self.assertNotIn("<script> & 分组", result["html"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
