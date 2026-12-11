"""Video uses only the two recorded Gazebo camera streams, plus the labeled overlay."""
import bisect,csv,subprocess,sys
from functools import lru_cache
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
p=Path(sys.argv[1])
out=sys.argv[2]
W,H,FPS=1600,900,30
DUR=16.5
CYCLE=3.45
START=1.12
BG='#131c21'; CARD='#202c33'; STROKE='#35474e'; TYPE='#eef5f4'; LIGHT='#b6c9c9'; TEAL='#91d9d2'; GOLD='#f0bd7a'
REG='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
BOLD='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
@lru_cache
def f(size,b):return ImageFont.truetype(BOLD if b else REG,size,index=2)
def tx(d,x,y,s,n=18,c=TYPE,b=False,a='lt'):d.text((x,y),s,font=f(n,b),fill=c,anchor=a)
ts={}
for v in ['main','top']:
 with (p/(v+'_stamps.csv')).open() as f0:
  ts[v]=[float(r['sim_s']) for r in csv.DictReader(f0)]
@lru_cache(maxsize=8)
def read(v,k,w,h):
 return Image.open(p/v/f'{k:05}.ppm').resize((w,h),Image.Resampling.LANCZOS)
def im(v,w,h,t):
 k=max(0,bisect.bisect_right(ts[v],t)-1)
 return read(v,k,w,h)
def card(d,box,color=CARD,border=STROKE,r=13):
 d.rounded_rectangle(box,r,fill=color,outline=border,width=1)
def make(t):
 a=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(a)
 tx(d,43,30,"场景仿真  /  滚筒工位",17,TEAL,True)
 tx(d,43,61,"整盒鸡蛋装箱",45,TYPE,True)
 tx(d,395,99,"左侧滚筒取盒，右侧低台入箱",20,LIGHT,False,'lb')
 card(d,(1213,48,1557,101),'#263d42','#3c5b5c',9)
 tx(d,1385,65,"ROS 2 Humble  ·  Gazebo Fortress",16,TYPE,True,'mt')
 card(d,(41,137,1123,798))
 tx(d,58,155,"01  固定斜视  /  Gazebo 相机",17,TYPE,True)
 a.paste(im('main',1050,590,t),(57,191))
 card(d,(1143,137,1557,412))
 tx(d,1160,156,"02  固定俯视  /  Gazebo 相机",17,TYPE,True)
 a.paste(im('top',382,215,t),(1159,187))
 card(d,(1143,432,1557,798))
 status=sum(t>=START+k*CYCLE+3.32 for k in range(4))
 if t<START: label='准备：开口纸箱就位'
 elif status==4: label='装箱完成'
 else:
  i=min(int((t-START)/CYCLE),3)
  u=t-START-i*CYCLE
  label=(['滚筒来料','抬起蛋盒','越过箱沿','垂直下放','释放落稳']
       [bisect.bisect_right([.64,1.28,2.14,3.0],u)])
  label=f'第 {i+1} 盒  /  '+label
 tx(d,1162,451,"当前动作",16,LIGHT,True)
 tx(d,1162,485,label,28,GOLD,True)
 tx(d,1162,548,"已落座",16,LIGHT,True)
 tx(d,1525,540,f'{status} / 4',24,TEAL,True,'rt')
 for k in range(4):
  x0=1162+94*k
  card(d,(x0,584,x0+79,629),'#34605b' if k<status else '#29383d','#61837e' if k<status else STROKE,7)
  tx(d,x0+39,595,f'{k+1:02}',18,TYPE if k<status else LIGHT,True,'mt')
 d.line((1162,657,1529,657),fill=STROKE,width=1)
 tx(d,1162,677,"搬运使用预设轨迹",16,LIGHT)
 tx(d,1162,705,"释放后由重力和箱底碰撞落稳",16,LIGHT)
 tx(d,1162,740,"几何尺寸为估算；单层四盒演示",15,TEAL,True)
 tx(d,43,818,"仿真时间",15,LIGHT)
 tx(d,1555,818,f'{t:04.1f} / {DUR:.1f} s',15,LIGHT,False,'rt')
 card(d,(43,854,1557,860),'#2e4248','#2e4248',3)
 end=43+1514*t/DUR
 if end>47:card(d,(43,854,int(end),860),TEAL,TEAL,3)
 return a
if out.endswith('.jpg'):
 make(float(sys.argv[3])).save(out,quality=91);sys.exit(0)
proc=subprocess.Popen(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24',
 '-s',f'{W}x{H}','-r',str(FPS),'-i','-','-c:v','libx264','-crf','18','-pix_fmt','yuv420p','-preset','fast',
 '-movflags','+faststart',out],stdin=subprocess.PIPE)
for k in range(round(FPS*DUR)):proc.stdin.write(make(k/FPS).tobytes())
proc.stdin.close();sys.exit(proc.wait())
