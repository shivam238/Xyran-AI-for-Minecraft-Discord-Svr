"""Build against operator-supplied Paper and Fabric 26.3 dependencies (read-only)."""
import argparse, hashlib, os, subprocess, tempfile, zipfile
from pathlib import Path
root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument('--paper-libraries', required=True,type=Path)
p.add_argument('--launcher-libraries', required=True,type=Path)
p.add_argument('--fabric-api', required=True,type=Path)
args=p.parse_args()
def run(*cmd):
    subprocess.run(list(map(str,cmd)), check=True)
def build(component, cp, work, name):
    src=root/component
    out=work/name
    out.mkdir()
    classpath=os.pathsep.join(map(str,cp))
    run('javac','--release','25','-proc:none','-encoding','UTF-8','-cp',classpath,'-d',out,*sorted((src/'src').rglob('*.java')))
    if (src/'test').exists():
        tests=work/'tests'
        run('javac','--release','25','-proc:none','-cp',str(out)+os.pathsep+classpath,'-d',tests,*sorted((src/'test').rglob('*.java')))
        run('java','-ea','-cp',os.pathsep.join([str(tests),str(out),classpath]),'ai.xyran.Test')
    run('jar','--create','--date=2026-01-01T00:00:00Z','--file',root/'dist'/name,'-C',out,'.','-C',src/'resources','.')
(root/'dist').mkdir(exist_ok=True)
(root/'.build').mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=root/'.build') as d:
    w=Path(d)
    libs=sorted(args.paper_libraries.rglob('*.jar'),reverse=True)
    if not any('paper-api-26.3' in f.name for f in libs): raise SystemExit('Paper 26.3 API required')
    build('minecraft-bridge',libs,w,'XyranBridge.jar')
    if not args.fabric_api.name.endswith('+26.3.jar'): raise SystemExit('Fabric API 26.3 required')
    libs=[args.launcher_libraries/'com/mojang/minecraft/26.3/minecraft-26.3-client.jar']
    for package in ['io/netty','it/unimi/dsi/fastutil','org/jspecify','net/fabricmc/fabric-loader','com/mojang/brigadier','com/mojang/datafixerupper']:
        libs.extend(sorted((args.launcher_libraries/package).rglob('*.jar'),reverse=True))
    with zipfile.ZipFile(args.fabric_api) as z:
        for n in z.namelist():
            if n.startswith('META-INF/jars/') and n.endswith('.jar'):
                f=w/Path(n).name
                f.write_bytes(z.read(n));libs.append(f)
    build('minecraft-client',libs,w,'XyranSharing.jar')
