"""Real footage from Pixabay with voice, captions and end card. Falls back to the cartoon."""
import json,math,os,random,subprocess,sys,tempfile,urllib.parse,urllib.request
from PIL import Image
import carpenter as cartoon
from carpenter import voices,soundtrack,caption_at,card,headline,badge,follow,SR,W,H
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
def fetch(q,key,used,tmp,need):
    def ok(h):
        tags=h.get("tags","").lower()
        return h["id"] not in used and h["duration"]>=min(need,5) and all(w in tags for w in q.lower().split())
    hits=[h for h in search(q,key) if ok(h)]
    if not hits: raise RuntimeError(f"no clip for {q!r}")
    h=random.Random(q).choice(hits[:6]);used.add(h["id"])
    v=h["videos"].get("large") or {};v=v if v.get("url") else h["videos"]["medium"]
    path=f"{tmp}/c{h['id']}.mp4"
    with urllib.request.urlopen(urllib.request.Request(v["url"],headers=UA),timeout=120) as r,open(path,"wb") as f: f.write(r.read())
    return path,h
def fetch_id(vid,key,tmp):
    h=search("",key,id=vid)[0]
    v=h["videos"].get("large") or {};v=v if v.get("url") else h["videos"]["medium"]
    path=f"{tmp}/c{vid}.mp4"
    with urllib.request.urlopen(urllib.request.Request(v["url"],headers=UA),timeout=120) as r,open(path,"wb") as f: f.write(r.read())
    return path,h
def is_ai(h): return bool(h.get("isAiGenerated")) or "ai generated" in h.get("tags","").lower() or "ai-generated" in h.get("tags","").lower()
def photos(q,key,**extra):
    url="https://pixabay.com/api/?"+urllib.parse.urlencode({"key":key,"q":q,"safesearch":"true","per_page":50,"image_type":"photo",**extra})
    return api(url).get("hits",[])
def contact(queries,key,outdir="previews/search"):
    """Contact sheets, 10 searches per sheet: 7 film clips (v) and 5 photos (p) per search, to choose by eye."""
    from PIL import ImageDraw,ImageOps
    from concurrent.futures import ThreadPoolExecutor
    from carpenter import F
    os.makedirs(outdir,exist_ok=True);index={}
    def thumb(u):
        try: return ImageOps.fit(Image.open(urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=60)).convert("RGB"),(164,164))
        except Exception: return Image.new("RGB",(164,164),(90,0,0))
    for s in range(0,len(queries),10):
        group=queries[s:s+10];sheet=Image.new("RGB",(12*166,len(group)*200),(20,20,20));d=ImageDraw.Draw(sheet)
        for r,q in enumerate(group):
            v=[("v",h,(h["videos"].get("small") or h["videos"]["tiny"]).get("thumbnail")) for h in search(q,key) if not is_ai(h)][:7]
            p=[("p",h,h["webformatURL"]) for h in photos(q,key) if not is_ai(h)][:5]
            cells=[(i,c) for i,c in enumerate(v)]+[(7+i,c) for i,c in enumerate(p)]
            with ThreadPoolExecutor(8) as ex: ims=list(ex.map(lambda c:thumb(c[1][2]),cells))
            d.text((4,r*200+2),q,font=F(20),fill=(255,220,80))
            for (i,(k,h,_)),im in zip(cells,ims):
                sheet.paste(im,(i*166,r*200+32));d.text((i*166+(60 if i==0 and False else 100),r*200+6),f"{k}{i}"+(f" {h['duration']}s" if k=="v" else ""),font=F(15),fill=(230,230,230))
            index[q]={f"{k}{i}":[h["id"],h["tags"][:80],h["user"],h.get("duration")] for i,(k,h,_) in cells}
        sheet.save(f"{outdir}/sheet{s//10:02d}.jpg",quality=82)
    json.dump(index,open(f"{outdir}/index.json","w"),ensure_ascii=False,indent=0)
def frames(path,dur,n,start):
    """Clip as 1080x1920 rgb frames, cropped to fill, slight slow zoom, looped if short."""
    vf=(f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,"
        f"scale=iw*1.08:ih*1.08,crop={W}:{H}:'(iw-ow)/2*(1-t/{dur})':'(ih-oh)/2',eq=brightness=-0.06:saturation=1.08")
    p=subprocess.Popen(["ffmpeg","-loglevel","error","-stream_loop","-1","-ss",f"{start:.2f}","-i",path,"-t",f"{dur:.3f}","-vf",vf,
        "-f","rawvideo","-pix_fmt","rgb24","-"],stdout=subprocess.PIPE)
    last=None
    for _ in range(n):
        b=p.stdout.read(W*H*3)
        if len(b)==W*H*3: last=b
        yield Image.frombytes("RGB",(W,H),last)
    p.kill()
def render(item,out):
    key=os.environ.get("PIXABAY_API_KEY")
    if item["kind"]!="f": return cartoon.render(item,out)  # cartoon is kept only for DIY items
    if not key: sys.exit("PIXABAY_API_KEY missing")
    tmp=tempfile.mkdtemp();texts=[item.get("hook") or item["title"],*item["steps"],item["outro"]]
    texts[0]=texts[0] if texts[0][-1] in ".!?" else texts[0]+"."
    parts=voices(texts,tmp)
    durs=[math.ceil(max(3.0,len(x)/SR+.6 if x else len(s.split())/2.5+.8)*30)/30 for x,s in zip(parts,texts)]
    used=set();clips=[]
    pinned=item.get("clips") or []
    for n,(q,d) in enumerate(zip(item.get("queries") or ["tools"]*len(texts),durs)):
        if n<len(pinned) and pinned[n]:
            clips.append(fetch_id(pinned[n],key,tmp)+(0,));used.add(pinned[n]);continue
        for qq in ([q] if clips else [q,"workshop","tool","construction"]):
            try: clips.append(fetch(qq,key,used,tmp,d)+(0,));break
            except RuntimeError: print("no clip for",qq)
        else:
            if not clips: sys.exit("no footage found")
            p,h,_=clips[0];clips.append((p,h,2.5*n))  # reuse the opening clip, later in time
    soundtrack(f"{tmp}/m.wav",parts,durs)
    part_file=out[:-4]+".part.mp4"
    enc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s",f"{W}x{H}","-r","30","-i","-",
        "-i",f"{tmp}/m.wav","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-shortest",
        "-movflags","+faststart",part_file],stdin=subprocess.PIPE)
    head=headline(item);last=len(texts)-1;badges={j:badge(j,last-1) for j in range(1,last)}
    for i,((path,h,start),part,dur) in enumerate(zip(clips,parts,durs)):
        n=round(dur*30);length=len(part)/SR if part else dur-.6;cards={}
        for k,f in enumerate(frames(path,dur,n,start)):
            line=caption_at(texts[i],k/30-.2,length)
            if line not in cards: cards[line]=card(line)
            for o in (cards[line],head)+((badges[i],) if 0<i<last and item["kind"]!="f" else ())+((follow(k/max(1,n-1)),) if i==last else ()):
                f.paste(o,(0,0),o)
            enc.stdin.write(f.tobytes())
    enc.stdin.close()
    if enc.wait(): sys.exit("ffmpeg failed")
    os.rename(part_file,out)
    names=sorted({h["user"] for _,h,_ in clips})
    print("clips used:",[h["id"] for _,h,_ in clips]);json.dump({"clip_ids":[h["id"] for _,h,_ in clips],"credit":"🎥 Clips: "+", ".join(names)+" via Pixabay"},open(out[:-4]+".json","w"),ensure_ascii=False)
