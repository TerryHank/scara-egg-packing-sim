"""Software preview from Omniverse USD output. No Blender simulation."""
import bpy, sys, json, math
from pathlib import Path
from mathutils import Matrix
from time import monotonic
d=Path(__file__).resolve().parent
spec=json.loads((d/'outputs'/'preview_input.json').read_text())
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
target=Path(args[0]) if args else d/'outputs'/'frames'
limit=int(args[1]) if len(args)>1 else spec['frames']
target.mkdir(exist_ok=True,parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.world=bpy.data.worlds.new('Studio')
scene.world.color=(.10,.13,.18)
objs={};materials={}
for path,kind,rgb,alpha,tr,group,params in spec['objects']:
    name=path.rsplit('/',1)[1]
    # The front wall is transparent in SDF; Workbench does not render opacity.
    # For this preview only, remove its center so the lower stack can be seen.
    if '/case_4_by_2/front' in path:continue
    if kind=='Cube':
        bpy.ops.mesh.primitive_cube_add(size=1)
        obj=bpy.context.object
    elif kind=='Cylinder':
        bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=params[0],depth=params[1])
        obj=bpy.context.object
    else:
        verts,faces=params
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(verts,[],faces);mesh.update()
        obj=bpy.data.objects.new(name,mesh);scene.collection.objects.link(obj)
    obj.name=name
    obj.matrix_world=Matrix(tr).transposed()
    local=obj.matrix_world.copy()
    if group:objs.setdefault(group,[]).append((obj,local))
    key=tuple(rgb)
    if key not in materials:
        mat=bpy.data.materials.new(name)
        mat.diffuse_color=(*rgb,1)
        materials[key]=mat
    obj.data.materials.append(materials[key])
for name,tr,lens,sensor in spec['cameras']:
    data=bpy.data.cameras.new(name); data.sensor_fit='HORIZONTAL'
    data.lens=lens;data.sensor_width=sensor;data.clip_end=30
    obj=bpy.data.objects.new(name,data);scene.collection.objects.link(obj)
    obj.matrix_world=Matrix(tr).transposed()
    if name=='main':scene.camera=obj
scene.render.engine='BLENDER_WORKBENCH'
s=scene.display.shading
s.light='STUDIO';s.studiolight_rotate_z=.65;s.color_type='MATERIAL'
s.show_cavity=True;s.cavity_type='BOTH';s.curvature_ridge_factor=1.2;s.curvature_valley_factor=1
s.show_shadows=True;s.show_object_outline=False
s.background_type='WORLD'
scene.render.resolution_x=704;scene.render.resolution_y=396;scene.render.resolution_percentage=100
scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=85
scene.display.render_aa='FXAA'
scene.view_settings.view_transform='Standard'
begin=monotonic()
for i in range(min(limit,spec['frames'])):
    for group,samples in spec['keys'].items():
        m=Matrix(samples[i]).transposed()
        for obj,local in objs.get(group,[]):obj.matrix_world=m@local
    scene.render.filepath=str(target/f'{i:04d}.jpg')
    bpy.ops.render.render(write_still=True)
    if i%40==0:print(f'RENDER {i} elapsed={monotonic()-begin:.2f}s',flush=True)
print(f'RENDER_DONE frames={min(limit,spec["frames"])} seconds={monotonic()-begin:.2f}',flush=True)
