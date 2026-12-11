"""Transfer actual USD scene/time samples to Blender when its USD importer is unavailable."""
from pathlib import Path
import sys,json, math
from pxr import Usd,UsdGeom,Gf
D=Path(__file__).parent
f=D/'outputs'/(sys.argv[1] if len(sys.argv)>1 else 'packaging_replay.usda')
stage=Usd.Stage.Open(str(f))
tc=stage.GetTimeCodesPerSecond()
def matrix(m):return [list(r) for r in m]
static=[]; cameras=[]; dynamic={}
for p in stage.Traverse():
    path=str(p.GetPath())
    if p.GetTypeName()=='Camera':
        c=UsdGeom.Camera(p)
        cameras.append([p.GetName(),matrix(UsdGeom.XformCache().GetLocalToWorldTransform(p)),c.GetFocalLengthAttr().Get(),c.GetHorizontalApertureAttr().Get()])
    if p.GetTypeName() not in ['Cube','Cylinder','Mesh']: continue
    g=UsdGeom.Gprim(p)
    if g.ComputeVisibility()==UsdGeom.Tokens.invisible:continue
    clr=list(g.GetDisplayColorAttr().Get()[0]); alpha=g.GetDisplayOpacityAttr().Get()[0]
    x=UsdGeom.Xformable(p).GetLocalTransformation()
    if p.GetTypeName()=='Mesh':
        q=UsdGeom.Mesh(p)
        pts=[list(v) for v in q.GetPointsAttr().Get()]; sizes=q.GetFaceVertexCountsAttr().Get(); ids=q.GetFaceVertexIndicesAttr().Get()
        faces=[]; i=0
        for s in sizes:
            faces.append(list(ids[i:i+s])); i+=s
        params=[pts,faces]
    elif p.GetTypeName()=='Cylinder':
        q=UsdGeom.Cylinder(p);params=[q.GetRadiusAttr().Get(),q.GetHeightAttr().Get()]
    else:params=[]
    group=str(p.GetParent().GetPath())
    if group.startswith('/World/SCARA/') or group.startswith('/World/Cartons/'):
        dynamic.setdefault(group,[])
    else:
        x=UsdGeom.XformCache(Usd.TimeCode(0)).GetLocalToWorldTransform(p); group=''
    static.append([path,p.GetTypeName(),clr,alpha,matrix(x),group,params])
rate=12
n=max(1,math.ceil(float(stage.GetEndTimeCode())/tc*rate))
for group in dynamic:
    x=UsdGeom.Xformable(stage.GetPrimAtPath(group))
    dynamic[group]=[matrix(x.GetLocalTransformation(Usd.TimeCode(i/rate*tc))) for i in range(n)]
(D/'outputs'/'preview_input.json').write_text(json.dumps(dict(objects=static,cameras=cameras,keys=dynamic,fps=rate,frames=n),separators=(',',':')))
print(f'SCENE_EXPORT frames={n} objects={len(static)} cameras={len(cameras)}')
