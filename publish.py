"""Render the next unposted item and send it to Buffer.
Modes: preview, draft, publish, test:<id>|<id> (videos in previews/), check:<id>|<id> or check:all (one picture per shot),
search:<words>|<words> (contact sheets of clips)."""
import json,os,subprocess,sys,time,urllib.request
from stock import render,VERSION
REPO=os.environ.get("GITHUB_REPOSITORY","lovaelufimov12-crypto/InstaTiktokdiy")
# Instagram is paused. To bring it back, add "instagram":"<channel id from Buffer>" here.
CHANNELS={"tiktok":"6b1fd7fcce80d47a49ae8312","youtube":"6b1ff7c6ce80d47a49b04c0d"}
QUERY="""mutation P($input: CreatePostInput!){createPost(input:$input){
 ... on PostActionSuccess{post{id status}} ... on MutationError{message}}}"""
class Later(Exception): pass
def git(*a): return subprocess.run(["git",*a],check=True,capture_output=True,text=True).stdout.strip()
def save(msg,*paths):
    git("add",*paths)
    if git("status","--porcelain",*paths):
        git("commit","-m",msg);git("pull","--rebase");git("push")
def send(service,item,url,draft,due=None):
    meta={"instagram":{"instagram":{"type":"reel","shouldShareToFeed":True,"isAiGenerated":True}},
          "tiktok":{"tiktok":{"isAiGenerated":True}},
          "youtube":{"youtube":{"title":item["title"].rstrip(".")[:100],"categoryId":"26","privacy":"public",
                                "madeForKids":False,"isAiGenerated":True}}}[service]
    text=item["caption"]+(" #shorts" if service=="youtube" else "")
    if os.path.exists(f"media/{item['id']}.mp4"): text+="\n🎥 Pixabay"
    inp={"channelId":CHANNELS[service],"text":text,"schedulingType":"automatic","mode":"shareNow",
         "metadata":meta,"assets":[{"video":{"url":url,"metadata":{"thumbnailOffset":500}}}]}
    if draft: inp.update(mode="addToQueue",saveToDraft=True)
    if due: inp.update(mode="customScheduled",dueAt=due)
    req=urllib.request.Request("https://api.buffer.com",
        data=json.dumps({"query":QUERY,"variables":{"input":inp}}).encode(),
        headers={"Content-Type":"application/json","Authorization":"Bearer "+os.environ["BUFFER_API_KEY"],"User-Agent":"random-facts-diy"})
    for n in range(5):
        res=json.load(urllib.request.urlopen(req,timeout=120))
        post=((res.get("data") or {}).get("createPost") or {}).get("post")
        # the file host can need a few minutes: Buffer then makes no post, so it is safe to ask again
        if post or "could not be read" not in json.dumps(res) or n==4: break
        print(service,"cannot read the video yet, waiting");time.sleep(90)
    if service=="youtube" and ((post or {}).get("status")=="error" or "maximum number of posts" in json.dumps(res)):
        raise Later(f"youtube did not take {item['id']}, probably the daily limit. It is tried again next time. {json.dumps(res)[:300]}")
    if not post or post.get('status')=='error': raise RuntimeError(f"{service}: {json.dumps(res)}")
    print(service,"ok",post)
def sheet(video,out):
    """One picture from the middle of every shot, side by side."""
    from PIL import Image
    cuts=json.load(open(video[:-4]+".json"))["cuts"];w=len(cuts)-1;im=Image.new("RGB",(w*270,480))
    for i,(a,b) in enumerate(zip(cuts,cuts[1:])):
        subprocess.run(["ffmpeg","-y","-loglevel","error","-ss",f"{(a+b)/2:.2f}","-i",video,"-frames:v","1","-vf","scale=270:480",out+".tmp.png"],check=True)
        im.paste(Image.open(out+".tmp.png"),(i*270,0));os.remove(out+".tmp.png")
    im.save(out,quality=85)
def fresh(path):
    """True when the video was made by the current version of the video engine."""
    try: return os.path.exists(path) and json.load(open(path[:-4]+".json")).get("version")==VERSION
    except FileNotFoundError: return False
def catchup(times):
    """catchup:<UTC time>|<UTC time>: puts the videos YouTube lacks but TikTok has had in Buffer's schedule, one per time.
    Stops at the first refusal; the rest stay in the normal daily queue."""
    items=json.load(open("content.json"));state=json.load(open("state.json"))
    todo=[x for x in items if "shots" in x and "tiktok" in state.get(x["id"],[]) and "youtube" not in state.get(x["id"],[])]
    for item,due in zip(todo,times):
        path=f"media/{item['id']}.mp4"
        if not fresh(path): render(item,path)
        save(f"Add video {item['id']}",path,path[:-4]+".json")
        url=f"https://cdn.jsdelivr.net/gh/{REPO}@{git('rev-parse','HEAD')}/{path}"
        send("youtube",item,url,False,due)
        state.setdefault(item["id"],[]).append("youtube")
        json.dump(state,open("state.json","w"),indent=1);save(f"Scheduled {item['id']} for youtube at {due}","state.json")
def main(mode):
    if mode.startswith("catchup:"): return catchup(mode[8:].split("|"))
    if mode.startswith("search:"):
        from stock import contact
        contact(mode[7:].split("|"),os.environ["PIXABAY_API_KEY"]);return save("Clip search","previews")
    if mode.startswith(("test:","check:")):
        kind,_,ids=mode.partition(":");items=[x for x in json.load(open("content.json")) if x["id"] in ids.split("|") or (ids=="all" and "shots" in x)]
        os.makedirs("previews/check",exist_ok=True);jobs=[]
        def one(item):
            path=f"previews/{item['id']}.mp4"
            r=subprocess.run([sys.executable,"-c","import json,sys;from stock import render;render(json.loads(sys.argv[1]),sys.argv[2])",json.dumps(item),path],capture_output=True,text=True)
            print(item["id"],r.stdout[-600:],r.stderr[-1500:] if r.returncode else "ok",flush=True)
            if r.returncode: return item["id"]
            sheet(path,f"previews/check/{item['id']}.jpg")
            if kind=="check": os.remove(path)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(3) as ex: failed=[x for x in ex.map(one,items) if x]
        save(f"Preview {ids[:60]}","previews")
        if failed: sys.exit("failed: "+", ".join(failed))
        return
    items=json.load(open("content.json"))
    state=json.load(open("state.json")) if os.path.exists("state.json") else {}
    # scheduled runs: never more than one round a day, also when the posting time is moved
    if os.environ.get("GITHUB_EVENT_NAME")=="schedule" and time.time()-state.get("_last",0)<18*3600:
        print("Already posted within the last 18 hours, skipping");return
    # each channel has its own queue: the first item it has not had yet
    todo={sv:next((x for x in items if sv not in state.get(x["id"],[])),None) for sv in CHANNELS}
    if not any(todo.values()): sys.exit("The content bank is empty. Add more items to content.json.")
    os.makedirs("media",exist_ok=True);errors=[];urls={}
    for item in {x["id"]:x for x in todo.values() if x}.values():
        path=f"media/{item['id']}.mp4"
        if not fresh(path):  # one broken video must not stop the other channels
            try: render(item,path)
            except (Exception,SystemExit) as e: errors.append(f"{item['id']}: {e}");continue
        if mode=="preview": continue
        save(f"Add video {item['id']}",path,*[c for c in [path[:-4]+'.json'] if os.path.exists(c)])
        url=f"https://cdn.jsdelivr.net/gh/{REPO}@{git('rev-parse','HEAD')}/{path}"
        for attempt in range(10):
            try:
                urllib.request.urlopen(urllib.request.Request(url,method="HEAD",headers={"User-Agent":"Mozilla/5.0"}),timeout=60);break
            except Exception:
                if attempt==9: raise
                time.sleep(15)
        urls[item["id"]]=url
    if mode=="preview": sys.exit("\n".join(errors) or 0)
    left=min(sum(sv not in state.get(x["id"],[]) for x in items) for sv in CHANNELS)
    if left<=7: print(f"::warning::Only {left} videos left in content.json")
    for service,item in todo.items():
        if not item or item["id"] not in urls: continue
        try: send(service,item,urls[item["id"]],mode=="draft")
        except Later as e: print("::warning::",e);continue
        except Exception as e: errors.append(str(e));continue
        if mode=="publish":
            state.setdefault(item["id"],[]).append(service)
            state["_last"]=int(time.time())
            json.dump(state,open("state.json","w"),indent=1);save(f"Posted {item['id']} to {service}","state.json")
    if errors: sys.exit("\n".join(errors))
if __name__=="__main__":
    main(sys.argv[1] if len(sys.argv)>1 else "preview")
