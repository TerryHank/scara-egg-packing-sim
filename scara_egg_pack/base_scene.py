from math import atan2,hypot,pi
from pathlib import Path
OUT=Path(__file__).resolve().parent
BOX_X=.288
BASE=.696
RIM=.880
BELT=.904
L,W=.490,.326
T=.006
TH=.012
D=(.104,.254,.074)
SLOTS=(.117,.231,.345,.459)
START=(-.229,-.394,-.559,-.724)
def v(vals): return ' '.join(f'{x:.8f}' for x in vals)
def model(name,pose,kind='static',parts=(),extra=''):
 x,y,z,*r=pose
 pos=v((x,y,z,*(r or (0,0,0))))
 inert='' if kind=='static' else '<inertial><mass>0.62</mass><inertia><ixx>0.00360</ixx><iyy>0.00085</iyy><izz>0.00389</izz></inertia></inertial>'
 return f'<model name="{name}"><pose>{pos}</pose><static>{str(kind=="static").lower()}</static><link name="body">{inert}'+''.join(parts)+extra+'</link></model>\n'
def part(name,loc,dims,col,coll=True,shape='box',transparent=0.,vis=True,rpy=(0,0,0)):
 pos=v((*loc,*rpy))
 shape_tag=(f'<box><size>{v(dims)}</size></box>' if shape=='box' else f'<cylinder><radius>{dims[0]}</radius><length>{dims[1]}</length></cylinder>')
 geom='<geometry>'+shape_tag+'</geometry>'
 s=(f'<collision name="{name}_col"><pose>{pos}</pose>{geom}<surface><friction><ode><mu>0.58</mu><mu2>0.58</mu2></ode></friction></surface></collision>' if coll else '')
 if vis:
  s+=f'<visual name="{name}"><pose>{pos}</pose>{geom}<transparency>{transparent}</transparency><material><ambient>{v((*col,1))}</ambient><diffuse>{v((*col,1))}</diffuse><specular>0.14 0.14 0.14 1</specular></material></visual>'
 return s
def camera(name,eye,aim,w,h,fov,yaw=None):
 dx,dy,dz=[b-a for a,b in zip(eye,aim)]
 pitch=atan2(-dz,hypot(dx,dy)); yaw=atan2(dy,dx) if yaw is None else yaw
 return model(name,(*eye,0,pitch,yaw),extra=f'<sensor name="{name}" type="camera"><always_on>true</always_on><topic>/egg_pack/{name}</topic><update_rate>15</update_rate><camera><horizontal_fov>{fov}</horizontal_fov><image><width>{w}</width><height>{h}</height><format>R8G8B8</format></image><clip><near>.04</near><far>30</far></clip></camera></sensor>')
world=['''<?xml version="1.0"?>
<sdf version="1.8"><world name="egg_pack_humble">
<physics name="egg_contact" type="dart"><max_step_size>0.005</max_step_size><real_time_factor>1</real_time_factor><real_time_update_rate>200</real_time_update_rate></physics>
<gravity>0 0 -9.81</gravity>
<plugin filename="ignition-gazebo-physics-system" name="ignition::gazebo::systems::Physics"/>
<plugin filename="ignition-gazebo-user-commands-system" name="ignition::gazebo::systems::UserCommands"/>
<plugin filename="ignition-gazebo-scene-broadcaster-system" name="ignition::gazebo::systems::SceneBroadcaster"/>
<plugin filename="ignition-gazebo-sensors-system" name="ignition::gazebo::systems::Sensors"><render_engine>ogre2</render_engine></plugin>
<scene><ambient>.56 .58 .59 1</ambient><background>.13 .18 .22 1</background><shadows>true</shadows></scene>
<light name="ceiling" type="directional"><cast_shadows>true</cast_shadows><pose>0 0 4 0 0 0</pose><diffuse>.89 .86 .78 1</diffuse><specular>.28 .28 .26 1</specular><direction>-.35 .42 -1</direction></light>
''']
gray=(.32,.41,.45); rail=(.47,.57,.61); navy=(.043,.18,.34); roll=(.72,.78,.76); paper=(.73,.37,.146); paperInside=(.71,.46,.253)
world.append(model('workcell_floor',(0,0,-.027),parts=[part('green_epoxy',(0,0,0),(10,10,.05),(.235,.355,.30))]))
world.append(model('belt',(-1.164,0,BELT),parts=[
 part('blue_belt',(0,0,-.018),(.46,.39,.036),navy), *[part('edge_'+str(i),(0,y,-.025),(.47,.022,.057),rail) for i,y in enumerate((-.202,.202))]]))
# Real physics support is one flat plane. The cylinders and rails depict the line without
# simulating an industrial drive train. Cartons are guided until each release.
rs=[part('support_plane',(-.498,0,BELT-.010),(.86,.392,.02),roll,vis=False)]
for i in range(40):
 x=-.917+i*.0215
 rs.append(part('idler_'+str(i),(x,0,BELT-.010),(.010,.389),roll,False,'cylinder',rpy=(1.5707963,0,0)))
rs += [part('roller_rail_'+str(i),(-.498,y,BELT-.008),(.88,.024,.052),rail) for i,y in enumerate((-.210,.210))]
rs += [part('outlet_edge',(-.060,0,BELT-.049),(.034,.445,.049),navy)]
rs += [part('conveyor_leg_'+str(i),(x,y,.43),(.049,.049,.86),gray) for i,(x,y) in enumerate(((-.86,-.206),(-.86,.206),(-.19,-.206),(-.19,.206)))]
world.append(model('roller_station',(0,0,0),parts=rs))
badj=BASE-TH
world.append(model('low_stand',(BOX_X,0,0),parts=[
 part('tabletop',(0,0,badj-.018),(.59,.396,.036),gray),
 *[part('table_leg_'+str(i),(x,y,(badj-.036)*.5),(.038,.038,badj-.036),gray) for i,(x,y) in enumerate(((-.257,-.153),(-.257,.153),(.257,-.153),(.257,.153)))]
]))
hw=RIM-BASE; z=(BASE+RIM)*.5
world.append(model('open_cardboard_case',(BOX_X,0,0),parts=[
 part('bottom',(0,0,BASE-TH/2),(L,W,TH),paperInside),
 part('wall_front',(0,-W/2+T/2,z),(L,W*0+T,hw),paper,transparent=.35),
 part('wall_back',(0,W/2-T/2,z),(L,T,hw),paperInside),
 part('wall_left',(-L/2+T/2,0,z),(T,W-2*T,hw),paperInside),
 part('wall_right',(L/2-T/2,0,z),(T,W-2*T,hw),paper)
]))
palette=[(.91,.86,.74),(.94,.89,.78),(.88,.83,.72),(.96,.91,.82)]
for i,x in enumerate(START): world.append(model(f'carton_{i+1}',(x,0,BELT+D[2]/2+.001),'dynamic',parts=[part('carton', (0,0,0), D, palette[i])]))
world.append(camera('main',(.64,-1.59,1.70),(-.35,0,.70),960,540,.990))
world.append(camera('top',(-.38,0,2.47),(-.38,0,.69),480,270,1.155,yaw=pi/2))
world.append('</world></sdf>\n')
if __name__=="__main__": (OUT/'egg_pack.sdf').write_text(''.join(world))
