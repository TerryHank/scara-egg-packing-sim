import csv,json,math,sys
from pathlib import Path
p=Path(sys.argv[1] if len(sys.argv)>1 else "record")
with (p/'gazebo_pose.csv').open() as f: rows=list(csv.DictReader(f))
data=[[(float(r['sim_s']),*[float(r[n]) for n in ('x_m','y_m','z_m','roll_rad','pitch_rad','yaw_rad')],int(r['guided'])) for r in rows if int(r['carton'])==i+1] for i in range(4)]
summary=[]
for i,(d,xp) in enumerate(zip(data,(.117,.231,.345,.459)),1):
 assert len(d)>=1550 and d[-1][0]>16.45
 released=[r for r in d if not r[-1]]
 assert released and abs(released[0][3]-.746)<.004
 tail=released[-40:]
 assert max(abs(z-.733) for _,_,_,z,*_ in tail)<.003
 assert max(math.hypot(x-xp,y) for _,x,y,*_ in tail)<.004
 assert max(max(abs(a) for a in r[4:7]) for r in tail)<.04
 assert min(z for _,x,y,z,*_ in d if -.01 <= x <= .095) > .916
 for t,x,y,z,*_ in d:
  if z-.037<.8785 and x>.0425: # carton footprint inside case whenever beneath rim
   assert .048-1e-3<=x-.052 and x+.052<=.527+1e-3
   assert abs(y)+.127<.157+1e-3
 summary.append({"slot":i,"release_sim_s":round(released[0][0],3),"release_fall_mm":round((released[0][3]-tail[-1][3])*1000,2),
  "center_final_m":list(tail[-1][1:4]),"target_xy_m":[xp,0.],"samples":len(d)})
cam={}
for v in ('main','top'):
 with (p/(v+'_stamps.csv')).open() as f:
  d=list(csv.DictReader(f))
  ts=[float(r['sim_s']) for r in d]
  assert len(ts)>190 and max(b-a for a,b in zip(ts,ts[1:]))<.29 and ts[-1]>16.4
  assert all(a<b for a,b in zip(ts,ts[1:]))
  assert all((p/v/f'{i:05}.ppm').stat().st_size>=int(r['w'])*int(r['h'])*3 for i,r in enumerate(d))
  cam[v]={"frames":len(ts),"first_s":ts[0],"last_s":ts[-1],"max_gap_s":max(b-a for a,b in zip(ts,ts[1:]))}
result={"four_cartons_settled":True,"samples":len(rows),"camera":cam,"slots":summary}
(p/'validation.json').write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
