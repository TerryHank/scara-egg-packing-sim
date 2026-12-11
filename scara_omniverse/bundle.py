from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,sys
ROOT=Path(__file__).resolve().parent
target=ROOT/'delivery'/'SCARA_Omniverse_仿真工程.zip'
files=['README.md','run.sh','setup_runtime.sh','requirements-linux-x86_64-py312.lock','motion.py','make_scene.py','run_cpu.py','kit_open.py',
       'export_preview.py','render_preview.py','compose_video.py','bundle.py',
       *['outputs/'+p for p in ('workcell.usdc','packaging_replay.usda','events.csv','contacts.csv','carton_poses.csv','validation.json')],
       *['evidence/'+p for p in ('source.json','make-scene.log','physx-cpu.log','kit-scara-stage.log')],
       *['incoming/scara_egg_pack/'+p for p in ('scara_pack.sdf','motion.inc','SOURCES.md','evidence/arm_actual.csv')]]
source=ROOT/'incoming/scara_egg_pack'
files += [str(n.relative_to(ROOT)) for n in sorted((source/'assets').iterdir()) if n.is_file()]
target.parent.mkdir(exist_ok=True)
sums=[]
def sanitized(p):
    data=(ROOT/p).read_bytes()
    if p.endswith('.log'):
        for a,b in [(str(ROOT),'[project]'),(str(ROOT.parent),'[workspace]'),(str(Path.home()),'[home]'),(str(Path('/tmp') / f'omniverse-dev-{__import__("os").getuid()}'),'[runtime]')]:
            data=data.replace(a.encode(),b.encode())
    return data
with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=6) as z:
    for p in files:
        data=sanitized(p)
        if p.endswith('.sh'):
            from zipfile import ZipInfo
            d=ZipInfo('scara_omniverse/'+p)
            d.create_system=3;d.external_attr=0o100755<<16
            z.writestr(d,data,compress_type=ZIP_DEFLATED)
        else:z.writestr('scara_omniverse/'+p,data)
        sums.append(hashlib.sha256(data).hexdigest()+'  '+p)
    z.writestr('scara_omniverse/SHA256SUMS','\n'.join(sums)+'\n')
with ZipFile(target) as z:
    assert z.testzip() is None and len(z.namelist())==len(files)+1
    assert 'NVIDIA_PHYSX_CPU_PACK_PASS 8/8' in z.read('scara_omniverse/evidence/physx-cpu.log').decode()
    assert 'KIT_SCARA_STAGE_PASS' in z.read('scara_omniverse/evidence/kit-scara-stage.log').decode()
print(target,target.stat().st_size)
