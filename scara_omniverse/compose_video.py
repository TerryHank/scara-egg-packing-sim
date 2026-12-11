"""Compose review video from software-rendered USD frames and actual contact records."""
from pathlib import Path
import json, csv, subprocess, math, sys
from PIL import Image, ImageDraw, ImageFont
D=Path(__file__).resolve().parent
out=D/'outputs'
src=out/'software_frames'
dest=Path(sys.argv[1]) if len(sys.argv)>1 else out/'SCARA_Omniverse_两层八盒.mp4'
font='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
bold='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
F=lambda n,b=False:ImageFont.truetype(bold if b else font,n,index=2)
fonts={i:F(i,i in (17,24,29)) for i in (13,14,15,16,17,19,24,29)}
w,h=1120,656
fps=12
imgs=sorted(src.glob('*.jpg'))
report=json.loads((out/'validation.json').read_text())
target=round(report['duration_s']*fps)
assert [p.name for p in imgs]==[f'{i:04d}.jpg' for i in range(target)],(len(imgs),target)
with (out/'events.csv').open() as f:
    ev=list(csv.DictReader(f))
contact=[v['support_first_s'] for v in report['placement']]
grasp=[float(v['sim_s']) for v in ev if v['event']=='grasp_kinematic']
release=[float(v['sim_s']) for v in ev if v['event']=='physx_release']
ff=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-y','-threads','3','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{w}x{h}',
                     '-framerate',str(fps),'-i','pipe:0','-pix_fmt','yuv420p','-c:v','libx264','-preset','fast','-crf','19','-movflags','+faststart',str(dest)],
                    stdin=subprocess.PIPE)
legend=(159,181,206)
for i,file in enumerate(imgs):
    t=i/fps
    frame=Image.new('RGB',(w,h),(14,21,33));d=ImageDraw.Draw(frame)
    d.text((19,10),'SCARA 两层八盒装箱',font=fonts[29],fill=(237,245,251))
    d.text((20,48),'OMNIVERSE  /  NVIDIA PHYSX CPU  /  装箱工位迁移',font=fonts[14],fill=(148,177,199))
    d.rounded_rectangle((901,18,1102,51),radius=9,fill=(31,49,64))
    d.text((918,22),f'{t:05.2f} / 41.00 s',font=fonts[17],fill=(221,235,241))
    im=Image.open(file).convert('RGB').resize((880,495),Image.Resampling.LANCZOS)
    frame.paste(im,(16,76))
    d.rounded_rectangle((910,76,1104,571),radius=12,fill=(25,36,51))
    d.text((926,97),'装箱状态',font=fonts[24],fill=(235,242,249))
    done=sum(x<=t for x in contact)
    d.text((926,136),f'{done} / 8  已接触落座',font=fonts[17],fill=(119,213,184))
    for layer,(iy,color) in enumerate(((216,(183,218,218)),(337,(228,190,103)))):
        hi=layer==0
        d.text((928,iy),'上层' if hi else '底层',font=fonts[19],fill=(233,243,249))
        for j in range(4):
            n=j+(4 if hi else 0)
            x=928+j*39; y=iy+40
            ok=contact[n]<=t
            d.rounded_rectangle((x,y,x+30,y+28),radius=4,fill=color if ok else (49,63,81),outline=(67,92,114))
            d.text((x+11,y+3),str(n+1),font=fonts[14],fill=(17,30,40) if ok else legend)
        d.text((928,iy+77),'由对应下方蛋盒承托' if hi else '由箱底承托',font=fonts[14],fill=legend)
    state='运动学供料 / 夹爪复位'
    for idx,(a,b,c) in enumerate(zip(grasp,release,contact)):
        if a<=t<b:state=f'第 {idx+1} 盒 · 夹取搬运'
        if b<=t<c:state=f'第 {idx+1} 盒 · PhysX 自由落座'
    if done==8:state='8 / 8 全部装箱'
    d.text((926,475),state,font=fonts[14],fill=(236,247,249))
    d.text((926,507),'颜色区分上下两层',font=fonts[14],fill=legend)
    bar=(16,593,1104,597)
    d.rectangle(bar,fill=(40,56,69));d.rectangle((16,593,16+int((1104-16)*t/41.),597),fill=(102,207,169))
    for tt in contact:
        xx=16+int((1104-16)*tt/41.)
        d.line((xx,590,xx,601),fill=(227,193,123),width=2)
    d.text((16,610),'软件视图 · 前壁剖开便于查看；物理场景仍保留四壁',font=fonts[15],fill=(154,181,207))
    d.text((740,610),'轨迹规划搬运  /  松爪后 PhysX 碰撞',font=fonts[15],fill=(154,181,207))
    ff.stdin.write(frame.tobytes())
    if i==len(imgs)-1:frame.save(out/'final_preview.jpg',quality=91)
ff.stdin.close()
assert ff.wait()==0
print(f'MP4_OK {len(imgs)} frames at {fps}fps, {dest.stat().st_size} bytes')
