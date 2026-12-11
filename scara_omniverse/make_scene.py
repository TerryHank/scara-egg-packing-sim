import math, struct
from pathlib import Path
import xml.etree.ElementTree as ET
from pxr import Gf,Sdf,Usd,UsdGeom,UsdLux,UsdPhysics,UsdShade,Tf
from motion import *
ROOT=Path(__file__).resolve().parent
SRC=ROOT/'incoming'/'scara_egg_pack'
OUT=ROOT/'outputs'
def vals(s):
    return tuple(map(float,s.split()))
def pmat(e):
    return pose(vals(e.findtext('pose','0 0 0 0 0 0')))
def gfmat(m):
    # USD Gf uses row vectors; internal FK above uses column vectors.
    return Gf.Matrix4d(*(float(v) for v in m.T.ravel()))
def path_id(n):
    return Tf.MakeValidIdentifier(n)

def mesh_geo(pr, f):
    points=[]; counts=[]; ids=[]
    if f.suffix.lower()=='.obj':
        for ln in f.read_text().splitlines():
            if ln.startswith('v '): points.append(tuple(map(float,ln.split()[1:4])))
            if ln.startswith('f '):
                poly=[]
                for a in ln.split()[1:]:
                    k=int(a.split('/')[0]); poly.append(k-1 if k>0 else len(points)+k)
                counts.append(len(poly)); ids.extend(poly)
    else:
        raw=f.read_bytes(); n=struct.unpack_from('<I',raw,80)[0]
        assert len(raw)==84+50*n
        for i in range(n):
            v=struct.unpack_from('<12fH',raw,84+50*i)
            counts.append(3); ids.extend(range(len(points),len(points)+3))
            points.extend((v[3:6],v[6:9],v[9:12]))
    assert points and counts and len(ids)==sum(counts) and min(ids)>=0 and max(ids)<len(points)
    pr.CreatePointsAttr(points); pr.CreateFaceVertexCountsAttr(counts); pr.CreateFaceVertexIndicesAttr(ids)
    pr.CreateSubdivisionSchemeAttr('none'); pr.CreateDoubleSidedAttr(True)
    a=np.asarray(points,dtype=float)
    pr.CreateExtentAttr([Gf.Vec3f(*a.min(axis=0)),Gf.Vec3f(*a.max(axis=0))])

def shape(stage, path, thing, *, collide=False, hidden=False, contactmat=None):
    geom=thing.find('geometry'); tf=pmat(thing)
    if geom.find('box') is not None:
        p=UsdGeom.Cube.Define(stage,path);p.CreateSizeAttr(1.0)
        tf[:3,:3] = tf[:3,:3] @ np.diag(vals(geom.findtext('box/size')))
    elif geom.find('cylinder') is not None:
        p=UsdGeom.Cylinder.Define(stage,path);p.CreateAxisAttr(UsdGeom.Tokens.z)
        p.CreateRadiusAttr(float(geom.findtext('cylinder/radius')))
        p.CreateHeightAttr(float(geom.findtext('cylinder/length')))
    elif geom.find('mesh') is not None:
        p=UsdGeom.Mesh.Define(stage,path)
        src=SRC/'assets'/Path(geom.findtext('mesh/uri')).name
        mesh_geo(p,src)
        p.GetPrim().CreateAttribute('source:meshName',Sdf.ValueTypeNames.String,custom=True).Set(src.name)
    else: raise ValueError(ET.tostring(thing))
    p.AddTransformOp().Set(gfmat(tf))
    if not hidden:
        col=vals(thing.findtext('material/diffuse','.6 .6 .6 1'))[:3]
        alpha=1-float(thing.findtext('transparency','0'))
        p.CreateDisplayColorAttr([Gf.Vec3f(*col)])
        p.CreateDisplayOpacityAttr([alpha])
        mn='M_'+'_'.join(f'{round(n*255):03d}' for n in (*col,alpha))
        mpath='/World/Materials/'+mn
        mat=UsdShade.Material.Get(stage,mpath)
        if not mat:
            mat=UsdShade.Material.Define(stage,mpath)
            sh=UsdShade.Shader.Define(stage,mpath+'/Preview')
            sh.CreateIdAttr('UsdPreviewSurface')
            sh.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*col))
            sh.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.56)
            sh.CreateInput('opacity',Sdf.ValueTypeNames.Float).Set(alpha)
            mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(),'surface')
        UsdShade.MaterialBindingAPI.Apply(p.GetPrim()).Bind(mat)
    else:
        p.CreateVisibilityAttr(UsdGeom.Tokens.invisible)
    if collide:
        UsdPhysics.CollisionAPI.Apply(p.GetPrim())
        if contactmat:
            UsdShade.MaterialBindingAPI.Apply(p.GetPrim()).Bind(contactmat,materialPurpose='physics')
    return p

def make():
    OUT.mkdir(exist_ok=True)
    file=OUT/'workcell.usdc'
    file.unlink(missing_ok=True)
    stage=Usd.Stage.CreateNew(str(file))
    UsdGeom.SetStageUpAxis(stage,UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage,1)
    UsdPhysics.SetStageKilogramsPerUnit(stage,1)
    stage.SetStartTimeCode(0);stage.SetEndTimeCode(0);stage.SetTimeCodesPerSecond(50);stage.SetFramesPerSecond(25)
    world=UsdGeom.Xform.Define(stage,'/World')
    stage.SetDefaultPrim(world.GetPrim())
    grav=UsdPhysics.Scene.Define(stage,'/World/Physics')
    grav.CreateGravityDirectionAttr(Gf.Vec3f(0,0,-1)); grav.CreateGravityMagnitudeAttr(9.81)
    UsdGeom.Scope.Define(stage,'/World/Materials')
    mat=UsdShade.Material.Define(stage,'/World/Materials/Contact')
    ph=UsdPhysics.MaterialAPI.Apply(mat.GetPrim())
    ph.CreateStaticFrictionAttr(.58);ph.CreateDynamicFrictionAttr(.58);ph.CreateRestitutionAttr(0.)
    w=ET.parse(SRC/'scara_pack.sdf').getroot().find('world')
    for group in ('Workcell','Cameras','SCARA','Cartons'):
        UsdGeom.Xform.Define(stage,'/World/'+group)
    for m in w.findall('model'):
        n=m.get('name'); lm=m.find('link')
        if n in ('main','top'):
            cam=UsdGeom.Camera.Define(stage,'/World/Cameras/'+n)
            tf=pmat(m)
            # Gazebo frame is forward +X, left +Y, up +Z. USD camera forward is -Z.
            basis=np.array(((0,0,-1),(-1,0,0),(0,1,0)))
            tf[:3,:3]=tf[:3,:3]@basis
            cam.AddTransformOp().Set(gfmat(tf))
            camera=lm.find('sensor/camera')
            w_px=int(camera.findtext('image/width')); h_px=int(camera.findtext('image/height'))
            a=36.
            cam.CreateHorizontalApertureAttr(a);cam.CreateVerticalApertureAttr(a*h_px/w_px)
            cam.CreateFocalLengthAttr(a/(2*math.tan(float(camera.findtext('horizontal_fov'))/2)))
            cam.CreateClippingRangeAttr(Gf.Vec2f(.04,30.))
        elif n=='epson_t6_robotiq':
            ref=links(ik(desired(-1,0)))
            for l in m.findall('link'):
                p='/World/SCARA/'+l.get('name')
                x=UsdGeom.Xform.Define(stage,p)
                x.AddTransformOp().Set(gfmat(ref[l.get('name')]))
                for v in l.findall('visual'):
                    shape(stage,p+'/'+path_id(v.get('name')),v)
        else:
            dynamic=n.startswith('carton_') and n[7:].isdigit()
            p=('/World/Cartons/' if dynamic else '/World/Workcell/')+path_id(n)
            body=UsdGeom.Xform.Define(stage,p)
            body.AddTransformOp().Set(gfmat(pmat(m)))
            if dynamic:
                UsdPhysics.RigidBodyAPI.Apply(body.GetPrim()).CreateRigidBodyEnabledAttr(True)
                assert body.GetPrim().AddAppliedSchema("PhysxContactReportAPI")
                body.GetPrim().CreateAttribute("physxContactReport:threshold",Sdf.ValueTypeNames.Float).Set(0.)
                mass=UsdPhysics.MassAPI.Apply(body.GetPrim())
                mass.CreateMassAttr(float(lm.findtext('inertial/mass')))
                mass.CreateDiagonalInertiaAttr(Gf.Vec3f(*(float(lm.findtext('inertial/inertia/'+s)) for s in ('ixx','iyy','izz'))))
            cols={c.get('name').removesuffix('_col'):c for c in lm.findall('collision')}
            for v in lm.findall('visual'):
                label=v.get('name')
                col=cols.pop(label,None)
                shape(stage,p+'/'+path_id(label),v,collide=col is not None,contactmat=mat)
            for label,col in cols.items():
                shape(stage,p+'/'+path_id(label),col,collide=True,hidden=True,contactmat=mat)
    light=UsdLux.DistantLight.Define(stage,'/World/Lighting/Key')
    light.CreateIntensityAttr(2300);light.CreateAngleAttr(.53)
    light.AddRotateXYZOp().Set(Gf.Vec3f(24,-18,-24))
    stage.GetRootLayer().customLayerData={'purpose':'SCARA cell authored from original Gazebo SDF; dynamic CPU run is run_cpu.py.'}
    assert stage.GetRootLayer().Save()
    print(f"USD_ASSET_PASS prims={sum(1 for _ in stage.Traverse())}")
if __name__=='__main__':make()
