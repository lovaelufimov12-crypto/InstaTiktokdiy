import json,sys,subprocess,os,math,wave,array,tempfile
from PIL import Image,ImageDraw,ImageFont
W,H=1080,1920
BG=(18,24,48);ACC=(255,209,63);WHITE=(248,248,245);MUTED=(160,170,200)
FONTS=["fonts/Poppins-Bold.ttf","/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
FONT=next(f for f in FONTS if os.path.exists(f))
F=lambda s:ImageFont.truetype(FONT,s)
def wrap(d,t,f,w):
    out=[""]
    for x in t.split():
        c=(out[-1]+" "+x).strip()
        if d.textlength(c,font=f)<=w or not out[-1]: out[-1]=c
        else: out.append(x)
    return out
def block(d,t,size,y,color):
    f=F(size)
    for l in wrap(d,t,f,860):
        d.text((W//2,y),l,font=f,fill=color,anchor="ma"); y+=int(size*1.3)
    return y
def scene(item,i):
    n=len(item["steps"])
    bg=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(bg)
    d.ellipse((760,-200,1300,340),fill=(34,44,84));d.ellipse((-260,1560,300,2120),fill=(34,44,84))
    d.text((W//2,230),"@random.facts.diy",font=F(38),fill=MUTED,anchor="mm")
    for k in range(n):
        x=140+k*(800/n)
        d.rounded_rectangle((x,300,x+800/n-16,314),7,fill=ACC if 0<i and k<i or i>n else (58,68,110))
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t)
    if i==0:
        d.rounded_rectangle((370,520,710,610),45,fill=ACC)
        d.text((540,565),item["kicker"],font=F(44),fill=BG,anchor="mm")
        block(d,item["title"],92,700,WHITE)
    elif i<=n and item.get("kind")=="f":
        block(d,item["steps"][i-1],72,700,WHITE)
    elif i<=n:
        d.ellipse((440,500,640,700),fill=ACC)
        d.text((540,600),str(i),font=F(110),fill=BG,anchor="mm")
        block(d,item["steps"][i-1],68,800,WHITE)
    else:
        y=block(d,item["outro"],88,700,ACC)
        block(d,"Follow for more random facts and DIY",50,y+80,WHITE)
    return bg,t
SR=44100
def run(*a): subprocess.run(["ffmpeg","-y","-loglevel","error",*a],check=True)
def speak(text,tmp,i):
    """Returns mono 44.1 kHz samples, or nothing when no voice is configured."""
    voice=os.environ.get("PIPER_VOICE")
    if not voice: return array.array("h")
    raw,out=f"{tmp}/v{i}.wav",f"{tmp}/r{i}.wav"
    subprocess.run([sys.executable,"-m","piper","-m",voice,"--data-dir","voices","-f",raw],input=text,text=True,check=True)
    run("-i",raw,"-ar",str(SR),"-ac","1",out)
    with wave.open(out,"rb") as w: return array.array("h",w.readframes(w.getnframes()))
def soundtrack(path,parts,durs):
    chords=[(261.6,329.6,392),(220,261.6,329.6),(174.6,220,261.6),(196,246.9,293.7)]
    a=array.array("h");sec=sum(durs);gain=0.25 if any(parts) else 0.6;k=0
    for part,dur in zip(parts,durs):
        start=int(0.2*SR)
        for j in range(round(dur*SR)):
            t=k/SR;c=chords[int(t//2)%4];b=t%0.5
            v=0.12*math.sin(2*math.pi*c[int(t*2)%3]*2*t)*math.exp(-6*b)+0.025*sum(math.sin(2*math.pi*f*t) for f in c)
            x=int(v*min(1,t,max(0,sec-t))*32767*gain)
            if 0<=j-start<len(part): x+=part[j-start]
            if k>j and j<2600: x+=int(5200*math.sin(2*math.pi*(900-250*j/2600)*j/SR)*math.exp(-j/500))  # pop on scene change
            a.append(max(-32768,min(32767,x)));k+=1
    with wave.open(path,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes(a.tobytes())
def render(item,out):
    tmp=tempfile.mkdtemp();files=[];parts=[];durs=[]
    texts=[item["title"],*item["steps"],item["outro"]]
    for i,txt in enumerate(texts):
        part=speak(txt,tmp,i)
        need=len(part)/SR+0.6 if part else max(3.0,len(txt.split())/2.6+1.2)
        dur=math.ceil(max(2.5,need)*30)/30;parts.append(part);durs.append(dur)
        bg,t=scene(item,i);b=f"{tmp}/b{i}.png";p=f"{tmp}/t{i}.png";bg.save(b);t.save(p)
        v=f"{tmp}/s{i}.mp4"
        # first scene starts fully visible so the cover frame shows the title
        y="0" if i==0 else "'60*pow(max(0,1-t/0.4),2)'"
        run("-framerate","30","-loop","1","-i",b,"-framerate","30","-loop","1","-i",p,
            "-filter_complex",f"[0][1]overlay=0:{y},format=yuv420p","-frames:v",str(round(dur*30)),
            "-c:v","libx264","-preset","veryfast","-crf","20",v)
        files.append(v)
    open(f"{tmp}/l.txt","w").write("".join(f"file '{f}'\n" for f in files))
    soundtrack(f"{tmp}/m.wav",parts,durs)
    run("-f","concat","-safe","0","-i",f"{tmp}/l.txt","-i",f"{tmp}/m.wav",
        "-c:v","copy","-c:a","aac","-b:a","128k","-shortest","-movflags","+faststart",out)
