import csv
import importlib.metadata as md
import json
import os
from pathlib import Path

os.environ.setdefault('WARP_CACHE_PATH', '/tmp/omniverse-warp-cache')
from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade
import MaterialX as mx
from ovphysx import PhysX, PhysXConfig
from ovphysx.population import physics_population_descs
from ovphysx.types import SimObjectType
import ovstage
from ovphysx.samples.python_samples.schema_support import physx_schema_paths
from ovphysx import newton_schema_root

root = Path(__file__).resolve().parents[1]
out = root / 'demo'
out.mkdir(exist_ok=True)
file = out / 'carton_drop.usda'
if file.exists():
    file.unlink()
usd = Usd.Stage.CreateNew(str(file))
UsdGeom.SetStageUpAxis(usd, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(usd, 1.0)
world = UsdGeom.Xform.Define(usd, '/World')
usd.SetDefaultPrim(world.GetPrim())
grav = UsdPhysics.Scene.Define(usd, '/World/Physics')
grav.CreateGravityDirectionAttr(Gf.Vec3f(0, 0, -1))
grav.CreateGravityMagnitudeAttr(9.81)

def box(name, center, size, color, dynamic=False):
    xform = UsdGeom.Xform.Define(usd, f'/World/{name}')
    xform.AddTranslateOp().Set(Gf.Vec3d(*center))
    cube = UsdGeom.Cube.Define(usd, f'/World/{name}/Geometry')
    cube.CreateSizeAttr(1.0)
    cube.AddScaleOp().Set(Gf.Vec3f(*size))
    cube.CreateDisplayColorAttr([Gf.Vec3f(*color)])
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    if dynamic:
        UsdPhysics.RigidBodyAPI.Apply(xform.GetPrim())
        UsdPhysics.MassAPI.Apply(xform.GetPrim()).CreateMassAttr(0.12)
    return cube.GetPrim()

cardboard = (.55, .31, .13)
box('Bottom', (0, 0, -.015), (.55, .326, .03), cardboard)
box('Left', (-.2675, 0, .0805), (.015, .326, .161), cardboard)
box('Right', (.2675, 0, .0805), (.015, .326, .161), cardboard)
box('Front', (0, -.1555, .0805), (.520, .015, .161), cardboard)
box('Back', (0, .1555, .0805), (.520, .015, .161), cardboard)
lower = box('LowerCarton', (0, 0, .30), (.104, .254, .074), (1., .75, .09), dynamic=True)
box('UpperCarton', (0, 0, .53), (.104, .254, .074), (.97, .93, .67), dynamic=True)
mat = UsdShade.Material.Define(usd, '/World/CartonMaterial')
surf = UsdShade.Shader.Define(usd, '/World/CartonMaterial/Preview')
surf.CreateIdAttr('UsdPreviewSurface')
surf.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(1,.75,.09))
mat.CreateSurfaceOutput().ConnectToSource(surf.ConnectableAPI(), 'surface')
UsdShade.MaterialBindingAPI.Apply(lower).Bind(mat)
assert usd.GetRootLayer().Save()
stage0 = Usd.Stage.Open(str(file))
assert stage0.GetDefaultPrim().GetPath().pathString == '/World'
assert UsdGeom.GetStageMetersPerUnit(stage0) == 1.0
assert stage0.GetPrimAtPath('/World/UpperCarton').HasAPI(UsdPhysics.RigidBodyAPI)
assert UsdShade.MaterialBindingAPI(stage0.GetPrimAtPath('/World/LowerCarton/Geometry')).ComputeBoundMaterial()[0]
count = sum(1 for _ in stage0.Traverse())
with (out/'python_materialx.mtlx').open('w') as f:
    doc = mx.createDocument()
    n = doc.addNode('standard_surface', 'carton', 'surfaceshader')
    n.addInput('base_color', 'color3').setValue(mx.Color3(1,.75,.09))
    f.write(mx.writeToXmlString(doc))
doc2 = mx.createDocument()
mx.readFromXmlFile(doc2, str(out/'python_materialx.mtlx'))
ok, reason = doc2.validate()
assert ok and doc2.getNode('carton'), reason

PhysX.set_cpu_mode(True)
physx = PhysX(config=PhysXConfig(num_threads=2))
stage = ovstage.Stage("carton_drop_cpu")
trace = []
try:
    pop = ovstage.population
    assert pop.available() and PhysX.get_cpu_mode()
    pop.register_usd_schemas([*[str(p) for p in physx_schema_paths()], str(newton_schema_root())])
    pop.open_usd_with_desc(stage, str(file), ordinal=1, time=pop.DEFAULT_TIME, descs=physics_population_descs())
    stage.advance_write_floor(ordinal=1).wait()
    physx.wait_task(physx.attach_ovstage(stage, read_ordinal=1))

    def position(prim):
        with physx.read_sync(SimObjectType.RIGID_BODY, ['position'], pattern=prim) as r:
            rows = [t.numpy().copy() for g in r.groups for t in g.tensors]
        if len(rows) != 1 or rows[0].shape != (1, 3):
            raise RuntimeError((prim, [row.shape for row in rows]))
        return float(rows[0][0,2])

    hz = 120
    for step in range(2 * hz + 1):
        if step % 4 == 0:
            trace.append((step/hz, position('/World/LowerCarton'), position('/World/UpperCarton')))
        if step < 2*hz:
            physx.step_sync(1/hz)
finally:
    if physx.is_stage_attached(stage):
        physx.wait_task(physx.detach_ovstage())
    stage.destroy()
    physx.destroy()

expect = (.037, .111)
assert abs(trace[0][1]-.30) < 1e-4 and abs(trace[0][2]-.53) < 1e-4, trace[0]
assert trace[5][1] < trace[0][1] - .05, trace[5]
last = trace[-1]
assert all(abs(last[i+1]-z) < .004 for i,z in enumerate(expect)), last
assert max(abs(trace[-2][i]-last[i]) for i in (1,2)) < .0003
with (out/'carton_height.csv').open('w',newline='') as f:
    w = csv.writer(f)
    w.writerow(['time_s','lower_z_m','upper_z_m'])
    w.writerows(trace)
result = {
    'tests': {'OpenUSD_scene_reopened': True, 'MaterialX_document_validated': True,
              'ovstage_population_passed': True, 'PhysX_CPU_box_stack_passed': True},
    'versions': {p:md.version(p) for p in ('usd-core','materialx','ovstage','ovphysx','warp-lang')},
    'usd_prim_count': count, 'steps': 2*hz, 'rate_hz': hz, 'initial_center_z_m': trace[0][1:],
    'expected_center_z_m': expect, 'final_center_z_m': last[1:],
    'scope': 'CPU physics with two cuboid cartons in an open box; no robot, rendering or Gazebo playback.'
}
(out/'cpu_result.json').write_text(json.dumps(result, indent=2)+'\n')
print(json.dumps(result, indent=2))
