"""Open and inspect the SCARA project in NVIDIA Kit without an RTX viewport."""
from omni.kit_app import KitApp
import os,json
from pathlib import Path
here=Path(__file__).resolve().parent
runtime=Path(os.environ.get('OMNI_DEV_RUNTIME',f'/tmp/omniverse-dev-{os.getuid()}'))
opts=['--no-window','--portable-root',str(runtime/'kit-portable'),
      '--enable','omni.usd-1.20.1','--/app/enableStdoutOutput=true']
ext_dir=runtime/'kit-usd-exts'
if ext_dir.is_dir():
    opts+=['--ext-folder',str(ext_dir),'--/app/extensions/registryEnabled=false']
else:opts+=['--/app/extensions/registryEnabled=true']
app=KitApp()
app.startup(opts)
try:
    import omni.usd
    from pxr import Usd,UsdGeom,UsdPhysics
    ctx=omni.usd.get_context()
    stage_file=here/'outputs'/'packaging_replay.usda'
    assert ctx.open_stage(str(stage_file)),stage_file.name
    st=ctx.get_stage()
    assert st and st.GetDefaultPrim().GetPath().pathString=='/World'
    assert st.GetEndTimeCode()==2050 and st.GetTimeCodesPerSecond()==50
    assert UsdGeom.GetStageMetersPerUnit(st)==1
    for n in ('base','upper','lower','lift','gripper','jaw_a','jaw_b'):
        assert st.GetPrimAtPath('/World/SCARA/'+n)
    mesh_count=sum(p.GetTypeName()=='Mesh' for p in st.Traverse())
    assert mesh_count==5
    still_camera=True
    for n in ('main','top'):
        cam=st.GetPrimAtPath('/World/Cameras/'+n)
        assert cam.GetTypeName()=='Camera'
        for a in cam.GetAttributes():
            still_camera=still_camera and not a.GetNumTimeSamples()
    assert still_camera
    slots=(.098,.230,.362,.494)
    for i in range(8):
        obj=st.GetPrimAtPath('/World/Cartons/carton_'+str(i+1))
        assert obj and obj.GetAttribute('physics:rigidBodyEnabled').Get() is False
        xf=UsdGeom.Xformable(obj)
        lo=xf.GetLocalTransformation(Usd.TimeCode(0)).ExtractTranslation()
        hi=xf.GetLocalTransformation(Usd.TimeCode(2050)).ExtractTranslation()
        assert lo[0]<0 and abs(hi[0]-slots[i%4])<.004 and abs(hi[2]-(.865+.074*(i//4)))<.004
    jaw=st.GetPrimAtPath('/World/SCARA/jaw_a').GetAttribute('xformOp:transform')
    assert len(jaw.GetTimeSamples())==2051 and jaw.Get(0)!=jaw.Get(150)
    print('KIT_SCARA_STAGE_PASS '+json.dumps(dict(s=41.0,mesh_models=mesh_count,cartons=8,cameras_fixed=2,pose_keys=2051)),flush=True)
except Exception:
    import traceback
    traceback.print_exc()
    raise
else:
    app.shutdown()
