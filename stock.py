"""Real film and photos from Pixabay, cut to the voice word by word.

An item has "shots": a list of [spoken words, clip]. The words of all shots together are the voice-over.
Each clip starts on the exact word where its shot starts. A clip is "v<id>" (film) or "p<id>" (photo),
optionally with "@<start second>" and "/<crop 0-100>" (0 = left edge, 50 = middle), e.g. "v4974@3/30".
"""
import json,os,subprocess,sys,tempfile,urllib.parse,urllib.request
import numpy as np
from PIL import Image,ImageDraw,ImageFilter,ImageOps
import carpenter as cartoon
from carpenter import follow,F,W,H
from render import wrap
import voice
FPS=30;SR=44100;VERSION=2
YELLOW=(255,214,64);WHITE=(255,255,255)
UA={"User-Agent":"Mozilla/5.0 random-facts-diy"}
def api(url):
    """Pixabay allows 100 calls a minute: wait and retry instead of failing."""
    import time,urllib.error
    for n in range(6):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=60))
        except (urllib.error.HTTPError,urllib.error.URLError,TimeoutError) as e:
            if getattr(e,"code",429) not in (429,500,502,503) or n==5: raise RuntimeError(f"Pixabay: {getattr(e,'code',e)}") from None
            time.sleep(15)
def search(q,key,**extra):
    url="https://pixabay.com/api/videos/?"+urllib.parse.urlencode({"key":key,"q":q,"safesearch":"true","per_page":50,"video_type":"film",**extra})
    return api(url).get("hits",[])
def is_ai(h): return bool(h.get("isAiGenerated")) or "ai generated" in h.get("tags","").lower() or "ai-generated" in h.get("tags","").lower()
def photos(q,key,**extra):
    url="https://pixabay.com/api/?"+urllib.parse.urlencode({"key":key,"q":q,"safesearch":"true","per_page":50,"image_type":"photo",**extra})
    return api(url).get("hits",[])
def contact(queries,key,outdir="previews/search"):
    """Contact sheets, 10 searches per sheet: 7 film clips (v) and 5 photos (p) per search, to choose by eye."""
    from concurrent.futures import ThreadPoolExecutor
    os.makedirs(outdir,exist_ok=True);index={}
    def thumb(u):
        import time
        for n in range(4):
            try: return ImageOps.fit(Image.open(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60)).convert("RGB"),(164,164))
            except Exception: time.sleep(8)
        return Image.new("RGB",(164,164),(90,0,0))
    for s in range(0,len(queries),10):
        group=queries[s:s+10];sheet=Image.new("RGB",(12*166,len(group)*200),(20,20,20));d=ImageDraw.Draw(sheet)
        for r,q in enumerate(group):
            v=[("v",h,(h["videos"].get("small") or h["videos"]["tiny"]).get("thumbnail")) for h in search(q,key) if not is_ai(h)][:7]
            p=[("p",h,h["webformatURL"]) for h in photos(q,key) if not is_ai(h)][:5]
            cells=[(i,c) for i,c in enumerate(v)]+[(7+i,c) for i,c in enumerate(p)]
            with ThreadPoolExecutor(4) as ex: ims=list(ex.map(lambda c:thumb(c[1][2]),cells))
            for (i,(k,h,_)),im in zip(cells,ims):
                sheet.paste(im,(i*166,r*200+32));d.text((i*166+100,r*200+6),f"{k}{i}"+(f" {h['duration']}s" if k=="v" else ""),font=F(15),fill=(230,230,230))
            d.text((4,r*200+34),q,font=F(20),fill=(255,220,80),stroke_width=3,stroke_fill=(0,0,0))
            index[q]={f"{k}{i}":[h["id"],h["tags"][:80],h["user"],h.get("duration")] for i,(k,h,_) in cells}
        sheet.save(f"{outdir}/sheet{s//10:02d}.jpg",quality=82)
    json.dump(index,open(f"{outdir}/index.json","w"),ensure_ascii=False,indent=0)
def download(url,path):
    with urllib.request.urlopen(urllib.request.Request(url,headers=UA),timeout=180) as r,open(path,"wb") as f: f.write(r.read())
    return path
def load(ref,key,tmp):
    """'v123@2/40' -> dict with file path, author, start second and crop position"""
    ref,_,crop=ref.partition("/");ref,_,start=ref.partition("@");kind,num=ref[0],ref[1:]
    hits=(search if kind=="v" else photos)("",key,id=num)
    if not hits: raise RuntimeError(f"clip {ref} is gone from Pixabay")
    h=hits[0]
    if kind=="v":
        # smallest version that still fills the height, so nothing is upscaled more than needed
        sizes=[v for v in h["videos"].values() if v.get("url")];big=[v for v in sizes if v["height"]>=1900]
        v=min(big,key=lambda v:v["height"]) if big else max(sizes,key=lambda v:v["height"]);url=v["url"]
    else: url=h.get("fullHDURL") or h["largeImageURL"]
    path=f"{tmp}/{ref}"
    if not os.path.exists(path): download(url,path)
    return dict(kind=kind,path=path,user=h["user"],start=float(start or 0),crop=float(crop or 50)/100,duration=h.get("duration"),ref=ref)
def film(c,n):
    """n frames of film, cropped to 9:16. A clip that is too short is slowed down a little, never looped."""
    out=subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",c["path"]],capture_output=True,text=True).stdout
    have=max(.5,float(out)-.1);need=n/FPS;start=min(c["start"],max(0,have-need));slow=max(1,need/(have-start))
    vf=(f"setpts={slow:.3f}*PTS,fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={W}:{H}:(iw-ow)*{c['crop']}:(ih-oh)/2,eq=contrast=1.04:saturation=1.06")
    p=subprocess.Popen(["ffmpeg","-loglevel","error","-ss",f"{start:.2f}","-i",c["path"],"-an","-vf",vf,"-frames:v",str(n),
        "-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
    last=None
    for _ in range(n):
        b=p.stdout.read(W*H*3)
        if len(b)==W*H*3: last=b
        if last is None: raise RuntimeError(f"cannot read {c['ref']}")
        yield Image.frombytes("RGB",(W,H),last)
    p.stdout.close();p.wait()
def photo(c,n,inward):
    """A photo with a slow, smooth camera push (in or out)."""
    z=1.12;im=ImageOps.exif_transpose(Image.open(c["path"])).convert("RGBA")
    im=Image.alpha_composite(Image.new("RGBA",im.size,(236,236,232,255)),im).convert("RGB")  # cut-out pictures get a plain background
    im=ImageOps.fit(im,(round(W*z),round(H*z)),Image.LANCZOS,centering=(c["crop"],.5))
    for k in range(n):
        p=k/max(1,n-1);s=z-(z-1)*(p if inward else 1-p)
        yield im.transform((W,H),Image.AFFINE,(s,0,(im.width-W*s)/2,0,s,(im.height-H*s)/2),Image.BICUBIC)
def title_card(text):
    t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t);f=F(84);lines=wrap(d,text,f,880);y=330
    for l in lines:
        w=d.textlength(l,font=f);d.rounded_rectangle((540-w/2-28,y-6,540+w/2+28,y+106),20,fill=YELLOW)
        d.text((540,y+50),l,font=f,fill=(16,16,20),anchor="mm");y+=112
    return t
def caption(words,active):
    """A few words at a time, low in the frame but above the app buttons. The spoken word is yellow."""
    f=F(90);t=Image.new("RGBA",(W,H));d=ImageDraw.Draw(t);space=d.textlength(" ",font=f);rows=[[]]
    for i,w in enumerate(words):
        if rows[-1] and sum(d.textlength(words[j],font=f)+space for j in rows[-1])+d.textlength(w,font=f)>880: rows.append([])
        rows[-1].append(i)
    place=[];y=1240-len(rows)*52
    for r in rows:
        x=540-(sum(d.textlength(words[j],font=f) for j in r)+space*(len(r)-1))/2
        for j in r: place.append((x,y,j));x+=d.textlength(words[j],font=f)+space
        y+=104
    s=Image.new("L",(W//4,H//4));sd=ImageDraw.Draw(s);small=F(22)
    for x,y,j in place: sd.text((x/4,y/4+1.5),words[j],font=small,fill=230,anchor="lm",stroke_width=3)
    t.paste((0,0,0,255),(0,0),s.filter(ImageFilter.GaussianBlur(3)).resize((W,H),Image.BILINEAR))
    for x,y,j in place: d.text((x,y),words[j],font=f,fill=YELLOW if j==active else WHITE,anchor="lm",stroke_width=5,stroke_fill=(0,0,0))
    return t
def groups(words):
    """Caption groups: at most 3 words, never across a shot change or punctuation."""
    out=[]
    for w in words:
        g=out[-1] if out else None
        if not g or len(g)==3 or g[-1]["shot"]!=w["shot"] or g[-1]["text"][-1] in ".,?!:": out.append([w])
        else: g.append(w)
    return out
def render(item,out):
    if item["kind"]!="f": return cartoon.render(item,out)  # cartoon is kept only for DIY items
    if "shots" not in item: sys.exit(f"{item['id']} has no shots. See README.")
    key=os.environ.get("PIXABAY_API_KEY")
    if not key: sys.exit("PIXABAY_API_KEY missing")
    tmp=tempfile.mkdtemp();shots=item["shots"];clips=[]
    for text,ref in shots:
        try: clips.append(load(ref,key,tmp))
        except Exception as e:
            print("::warning::",item["id"],e);clips.append(None)
    if not any(clips): sys.exit("no footage found")
    for i,c in enumerate(clips):  # a clip that has disappeared: keep the neighbour on screen
        if c is None: clips[i]=next(x for x in clips[i::-1]+clips[i:] if x)
    words,total=voice.speak([s[0] for s in shots],tmp)
    total+=.9  # room for the follow button after the last word
    n=round(total*FPS);starts=[0]+[round((next(w for w in words if w["shot"]==i)["start"]-.07)*FPS) for i in range(1,len(shots))]+[n]
    voice.mix(tmp,total,[s/FPS for s in starts[1:-1]])
    part=out[:-4]+".part.mp4"
    enc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r",str(FPS),"-i","-",
        "-i",f"{tmp}/mix.wav","-c:v","libx264","-preset","medium","-crf","20","-maxrate","7M","-bufsize","14M","-pix_fmt","yuv420p",
        "-c:a","aac","-b:a","192k","-movflags","+faststart",part],stdin=subprocess.PIPE)
    title=title_card(item["title"]);title_end=round(next((w["end"] for w in words if w["text"][-1] in ".?!"),2.5)*FPS)
    gs=groups(words);cards={};k=0;tail=max(starts[-2],n-round(2.2*FPS))
    for i,c in enumerate(clips):
        m=starts[i+1]-starts[i]
        for f in (film(c,m) if c["kind"]=="v" else photo(c,m,i%2==0)):
            t=k/FPS;g=next((j for j in range(len(gs)-1,-1,-1) if gs[j][0]["start"]-.05<=t),0)
            if t<gs[g][-1]["end"]+.35:
                a=max([j for j,w in enumerate(gs[g]) if w["start"]-.05<=t],default=0)
                if (g,a) not in cards: cards={(g,a):caption([w["text"] for w in gs[g]],a)}
                f.paste(cards[g,a],(0,0),cards[g,a])
            if k<title_end: f.paste(title,(0,0),title)
            if k>=tail: o=follow((k-tail)/max(1,n-tail));f.paste(o,(0,0),o)
            enc.stdin.write(f.tobytes());k+=1
    enc.stdin.close()
    if enc.wait(): sys.exit("ffmpeg failed")
    os.rename(part,out)
    names=sorted({c["user"] for c in clips})
    json.dump({"version":VERSION,"clips":[c["ref"] for c in clips],"cuts":[round(s/FPS,2) for s in starts],
        "words":[[w["text"],round(w["start"],2)] for w in words],
        "credit":"🎥 "+", ".join(names)+" via Pixabay"},open(out[:-4]+".json","w"),ensure_ascii=False)
