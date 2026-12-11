"""Compose two Gazebo camera feeds; the status panel is computed from recorded grasp/release events."""
import bisect,csv,subprocess,sys
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=Path(sys.argv[1]); out=sys.argv[2]
W,H,FPS=1536,864,24; DUR=41
BG='#101b21'; CARD='#1d2b33'; STROKE='#35474e'; TXT='#f4f6f4'; MUTE='#b4c8ca'; CYAN='#99e0d5'; GOLD='#f4c174'
REG='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'; BOLD='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
@lru_cache
def f(size,b):return ImageFont.truetype(BOLD if b else REG,size,index=2)
def tx(d,x,y,s,n=18,c=TXT,b=False,a='lt'):d.text((x,y),s,font=f(n,b),fill=c,anchor=a)
def card(d,b,c=CARD,s=STROKE,r=13):d.rounded_rectangle(b,r,fill=c,outline=s,width=1)
def rows(name):
 with (p/name).open() as f0:return list(csv.DictReader(f0))
ts={v:[float(r['sim_s']) for r in rows(v+'_stamps.csv')] for v in ['main','top']}
evt=[(float(r['sim_s']),int(r['carton']),r['event']) for r in rows('grasp_events.csv')]
@lru_cache(maxsize=12)
def read(v,k,w,h):
 with Image.open(p/v/f'{k:05}.ppm') as image: return image.resize((w,h),Image.Resampling.BILINEAR)
def im(v,w,h,t):return read(v,max(0,bisect.bisect_right(ts[v],t)-1),w,h)
def make(t):
 a=Image.new('RGB',(W,H),BG);d=ImageDraw.Draw(a)
 tx(d,43,25,'装箱工位   /   SCARA 仿真',17,CYAN,True)
 tx(d,43,54,'两层八盒',48,TXT,True)
 tx(d,286,90,'滚筒取盒   ·   双指夹持   ·   纸箱内堆叠',19,MUTE,False,'lb')
 card(d,(1168,42,1496,94),'#294449','#446368',9);tx(d,1332,60,'ROS 2 Humble  /  Gazebo Fortress',15,TXT,True,'mt')
 card(d,(42,130,1103,772))
 tx(d,57,147,'01  固定斜视  /  Gazebo RGB 相机',17,TXT,True)
 a.paste(im('main',1028,580,t),(58,180))
 card(d,(1124,130,1496,385));tx(d,1140,145,'02  固定俯视  /  Gazebo RGB 相机',17,TXT,True)
 a.paste(im('top',340,191,t),(1140,178))
 card(d,(1124,402,1496,772))
 placed={i for t0,i,e in evt if e=='release' and t>=t0+.2}
 carrying={i for t0,i,e in evt if e=='attach' and t>=t0 and i not in placed}
 if len(placed)==8: label='两层均已装满'
 elif t<1.10:label='工位就绪'
 else:
  k=min(7,int(max(0,t-1.10)/4.76)); u=t-1.10-k*4.76
  label=f'第 {k+1} 盒  /  '+['进料','下降对位','夹紧','夹持抬起','移入箱口','下放','松爪落座','机械臂回位'][bisect.bisect_right([.70,1.10,1.51,2.06,2.83,3.39,3.67],u)]
 tx(d,1142,425,'当前动作',15,MUTE,True);tx(d,1142,457,label,26,GOLD,True)
 tx(d,1142,507,'已装入',16,MUTE,True);tx(d,1472,500,f'{len(placed)} / 8',26,CYAN,True,'rt')
 for layer,rowy in [(1,553),(0,609)]:
  color=CYAN if layer else GOLD
  tx(d,1142,rowy+11,'上层' if layer else '下层',15,color,True)
  for slot in range(4):
   i=layer*4+slot+1; x=1201+66*slot
   fill='#39615c' if i in placed else '#563e2d' if i in carrying else '#283a42'
   card(d,(x,rowy,x+54,rowy+40),fill,STROKE,6)
   tx(d,x+27,rowy+8,f'{i:02}',17,TXT if i in placed or i in carrying else MUTE,True,'mt')
 d.line((1142,670,1478,670),fill=STROKE)
 tx(d,1142,689,'夹紧后启用可释放的物理连接',15,MUTE)
 tx(d,1142,720,'松爪后由 Gazebo 重力和碰撞落座',15,MUTE)
 tx(d,44,800,'仿真时间',15,MUTE);tx(d,1496,800,f'{t:04.1f} / {DUR:.1f} s',15,MUTE,False,'rt')
 card(d,(44,837,1496,843),'#31464e','#31464e',3)
 end=44+1452*t/DUR
 if end>47:card(d,(44,837,int(end),843),CYAN,CYAN,3)
 return a
if out.endswith('.jpg'):
 make(float(sys.argv[3])).save(out,quality=93);sys.exit(0)
proc=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{W}x{H}','-framerate',str(FPS),'-i','-','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-preset','fast','-movflags','+faststart',out],stdin=subprocess.PIPE)
for i in range(DUR*FPS):proc.stdin.write(make(i/FPS).tobytes())
proc.stdin.close();sys.exit(proc.wait())
