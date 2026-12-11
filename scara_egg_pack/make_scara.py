from pathlib import Path
from math import pi
import base_scene as prev
root=Path(__file__).resolve().parent
world=list(prev.world[:4])
world[0]=world[0].replace('egg_pack_humble','scara_egg_pack')
BX=.296; FL=.828; RIM=.989; L=.55; W=.326; T=.006
D=(.104,.254,.074)
v,part,model=prev.v,prev.part,prev.model
white=(.82,.86,.87); dark=(.105,.145,.17); silver=(.57,.64,.67)
table=(.31,.40,.44); kraft=(.69,.38,.19); inner=(.76,.49,.28)
world.append(model('carton_table',(BX,0,0),parts=[
 part('surface',(0,0,FL-.026),(.65,.40,.032),table),
 *[part(f'leg{i}',(x,y,(FL-.042)/2),(.042,.042,FL-.042),table)
   for i,(x,y) in enumerate([(-.304,-.164),(-.304,.164),(.304,-.164),(.304,.164)])]
]))
z=(RIM+FL)*.5; h=RIM-FL
world.append(model('case_4_by_2',(BX,0,0),parts=[
 part('floor',(0,0,FL-.005),(L,W,.010),inner),
 part('front',(0,-W/2+T/2,z),(L,T,h),kraft,transparent=.57),
 part('back',(0,W/2-T/2,z),(L,T,h),inner),
 part('wall_left',(-L/2+T/2,0,z),(T,W-2*T,h),inner),
 part('wall_right',(L/2-T/2,0,z),(T,W-2*T,h),kraft)
]))
for i in range(8):
 color=(.97,.79,.43) if i<4 else (.83,.93,.92)
 world.append(model(f'carton_{i+1}',(-.140-(i+1)*.143,0,.942),'dynamic',parts=[part('egg_pack_proxy',(0,0,0),D,color)]))
world.append(model('scara_stand',(.147,.395,0),parts=[
 part('pedestal',(0,0,.49),(.158,.16,.98),table),
 part('mount_plate',(0,0,1.004),(.26,.240,.039),dark)
]))
def mesh(name,b,pose,col):
 f=(root/'assets'/b).as_posix()
 return f'<visual name="{name}"><pose>{v(pose)}</pose><geometry><mesh><uri>file://{f}</uri></mesh></geometry><material><ambient>{v((*col,1))}</ambient><diffuse>{v((*col,1))}</diffuse><specular>.32 .32 .32 1</specular></material></visual>'
def link(name,ref,pose,parts,m):
 reftext=f' relative_to="{ref}"' if ref else ''
 return f'<link name="{name}"><pose{reftext}>{v(pose)}</pose><gravity>false</gravity><inertial><mass>{m}</mass><inertia><ixx>.01</ixx><iyy>.01</iyy><izz>.01</izz></inertia></inertial>'+''.join(parts)+'</link>'
def joint(name,parent,child,kind,axis=(0,0,1),lim=(-3.14,3.14)):
 a='' if kind=='fixed' else f'<axis><xyz>{v(axis)}</xyz><limit><lower>{lim[0]}</lower><upper>{lim[1]}</upper><velocity>20</velocity><effort>1000</effort></limit><dynamics><damping>.02</damping></dynamics></axis>'
 return f'<joint name="{name}" type="{kind}"><parent>{parent}</parent><child>{child}</child>{a}</joint>'
arm=['<model name="epson_t6_robotiq" canonical_link="base"><pose>.147 .395 1.027 0 0 -1.570796326795</pose><static>false</static><self_collide>false</self_collide>']
arm.append(link('base','',(0,0,0,0,0,0),[mesh('epson_base','epson_base.obj',(-.06,0,0,0,0,0),white)],8))
arm.append(link('upper','base',(0,0,.22,0,0,0),[mesh('epson_base_arm','epson_base_arm.obj',(0,.0045,-.024,0,0,0),white)],2))
arm.append(link('lower','upper',(.310,.005,-.004,0,0,0),[mesh('epson_arm','epson_arm.obj',(-.007,-.005,.04,0,0,0),white)],2))
arm.append(link('lift','lower',(.2545,-.005,-.034,0,0,0),[mesh('epson_shaft','epson_shaft.obj',(0,0,.422,0,0,0),silver)],.6))
arm.append(link('gripper','lift',(0,0,0,0,0,0),[
 mesh('robotiq_housing','robotiq_base.stl',(0,0,0,pi,0,pi/2),dark),
 part('adapter',(0,0,.007),(.037,.049),silver,False,'cylinder'),
 part('slider_bridge',(0,0,-.098),(.145,.034,.012),silver,False)],.78))
for left in (True,False):
 name='jaw_a' if left else 'jaw_b'; s=1 if left else -1
 arm.append(link(name,'gripper',(s*.0523,0,0,0,0,0),[
  part('carrier',(s*.002,0,-.100),(.012,.041,.016),dark,False),
  part('thin_finger',(s*.0025,0,-.119),(.005,.026,.042),silver,False),
  part('tip',(s*.0025,0,-.136),(.005,.036,.018),dark,False)],.09))
arm += [joint('base_anchor','world','base','fixed'),
 joint('j1','base','upper','revolute',lim=(-2.304,2.304)),
 joint('j2','upper','lower','revolute',lim=(-2.6,2.6)),
 joint('j3','lower','lift','prismatic',lim=(-.2,0)),
 joint('j4','lift','gripper','revolute'),
 joint('jawL','gripper','jaw_a','prismatic',(1,0,0),lim=(0,.018)),
 joint('jawR','gripper','jaw_b','prismatic',(-1,0,0),lim=(0,.018)),
 '</model>']
world.append(''.join(arm))
def cam(name,e,a,w,h,fov,yaw=None):
 return prev.camera(name,e,a,w,h,fov,yaw).replace('<update_rate>15','<update_rate>12')
world.extend([cam('main',(.85,-1.97,1.97),(-.38,.060,.975),880,496,.92),
              cam('top',(-.35,0,2.90),(-.35,0,.83),480,270,1.01,yaw=pi/2),
              '</world></sdf>'])
(root/'scara_pack.sdf').write_text(''.join(world))
