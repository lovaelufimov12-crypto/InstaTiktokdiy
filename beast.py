"""Wild animal videos for the TikTok account beastclipss21. Independent of the DIY engine.
Modes: search | preview | publish. Items live in beast.json, posted ids in beast_state.json."""
import json,math,os,subprocess,sys,tempfile,time,urllib.parse,urllib.request
import numpy as np
from functools import lru_cache
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,SR=1080,1920,30,44100
HANDLE="@beastclipss21";CHANNEL="6b2ae5c201be4a856cb9608b"
REPO=os.environ.get("GITHUB_REPOSITORY","lovaelufimov12-crypto/InstaTiktokdiy")
UA={"User-Agent":"Mozilla/5.0 beastclipss21"}
YEL=(255,214,10)
@lru_cache(None)
def F(s): return ImageFont.truetype("fonts/Poppins-Bold.ttf",s)
def ff(*a): subprocess.run(["ffmpeg","-y","-loglevel","error",*a],check=True)
def git(*a): return subprocess.run(["git",*a],check=True,capture_output=True,text=True).stdout.strip()
def save(msg,*paths):
    git("add",*paths)
    if git("status","--porcelain",*paths): git("commit","-m",msg);git("pull","--rebase");git("push")
def clip(vid,tmp):
    path=f"{tmp}/{vid}.mp4"
    if os.path.exists(path): return path,json.load(open(path+".json"))
    url="https://pixabay.com/api/videos/?"+urllib.parse.urlencode({"key":os.environ["PIXABAY_API_KEY"],"id":vid})
    h=json.load(urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=60))["hits"][0]
    v=h["videos"].get("large") or {};v=v if v.get("url") else h["videos"]["medium"]
    with urllib.request.urlopen(urllib.request.Request(v["url"],headers=UA),timeout=180) as r,open(path,"wb") as f: f.write(r.read())
    info={"id":vid,"user":h["user"]};json.dump(info,open(path+".json","w"));return path,info
def frames(path,start,n,x,zin,prey=False):
    """n frames cropped to 9:16 around x (0..1), with a slow push in or out. prey: orange shown as green, as red-green colorblind prey see it."""
    d=n/FPS
    vf=(f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}:(iw-ow)*{x}:(ih-oh)/2,"
        "eq=contrast=1.06:saturation=1.12:brightness=-0.03"+(",colorchannelmixer=rr=.30:rg=.45:rb=0:gr=.50:gg=.50:gb=0" if prey else ""))
    p=subprocess.Popen(["ffmpeg","-loglevel","error","-stream_loop","-1","-ss",f"{start}","-i",path,"-t",f"{d+.2:.3f}","-vf",vf,
        "-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    last=None
    for i in range(n):
        b=p.stdout.read(W*H*3)
        if len(b)==W*H*3: last=b
        if last is None: raise RuntimeError(f"no frames from {path}")
        q=i/max(1,n-1);z=1+.12*(q if zin else 1-q);w,h=W/z,H/z
        yield Image.frombytes("RGB",(W,H),last).resize((W,H),Image.BILINEAR,box=((W-w)/2,(H-h)/2,(W+w)/2,(H+h)/2))
    p.stdout.close();p.kill();p.wait()
def wrap(text,font,width):
    d=ImageDraw.Draw(Image.new("L",(1,1)));out=[""]
    for w in text.split():
        t=(out[-1]+" "+w).strip()
        if d.textlength(t,font=font)<=width: out[-1]=t
        else: out.append(w)
    return out
def shade():
    """Darker top and bottom so text is always readable."""
    y=np.arange(H)/H;a=np.clip((.30-y)/.30,0,1)*130+np.clip((y-.52)/.48,0,1)*120
    im=np.zeros((H,W,4),np.uint8);im[...,3]=a[:,None].astype(np.uint8);return Image.fromarray(im,"RGBA")
def teaser(text):
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t);f=F(66);y=235
    for l in wrap(text,f,900): d.text((540,y),l,font=f,fill=YEL,anchor="ma",stroke_width=8,stroke_fill=(0,0,0));y+=84
    return t
def chunks(text,n=3):
    out=[[]]
    for w in text.split():
        out[-1].append(w)
        if len(out[-1])==n or w[-1] in ",.!?:": out.append([])
    return [c for c in out if c]
def caption(words,active,big):
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t);size=112 if big else 88
    while d.textlength(" ".join(words),font=F(size))>940: size-=2
    f=F(size);sp=d.textlength(" ",font=f);x=(W-d.textlength(" ".join(words),font=f))/2
    for i,w in enumerate(words):
        d.text((x,1230),w,font=f,fill=YEL if i==active or big else (255,255,255),anchor="lm",stroke_width=9,stroke_fill=(0,0,0));x+=d.textlength(w,font=f)+sp
    return t
def timeline(text,length):
    """[(end second, words, active index)] from character share; punctuation adds a pause."""
    c=chunks(text);wt=[[len(w)+1+(6 if w[-1] in ",.!?:" else 0) for w in ch] for ch in c];tot=sum(map(sum,wt));acc=0;out=[]
    for ch,ws in zip(c,wt):
        for i,v in enumerate(ws): acc+=v;out.append((length*acc/tot,ch,i))
    return out
def follow(p):
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t);k=1+.05*math.sin(p*math.pi*6);w,h=360*k,66*k
    d.rounded_rectangle((540-w,1450-h,540+w,1450+h),int(h),fill=(254,44,85));d.text((540,1450),f"FOLLOW {HANDLE}",font=F(int(46*k)),fill="white",anchor="mm");return t
def voices(texts,tmp):
    if not os.path.exists("voices/kokoro-v1.0.onnx"): return [np.zeros(int(SR*len(t.split())/2.7),np.float32) for t in texts]
    from kokoro_onnx import Kokoro
    k=Kokoro("voices/kokoro-v1.0.onnx","voices/voices-v1.0.bin");out=[]
    for t in texts:
        a,r=k.create(t,voice="am_michael",speed=1.05,lang="en-us");n=int(len(a)*SR/r)
        a=np.interp(np.linspace(0,len(a)-1,n),np.arange(len(a)),a).astype(np.float32)
        on=np.flatnonzero(np.abs(a)>.01);out.append(a[max(0,on[0]-800):on[-1]+2500])
    return out
def mix(parts,durs,reveal,path):
    """Voice over a synthesised tension bed: pulse that rises to the reveal, then a hit."""
    n=int(sum(durs)*SR)+1;t=np.arange(n)/SR;starts=np.cumsum([0]+durs[:-1]);rv=starts[reveal]
    env=np.where(t<rv,.35+.65*t/max(rv,1),.45);bed=np.zeros(n)
    for f,g in((55,.5),(82.4,.3),(110,.2),(130.8,.12)): bed+=g*np.sin(2*np.pi*f*t+.6*np.sin(2*np.pi*.13*t))
    b=t%.6;bed=bed*.05*env+np.sin(2*np.pi*(48*b+6*(1-np.exp(-b*18))))*np.exp(-b*9)*.16*env
    rng=np.random.default_rng(3)
    def add(at,s): i=max(0,int(at*SR));s=s[:n-i];bed[i:i+len(s)]+=s
    u=np.arange(int(.35*SR))/SR;noise=np.convolve(rng.normal(size=len(u)),np.ones(12)/12,"same")
    for s in starts[1:]: add(s-.2,noise*np.sin(np.pi*u/.35)**2*.10)
    u=np.arange(int(1.4*SR))/SR;add(rv,np.sin(2*np.pi*(42*u+9*(1-np.exp(-u*10))))*np.exp(-u*3)*.45)
    u=np.arange(int(1.5*SR))/SR;add(rv-1.5,np.convolve(rng.normal(size=len(u)),np.ones(6)/6,"same")*(u/1.5)**3*.10)
    for s,p in zip(starts,parts):
        i=int((s+.1)*SR);p=p[:n-i];pk=np.abs(p).max() if len(p) else 0
        if pk>0: bed[i:i+len(p)]=bed[i:i+len(p)]*.75+p/pk*.82
    bed[-int(.15*SR):]*=np.linspace(1,0,int(.15*SR))
    pcm=(np.tanh(bed)*32000).astype("<i2").tobytes()
    subprocess.run(["ffmpeg","-y","-loglevel","error","-f","s16le","-ar",str(SR),"-ac","1","-i","-","-af","loudnorm=I=-15:TP=-1.5",path],input=pcm,check=True)
def render(item,out,tmp):
    sc=item["scenes"];texts=[s["say"] for s in sc];parts=voices(texts,tmp)
    durs=[math.ceil((len(p)/SR+(.55 if i==item["reveal"]-1 else .22))*FPS)/FPS for i,p in enumerate(parts)]
    mix(parts,durs,item["reveal"],f"{tmp}/a.wav");total=round(sum(durs)*FPS);users=[]
    enc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
        "-i",f"{tmp}/a.wav","-c:v","libx264","-preset","medium","-crf","23","-maxrate","4M","-bufsize","8M","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-ar","44100","-shortest","-movflags","+faststart",out+".part.mp4"],stdin=subprocess.PIPE)
    sh=shade();tz=teaser(item["teaser"]);done=0
    for i,(s,part,dur) in enumerate(zip(sc,parts,durs)):
        n=round(dur*FPS);tl=timeline(s["say"],len(part)/SR);cache={};cl=s["clips"];k=0
        for j,c in enumerate(cl):
            m=n*(j+1)//len(cl)-n*j//len(cl);path,info=clip(c[0],tmp);users.append(info["user"])
            for f in frames(path,c[1],m,c[2],(i+j)%2==0,len(c)>3):
                sec=k/FPS-.1;ix=next((q for q,(e,_,_) in enumerate(tl) if sec<e),len(tl)-1)
                if ix not in cache: cache[ix]=caption(tl[ix][1],tl[ix][2],i==item["reveal"])
                f.paste(sh,(0,0),sh);f.paste(tz,(0,0),tz) if i<item["reveal"] else None
                f.paste(cache[ix],(0,0),cache[ix])
                if i==len(sc)-1: e=follow(k/n);f.paste(e,(0,0),e)
                if i==item["reveal"] and k<5: f=Image.blend(f,Image.new("RGB",(W,H),"white"),.75*(1-k/5))
                ImageDraw.Draw(f).rectangle((0,0,int(W*(done+1)/total),12),fill=YEL)
                enc.stdin.write(f.tobytes());k+=1;done+=1
    enc.stdin.close()
    if enc.wait(): sys.exit("ffmpeg failed")
    os.replace(out+".part.mp4",out)
    json.dump({"seconds":round(sum(durs),1),"credit":"🎥 "+", ".join(sorted(set(users)))+" via Pixabay"},open(out[:-4]+".json","w"),ensure_ascii=False)
def send(item,url,credit):
    q="mutation P($input: CreatePostInput!){createPost(input:$input){... on PostActionSuccess{post{id status}} ... on MutationError{message}}}"
    inp={"channelId":CHANNEL,"text":item["caption"]+"\n"+credit,"schedulingType":"automatic","mode":"shareNow",
         "metadata":{"tiktok":{"isAiGenerated":True}},"assets":[{"video":{"url":url,"metadata":{"thumbnailOffset":500}}}]}
    r=urllib.request.Request("https://api.buffer.com",data=json.dumps({"query":q,"variables":{"input":inp}}).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+os.environ["BUFFER_API_KEY"],**UA})
    res=json.load(urllib.request.urlopen(r,timeout=120));post=((res.get("data") or {}).get("createPost") or {}).get("post")
    if not post or post.get("status")=="error": raise RuntimeError(json.dumps(res))
    print("posted",post)
def main(mode):
    if mode=="search":
        from stock import contact
        contact(json.load(open("beast_search.json")),os.environ["PIXABAY_API_KEY"],"previews/beast");return save("Beast clip search","previews")
    items=json.load(open("beast.json"));os.makedirs("media/beast",exist_ok=True)
    state=json.load(open("beast_state.json")) if os.path.exists("beast_state.json") else []
    todo=[x for x in items if x["id"] not in state]
    if mode=="publish": todo=todo[:1]
    if not todo: sys.exit("No beast videos left. Add more items to beast.json.")
    tmp=tempfile.mkdtemp()
    for x in todo:
        path=f"media/beast/{x['id']}.mp4"
        if not os.path.exists(path): (__import__('quiz').render if x.get('kind')=='quiz' else render)(x,path,tmp);print("rendered",path,os.path.getsize(path)//1024,"kB")
    save("Beast videos","media/beast")
    if mode!="publish": return
    x=todo[0];path=f"media/beast/{x['id']}.mp4"
    url=f"https://cdn.jsdelivr.net/gh/{REPO}@{git('rev-parse','HEAD')}/{path}"
    for a in range(10):
        try: urllib.request.urlopen(urllib.request.Request(url,method="HEAD",headers=UA),timeout=60);break
        except Exception:
            if a==9: raise
            time.sleep(15)
    send(x,url,json.load(open(path[:-4]+".json"))["credit"])
    json.dump(state+[x["id"]],open("beast_state.json","w"),indent=1);save(f"Posted beast {x['id']}","beast_state.json")
if __name__=="__main__": main(sys.argv[1])
