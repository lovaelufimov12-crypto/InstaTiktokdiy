"""Voice-over (Kokoro), exact word times (PocketSphinx) and the sound mix."""
import os,re,subprocess
import numpy as np
SR=44100
VOICE=os.environ.get("KOKORO_VOICE","am_michael");SPEED=1.06
ONES="zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS="_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
IPA={"tʃ":"CH","dʒ":"JH","ʧ":"CH","ʤ":"JH","aɪ":"AY","aʊ":"AW","eɪ":"EY","oʊ":"OW","ɔɪ":"OY","ɑ":"AA","æ":"AE","ʌ":"AH","ə":"AH","ɐ":"AH","ɔ":"AO","ɛ":"EH",
     "ɜ":"ER","ɚ":"ER","ɪ":"IH","i":"IY","ʊ":"UH","u":"UW","b":"B","d":"D","ð":"DH","f":"F","ɡ":"G","g":"G","h":"HH","k":"K","l":"L","m":"M","n":"N","ŋ":"NG",
     "p":"P","ɹ":"R","r":"R","s":"S","ʃ":"SH","t":"T","ɾ":"D","θ":"TH","v":"V","w":"W","j":"Y","z":"Z","ʒ":"ZH","A":"EY","I":"AY","O":"OW","W":"AW","Y":"OY","ᵊ":"AH","ᵻ":"IH"}
def number(n):
    if n<20: return [ONES[n]]
    if n<100: return [TENS[n//10]]+([ONES[n%10]] if n%10 else [])
    if 1100<=n<2000: return number(n//100)+(number(n%100) if n%100>9 else ["hundred"] if not n%100 else ["oh",ONES[n%100]])
    if n<1000: return number(n//100)+["hundred"]+(number(n%100) if n%100 else [])
    return number(n//1000)+["thousand"]+(number(n%1000) if n%1000 else [])
def spoken(word):
    """How a written word is said: '1942' -> nineteen forty two, '3M' -> three m, 'non-stick' -> non stick"""
    out=[]
    for x in re.findall(r"\d+(?:\.\d+)?s?|[A-Za-z']+",word.replace("’","'")):
        if x[0].isdigit():
            a,_,b=x.rstrip("s").partition(".");w=number(int(a))+(["point"]+[ONES[int(c)] for c in b] if b else [])
            if x[-1]=="s": w[-1]=w[-1][:-1]+"ies" if w[-1][-1]=="y" else w[-1]+"s"
            out+=w
        elif x.isupper() and 1<len(x)<4 and x not in("IT",): out+=list(x.lower())
        else: out.append(x.lower().strip("'"))
    return out
def align(audio,rate,texts,phonemize):
    """Start and end second of every written word in one spoken sentence."""
    from pocketsphinx import Decoder
    x=np.interp(np.arange(0,len(audio)/rate,1/16000),np.arange(len(audio))/rate,audio)
    said=[spoken(t) for t in texts];d=Decoder(samprate=16000,bestpath=False,loglevel="FATAL")
    for w in {w for s in said for w in s}:
        if not d.lookup_word(w):
            ph=re.findall("|".join(sorted(IPA,key=len,reverse=True)),phonemize(w));d.add_word(w," ".join(IPA[p] for p in ph) or "AH",True)
    d.set_align_text(" ".join(w for s in said for w in s));d.start_utt()
    d.process_raw((x/max(1e-6,abs(x).max())*20000).astype("int16").tobytes(),full_utt=True);d.end_utt()
    seg=[(s.start_frame/100,(s.end_frame+1)/100) for s in d.seg() or [] if not s.word.startswith(("<","["))]
    if len(seg)!=sum(map(len,said)):  # alignment failed: share the time by length
        print("::warning:: word timing estimated for:"," ".join(texts))
        c=np.cumsum([0]+[len(t)+(4 if t[-1] in ",.?!" else 0) for t in texts])/sum(len(t)+(4 if t[-1] in ",.?!" else 0) for t in texts)*len(audio)/rate
        return list(zip(c[:-1],c[1:]))
    out=[];k=0
    for s in said: out.append((seg[k][0],seg[k+len(s)-1][1]));k+=len(s)
    return out
def trim(a,rate):
    loud=np.flatnonzero(abs(a)>.012);pad=int(.03*rate)
    return a[max(0,loud[0]-pad):loud[-1]+pad*2]
def speak(shots,tmp):
    """Speaks sentence by sentence. Returns words [{text,shot,start,end}] and total seconds; writes voice.wav."""
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k=Kokoro("voices/kokoro-v1.0.onnx","voices/voices-v1.0.bin")
    words=[dict(text=w,shot=i) for i,s in enumerate(shots) for w in s.split()];sentences=[[]]
    for w in words:
        sentences[-1].append(w)
        if w["text"][-1] in ".?!": sentences.append([])
    t=.12;parts=[np.zeros(int(.12*24000),"float32")]
    for s in filter(None,sentences):
        a,rate=k.create(" ".join(w["text"] for w in s),voice=VOICE,speed=SPEED,lang="en-us");a=trim(a,rate)
        for w,(b,e) in zip(s,align(a,rate,[w["text"] for w in s],lambda x:k.tokenizer.phonemize(x,"en-us"))): w.update(start=t+b,end=t+e)
        gap=np.zeros(int(.2*rate),"float32");parts+=[a,gap];t+=(len(a)+len(gap))/rate
    sf.write(f"{tmp}/voice.wav",np.concatenate(parts),rate)
    return words,t-.2
def music(total,cuts):
    """Quiet, warm background: soft chords, a plucked line and a light pulse. A faint swish on each cut."""
    n=int(total*SR);t=np.arange(n)/SR;out=np.zeros((n,2));beat=60/92
    chords=[(57,60,64,67),(53,57,60,64),(48,55,60,64),(55,59,62,65)];hz=lambda m:440*2**((m-69)/12);rng=np.random.default_rng(4)
    def add(at,sound,pan=0):
        i=int(at*SR);s=sound[:max(0,n-i)]
        if len(s): out[i:i+len(s),0]+=s*(1-pan);out[i:i+len(s),1]+=s*(1+pan)
    for b in range(int(total/(4*beat))+1):
        c=chords[b%4];d=np.arange(int(4.4*beat*SR))/SR;env=np.minimum(1,d/.5)*np.minimum(1,np.maximum(0,(4.4*beat-d))/.5)
        for m in c:
            for det,pan in ((-.12,-.5),(.12,.5)): add(b*4*beat,sum(np.sin(2*np.pi*hz(m)*2**(det/12)*h*d)/h**2.2 for h in(1,2,3))*env*.028,pan)
        add(b*4*beat,np.sin(2*np.pi*hz(c[0]-12)*d)*env*.07)
        for j,m in enumerate((0,2,1,3,2,1,3,2)):
            q=np.arange(int(.9*SR))/SR;f=hz(c[m]+12);add((b*4+j*.5)*beat,(np.sin(2*np.pi*f*q)+.35*np.sin(4*np.pi*f*q)*np.exp(-9*q))*np.exp(-5.5*q)*np.minimum(1,q/.004)*.045,.35*(-1)**j)
        for j in range(4):
            q=np.arange(int(.25*SR))/SR;add((b*4+j)*beat,np.sin(2*np.pi*(48*q+5*(1-np.exp(-30*q))))*np.exp(-16*q)*(.12 if j%2==0 else .05))
    for c in cuts:
        q=np.arange(int(.22*SR))/SR;noise=rng.normal(size=len(q));noise=np.convolve(noise,np.ones(9)/9,"same")
        add(max(0,c-.1),noise*np.sin(np.pi*q/.22)**2*.05)
    return out*np.minimum(1,(total-t)/.6)[:,None]
def mix(tmp,total,cuts):
    import soundfile as sf
    sf.write(f"{tmp}/music.wav",music(total,cuts),SR)
    # voice: clear and even. Music ducks under the voice. Final level -14 LUFS, what the apps play at.
    fc=("[0:a]aresample=44100,highpass=f=75,equalizer=f=220:t=q:w=1:g=-1.5,equalizer=f=3500:t=q:w=1:g=2.5,"
        "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,pan=stereo|c0=c0|c1=c0,apad,asplit[v][key];"
        "[1:a]volume=0.9[m];[m][key]sidechaincompress=threshold=0.04:ratio=5:attack=15:release=350[d];"
        "[v][d]amix=inputs=2:duration=longest:normalize=0,")
    base=["ffmpeg","-y","-hide_banner","-i",f"{tmp}/voice.wav","-i",f"{tmp}/music.wav"]
    import json
    log=subprocess.run([*base,"-t",f"{total:.3f}","-filter_complex",fc+"loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json","-f","null","-"],capture_output=True,text=True,check=True).stderr
    m=json.loads(log[log.rindex("{"):log.rindex("}")+1])
    gain=-14-float(m["input_i"])
    subprocess.run([*base,"-loglevel","error","-t",f"{total:.3f}","-filter_complex",fc+f"volume={gain:.2f}dB,alimiter=limit=0.84:level=false","-ar",str(SR),f"{tmp}/mix.wav"],check=True)
