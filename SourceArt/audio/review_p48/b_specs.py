from rv import *
c = json.load(open(AU+"/cues.json")); ev = c["events"]
def strip(files, gains=None, seg=0.5, name="x"):
    x = np.zeros(int(seg*SR*len(files)) + SR//10)
    for i, f in enumerate(files):
        a = dec(f)[:int(seg*SR)-SR//20]; place(x, a/np.abs(a).max()*0.8, i*seg)
    p = name + ".wav"
    with wave.open(p, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x*32767).astype(np.int16).tobytes())
    subprocess.run(["ffmpeg","-v","error","-y","-i",p,"-lavfi","showspectrumpic=s=1400x700:mode=combined:scale=log:fscale=log:legend=1:stop=16000",name+".png"],check=True)
O = json.load(open(OLD+"cues_p44_guns.json"))["events"]
strip([W+v for v in ev["blaster_fire"][0]["variants"]] + [OLD+O["blaster_fire"][0]["variants"][0], OLD+O["blaster_fire"][1]["variants"][0]], name="spec_fire")
strip([W+v for v in ev["bullet_hit_metal"][0]["variants"]], seg=0.6, name="spec_metal")
