import csv,json,math,sys
from pathlib import Path
p=Path(sys.argv[1] if len(sys.argv)>1 else 'record')
def rows(n): 
 with (p/n).open() as f: return list(csv.DictReader(f))
E=rows('grasp_events.csv'); parts=rows('carton_pose.csv'); arm=rows('arm_actual.csv')
number=lambda r,n:float(r[n])
dt=lambda r: number(r,'sim_s')
xy=lambda r:(number(r,'x_m'),number(r,'y_m'))
xyz=lambda r:(*xy(r),number(r,'z_m'))
dtcp=lambda a:(number(a,'tcp_x_m'),number(a,'tcp_y_m'),number(a,'tcp_z_m'))
summary={}
assert len(E)==16,[(x['carton'],x['event']) for x in E]
assert len(arm)>2000
assert all(-.20001<=float(a['q3_m'])<=1e-5 for a in arm)
assert max(math.dist(dtcp(a),(float(a['cmd_x_m']),0,float(a['cmd_z_m']))) for a in arm)<.003
arm_by_t={dt(a):a for a in arm}
per=[]
for i in range(1,9):
 [gr,rel]=[x for x in E if x['carton']==str(i)]
 assert [gr['event'],rel['event']]==['attach','release']
 gap=number(gr,'inner_gap_m')
 assert abs(gap-.1046)<.003
 assert max(abs(number(gr,'tcp_'+a+'_m')) for a in ('dx','dy','dz'))<.003
 ta,tr=dt(gr),dt(rel)
 d=[r for r in parts if r['carton']==str(i)]
 assert len(d)==len(arm)
 dx=(.098,.230,.362,.494)[(i-1)%4]
 bottom_center=.865+.074*((i-1)//4)
 held=[r for r in d if ta+.02<=dt(r)<=tr-.02]
 tracking=max(math.dist(xyz(r),dtcp(arm_by_t[dt(r)])) for r in held)
 assert tracking<.003, (i,tracking)
 assert max(number(r,'z_m') for r in held) > 1.052
 coast0=[r for r in d if tr-.05<=dt(r)<tr][-1]
 coast1=[r for r in d if tr+.36<=dt(r)]
 z0=number(coast0,'z_m')
 end=xyz(coast1[-1])
 fall=z0-end[2]
 assert .002<fall<.012,(i,fall)
 assert abs(end[2]-bottom_center)<.003,(i,end,bottom_center)
 assert max(math.dist(xy(r),(dx,0)) for r in coast1)<.004,(i,end)
 assert max(math.dist(xyz(r),end) for r in coast1) <.003,(i,end)
 assert max(abs(number(r,a+'_rad')) for r in coast1 for a in ('roll','pitch','yaw'))<.04
 per.append({'carton':i,'layer':(i-1)//4+1,'slot':(i-1)%4+1,'attach_s':ta,'release_s':tr,'gap_m':gap,'grip_tracking_max_m':tracking,'release_drop_mm':round(fall*1000,3),'final_xyz_m':end})
streams={}
for cam in ('main','top'):
 c=rows(cam+'_stamps.csv');tt=[dt(r) for r in c]
 assert len(c)>=465 and tt[-1]>=40.85 and all(0<b-a<.18 for a,b in zip(tt,tt[1:]))
 assert all((p/cam/('%05d.ppm'%i)).stat().st_size>=int(r['w'])*int(r['h'])*3 for i,r in enumerate(c))
 streams[cam]={'frames':len(tt),'first_s':tt[0],'last_s':tt[-1]}
summary=dict(stack_layout='4 columns, 2 layers',bounded_slide='nominal 200 mm',carton_samples=len(parts),arm_samples=len(arm),
             grasp_and_release_events=len(E),results=per,streams=streams)
(p/'validation.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
