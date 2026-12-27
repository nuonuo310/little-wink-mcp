"""Zero-asset distribution self-test. All image test fixtures exist only in a temporary directory."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import re
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable

def run(root, *args, expect_success=True):
    result = subprocess.run(args, cwd=root, capture_output=True, text=True)
    if expect_success:
        if result.returncode != 0:
            print(result.stdout, result.stderr, file=sys.stderr)
            raise AssertionError(f"Local test failed: {args}")
    else:
        assert result.returncode != 0, f"Unexpected success: {args}"
    return result

def main():
    with tempfile.TemporaryDirectory(prefix="little-wink-test-") as tmp:
        root=Path(tmp)
        for name in ["src", "scripts", "tests"]:
            shutil.copytree(ROOT/name, root/name)
        shutil.copy2(ROOT/"package.json",root/"package.json")
        (root/"little-surprises").mkdir()
        (root/"stickers.json").write_text("[]\n",encoding="utf-8")
        for args, paths in [
            (["--site-project-id","appgprj_synthetic"], ["dist/server/index.js","dist/.openai/hosting.json","build-asset-report.json"]),
            (["--private-test"], ["dist-private/server/index.js","dist-private/.openai/hosting.json","dist-private/asset-report.json"])
        ]:
            r=run(root,PYTHON,"scripts/build.py",*args,expect_success=False)
            assert "清单为空或超限" in r.stderr
            assert all(not (root/p).exists() for p in paths)
            print("PASS empty catalog blocked:",args[0])
        # Original, non-character geometric test fixtures, not a public asset pack.
        labels=["探头","抱抱","跳舞","忙碌","晚安"]
        catalog=[]
        for i,label in enumerate(labels):
            file=f"fixture{i}.gif"
            frames=[]
            for x in (3,12,21):
                im=Image.new("RGBA",(32,32),(0,0,0,0))
                ImageDraw.Draw(im).rectangle((x,6,x+5,13),fill=(40+30*i,120,185,255))
                frames.append(im)
            frames[0].save(root/"little-surprises"/file, save_all=True, append_images=frames[1:], duration=[100,200,300],loop=0,disposal=2)
            item=dict(id=f"fixture{i}",label=label,group="合成测试",use="临时测试用途，不是发行表情",file=file)
            if i==3: item["backdrop"]="gray"
            catalog.append(item)
        for i,(ext,fmt) in enumerate([("png","PNG"),("jpg","JPEG"),("jpeg","JPEG"),("webp","WEBP")]):
            file=f"static{i}.{ext}"
            im=Image.new("RGBA",(96,48),(0,0,0,0)) if fmt=="PNG" else Image.new("RGB",(96,48),(235,200,180))
            ImageDraw.Draw(im).rectangle((10,6,50,39),fill=(60,120,180,255) if fmt=="PNG" else (60,120,180))
            im.save(root/"little-surprises"/file,format=fmt)
            catalog.append(dict(id=f"static{i}",label=["图片一","图片二","图片三","图片四"][i],group="合成测试",use="临时静态测试，不是发行表情",file=file))
        (root/"stickers.json").write_text(json.dumps(catalog,ensure_ascii=False),encoding="utf-8")
        run(root,PYTHON,"scripts/build.py")
        assert not (root/"dist/.openai/hosting.json").exists()
        run(root,PYTHON,"scripts/build.py","--private-test")
        js=run(root,"node","--test","tests/mcp.test.mjs","tests/bridge.test.mjs")
        print(js.stdout,end="")
        match=re.search(r"(?:#|ℹ)\s*pass\s+(\d+)",js.stdout)
        assert match
        count=int(match.group(1))
        for f in ("tests/build.test.py","tests/update.test.py","tests/static.test.py"):
            result=run(root,PYTHON,f)
            print(result.stderr,end="")
            match=re.search(r"Ran (\d+) tests?",result.stderr)
            assert match
            count+=int(match.group(1))
        print(f"PASS {count+2}/{count+2} (two empty-template gates + regression cases)")
        if os.environ.get("LW_BROWSER_TEST")=="1":
            browser=run(root,"node","tests/browser.mjs")
            print(browser.stdout,end="")
    print("Test fixtures cleaned up; no image fixtures or build outputs written to project.")

if __name__=="__main__": main()
