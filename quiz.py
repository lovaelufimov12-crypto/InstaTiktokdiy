"""Interactive beast videos: guess (zoomed detail), vs (two animals), lie (one false statement).
Called from beast.py for items with "kind":"quiz". A clip is [pixabay id, start second, x, y, zoom], x and y 0..1.
A guess round may have a second clip that shows the whole animal at the answer."""
import json,math,os,subprocess
import numpy as np
from PIL import Image,ImageDraw,ImageEnhance
W,H,FPS,SR=1080,1920,30,44100
YEL,GRN,RED,WHT=(255,214,10),(60,220,110),(255,69,58),(255,255,255)
TICK=.6;LEVEL=["EASY","MEDIUM","HARD","EXPERT"]
def F(s):
    from beast import F as f
    return f(s)
def voices(texts):
    if not os.path.exists("voices/kokoro-v1.0.onnx"): return [np.zeros(int(SR*(len(t.split())/3+.2)),np.float32) for t in texts]
    from kokoro_onnx import Kokoro
    k=Kokoro("voices/kokoro-v1.0.onnx","voices/voices-v1.0.bin");out=[]
    for t in texts:
        a,r=k.create(t,voice="af_heart",speed=1.12,lang="en-us");n=int(len(a)*SR/r)
        a=np.interp(np.linspace(0,len(a)-1,n),np.arange(len(a)),a).astype(np.float32);on=np.flatnonzero(np.abs(a)>.01)
        out.append(a[max(0,on[0]-600):on[-1]+2000])
    return out
class Clip:
    """Sequential source frames; keeps the last one if the clip runs out."""
    def __init__(s,c,tmp):
        from beast import clip
        path,info=clip(c[0],tmp);s.user=info["user"];s.x,s.y=c[2],c[3];s.z=c[4] if len(c)>4 else 1
        w,h=map(int,subprocess.run(["ffprobe","-v","error","-select_streams","v:0","-show_entries","stream=width,height","-of","csv=p=0",path],capture_output=True,text=True,check=True).stdout.strip().strip(",").split(",")[:2])
        if w>2560: h=h*2560//w//2*2;w=2560
        s.w,s.h=w,h;s.im=None
        s.p=subprocess.Popen(["ffmpeg","-loglevel","error","-ss",str(c[1]),"-i",path,"-vf",f"fps={FPS},scale={w}:{h},eq=contrast=1.05:saturation=1.15","-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    def next(s):
        b=s.p.stdout.read(s.w*s.h*3)
        if len(b)==s.w*s.h*3: s.im=Image.frombytes("RGB",(s.w,s.h),b)
        if s.im is None: raise RuntimeError("no frames")
    def crop(s,w,h,z):
        """w x h view around the point, z times closer than a full cover crop."""
        k=min(s.w/w,s.h/h)/z;cw,ch=w*k,h*k
        l=min(max(s.x*s.w-cw/2,0),s.w-cw);t=min(max(s.y*s.h-ch/2,0),s.h-ch)
        return s.im.resize((w,h),Image.BICUBIC,box=(l,t,l+cw,t+ch))
    def close(s): s.p.stdout.close();s.p.kill();s.p.wait()
def text(d,xy,t,size,fill=WHT,width=960,anchor="mm",sw=10):
    while d.textlength(t,font=F(size))>width: size-=2
    d.text(xy,t,font=F(size),fill=fill,anchor=anchor,stroke_width=sw,stroke_fill=(0,0,0))
def pill(d,xy,t,size,bg,fg=(0,0,0)):
    w=d.textlength(t,font=F(size))/2+34;h=size*.72;x,y=xy
    d.rounded_rectangle((x-w,y-h,x+w,y+h),int(h),fill=bg);d.text((x,y),t,font=F(size),fill=fg,anchor="mm")
def pop(p): return 1+.35*max(0,1-p*6)*math.cos(p*20)
def ring(d,xy,left,r=105):
    """Countdown with a shrinking arc; left in ticks (3..0)."""
    x,y=xy;d.ellipse((x-r,y-r,x+r,y+r),fill=(0,0,0),outline=(90,90,90),width=14)
    d.arc((x-r,y-r,x+r,y+r),-90,-90+360*left/3,fill=YEL,width=18)
    d.text((x,y),str(max(1,math.ceil(left))),font=F(int(110*(1+.25*(left%1)))),fill=WHT,anchor="mm")
def head(d,item):
    text(d,(540,215),item["title"],92,YEL);text(d,(540,310),item["sub"],58)
def wrap(d,t,size,width):
    out=[""]
    for w in t.split():
        n=(out[-1]+" "+w).strip()
        if d.textlength(n,font=F(size))<=width: out[-1]=n
        else: out.append(w)
    return out
def draw(item,r,i,cl,phase,p,sec):
    """One frame. phase: ask, count, show. p: 0..1 in the phase, sec: seconds in the phase."""
    n=len(item["rounds"]);t=r["type"]
    if t=="guess":
        c=cl[-1] if phase=="show" else cl[0];z=c.z*(1+.05*sec/2) if phase!="show" else 1.02+(cl[0].z-1)*max(0,1-sec/.3)**2
        im=c.crop(W,H,z);d=ImageDraw.Draw(im);head(d,item)
        pill(d,(540,420),f"{LEVEL[min(i,3)]}  {i+1}/{n}",44,[GRN,YEL,(255,149,0),RED][min(i,3)])
        if phase=="count": ring(d,(540,1330),3*(1-p))
        if phase=="ask": text(d,(540,1330),"?",200*pop(sec),YEL)
        if phase=="show": text(d,(540,1330),r["answer"],int(150*pop(sec)),GRN,sw=14)
    elif t=="vs":
        im=Image.new("RGB",(W,H));win="ab".index(r["win"])
        for q in(0,1):
            c=cl[q];z=c.z;h=960
            if phase=="show": z*=1+(.10*min(1,sec/.25) if q==win else 0)
            v=c.crop(W,h,z)
            if phase=="show" and q!=win: v=ImageEnhance.Brightness(v.convert("L").convert("RGB")).enhance(.35)
            im.paste(v,(0,q*h))
        d=ImageDraw.Draw(im);head(d,item);d.rectangle((0,952,W,968),fill=WHT)
        for q,y in((0,800),(1,1155)):
            ok=phase=="show" and q==win;text(d,(540,y),r["names"][q],120 if not ok else int(140*pop(sec)),GRN if ok else WHT if phase!="show" else (150,150,150),sw=12)
            if ok: d.rectangle((8,q*960+8,W-8,q*960+952),outline=GRN,width=16)
            s=r.get("stats",["",""])[q]
            if phase=="show" and s: text(d,(540,y+(105 if q else -110)),s,64,YEL if ok else (190,190,190),width=900)
        if phase=="count": ring(d,(540,960),3*(1-p))
        elif phase=="ask": d.ellipse((435,855,645,1065),fill=RED,outline=WHT,width=10);d.text((540,960),"VS",font=F(96),fill=WHT,anchor="mm")
    else:
        im=cl[0].crop(W,H,cl[0].z*(1+.03*sec));d=ImageDraw.Draw(im,"RGBA");head(d,item)
        if t=="fact":
            d.ellipse((450,960,630,1140),fill=YEL);d.text((540,1050),str(i+1),font=F(120),fill=(0,0,0),anchor="mm")
            for k,l in enumerate(wrap(d,r["text"],92,940)): text(d,(540,1230+k*108),l,92,sw=12)
        else:
            facts=[x["text"] for x in item["rounds"] if x["type"]=="fact"];y=820
            for k,f in enumerate(facts):
                bad=k==r["lie"];on=phase=="show";col=(RED if bad else GRN) if on else WHT
                d.rounded_rectangle((60,y,1020,y+170),36,fill=(0,0,0,200),outline=col,width=8 if on else 3)
                d.text((130,y+85),str(k+1),font=F(84),fill=YEL,anchor="mm")
                ls=wrap(d,f,50,760)
                for j,l in enumerate(ls): d.text((200,y+85+(j-(len(ls)-1)/2)*62),l,font=F(50),fill=col if on and bad else WHT,anchor="lm")
                y+=195
            if phase=="count": ring(d,(540,650),3*(1-p))
            if phase=="show": text(d,(540,650),f"{r['lie']+1} IS THE LIE",int(110*pop(sec)),RED,sw=14)
    if r.get("end") and phase=="show" and sec>r.get("end_at",.9):
        pill(d,(540,1620),r["end"],56,(254,44,85),WHT)
    return im
def mix(events,total,path):
    """Bouncy beat, countdown ticks and a chime on every answer. events: (kind, second, samples)."""
    n=int(total*SR)+1;bed=np.zeros(n);voice=np.zeros(n);rng=np.random.default_rng(1)
    def add(at,s,to=bed): i=max(0,int(at*SR));s=s[:n-i];to[i:i+len(s)]+=s
    def tone(f,d,k): u=np.arange(int(d*SR))/SR;return np.sin(2*np.pi*f*u)*np.exp(-u*k)
    u=np.arange(int(.2*SR))/SR;kick=np.sin(2*np.pi*(50*u+7*(1-np.exp(-u*25))))*np.exp(-u*16)
    hat=np.diff(rng.normal(size=int(.05*SR)),prepend=0)*np.exp(-np.arange(int(.05*SR))/SR*90)
    bass=[55,55,65.4,49];b=.25;k=0
    while k*b<total:
        if k%2==0: add(k*b,kick*.30)
        else: add(k*b,hat*.035)
        if k%4!=2: add(k*b,(tone(bass[k//8%4]*2,.22,9)+.4*tone(bass[k//8%4]*4,.22,14))*.10)
        k+=1
    for kind,at,s in events:
        if kind=="voice":
            pk=np.abs(s).max()
            if pk>0: add(at,s/pk*.85,voice)
        elif kind=="tick": add(at,tone(1250,.09,45)*.34)
        elif kind=="show":
            for j,f in enumerate((784,988,1175,1568)): add(at+j*.055,tone(f,.5,8)*.16)
        elif kind=="whoosh":
            m=int(.25*SR);add(at-.1,np.convolve(rng.normal(size=m),np.ones(8)/8,"same")*np.sin(np.pi*np.arange(m)/m)**2*.22)
    level=np.convolve(np.abs(voice),np.ones(2205)/2205,"same");x=bed*(1-.45*np.clip(level*12,0,1))+voice
    pcm=(np.tanh(x)*32000).astype("<i2").tobytes()
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","s16le","-ar",str(SR),"-ac","1","-i","-","-af","loudnorm=I=-14:TP=-1.5",path],input=pcm,check=True)
def render(item,out,tmp):
    rs=item["rounds"];texts=[x for r in rs for x in(r["ask"],r.get("tell",""))];v=voices([x for x in texts if x]);it=iter(v)
    parts=[(next(it),next(it) if r.get("tell") else None) for r in rs];plan=[];ev=[];t=0;users=[]
    for i,(r,(a,b)) in enumerate(zip(rs,parts)):
        if i: ev.append(("whoosh",t,None))
        ph=[("ask",math.ceil((len(a)/SR+.12)*FPS))];ev.append(("voice",t+.04,a));t+=ph[0][1]/FPS
        if r["type"]!="fact":
            ph.append(("count",round(TICK*3*FPS)));ev+=[("tick",t+j*TICK,None) for j in range(3)];t+=TICK*3
            ph.append(("show",math.ceil((len(b)/SR+.45)*FPS)));ev+=[("show",t,None),("voice",t+.08,b)];t+=ph[-1][1]/FPS
        plan.append(ph)
    mix(ev,t,f"{tmp}/q.wav");total=sum(n for ph in plan for _,n in ph);done=0
    enc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-","-i",f"{tmp}/q.wav",
        "-c:v","libx264","-preset","medium","-crf","21","-maxrate","6M","-bufsize","12M","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-ar","44100","-shortest","-movflags","+faststart",out+".part.mp4"],stdin=subprocess.PIPE)
    for i,(r,ph) in enumerate(zip(rs,plan)):
        cl=[Clip(c,tmp) for c in r["clips"]];users+=[c.user for c in cl]
        for name,n in ph:
            for k in range(n):
                for q,c in enumerate(cl):
                    if r["type"]!="guess" or q==(len(cl)-1 if name=="show" else 0): c.next()
                im=draw(item,r,i,cl,name,k/n,k/FPS)
                if name=="show" and k<4: im=Image.blend(im,Image.new("RGB",(W,H),WHT),.55*(1-k/4))
                ImageDraw.Draw(im).rectangle((0,0,int(W*(done+1)/total),12),fill=YEL);enc.stdin.write(im.tobytes());done+=1
        for c in cl: c.close()
    enc.stdin.close()
    if enc.wait(): raise SystemExit("ffmpeg failed")
    os.replace(out+".part.mp4",out)
    json.dump({"seconds":round(total/FPS,1),"credit":"🎥 "+", ".join(sorted(set(users)))+" via Pixabay"},open(out[:-4]+".json","w"),ensure_ascii=False)
