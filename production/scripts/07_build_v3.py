#!/usr/bin/env python3
"""V3 PROPRE — refonte complète au rythme de la vidéo de référence (analyse PySceneDetect/MediaPipe),
 même timeline voix vérifiée (synchro intacte) :

- Rythme référence : recadrages mesurés par chunk de sous-titre (cible visage
  43% ouverture tenue, alternance 50%/37%, CTA tenu 52% ; z calculé par MediaPipe)
- Étalonnage par segment hérité des mesures V2 (exposition individuelle)
  (Grain cinéma testé puis REJETÉ sur mesures : alls=5 à CRF16 = 86 Mbit/s
   contre 5 Mbit/s sans grain — le grain aléatoire fait exploser le débit
   sans bénéfice visible après compression plateforme.)
- Cartes ANIMÉES image par image (04_anim_cards.py) : cascade + flottement
  + reflet qui balaie ; carte de fin animée (logo pop, CTA pulsant).
- Sous-titres « pop » : échelle 0,84 → 1,0 en 0,16 s à l'apparition (eval=frame).
- Audio restauré : adeclick + afftdn doux + dé-esseur léger (chaîne validée
  par transcription Whisper A/B : texte identique, plancher de silence −0,6 dB,
  parole inchangée), compresseur sidechain plus doux (moins de pompage),
  whooshes de transition synthétisés + petite note de fin sur la carte finale.
- Encodage master : libx264 preset medium, CRF 15, en 2 passes (base puis habillage)
  pour maîtriser la mémoire. Loudnorm −14 LUFS / TP −1.
Aucun outil payant. Prérequis : 01_assets.py (PNG cues/logo), 04_anim_cards.py.
"""
import os, sys, json, math, shutil, subprocess, wave
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROD = os.path.join(REPO, "production"); ASSETS = os.path.join(PROD, "assets"); OUT = os.path.join(PROD, "output")
WORK = os.environ.get("VIDEO_PRO_WORK", "/tmp/video_pro_ai_build_v3")
os.makedirs(WORK, exist_ok=True); os.makedirs(OUT, exist_ok=True)
RAW = os.path.join(REPO, "Vidéo sans titre (11).mp4")
FORCE = "--force" in sys.argv
FF = shutil.which("ffmpeg") or __import__("imageio_ffmpeg").get_ffmpeg_exe()
print("ffmpeg:", FF)

def run(cmd, label=""):
    print("\n====", label, "====\n", " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd))
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    print("\n".join(r.stdout.splitlines()[-12:]))
    if r.returncode != 0: raise SystemExit(f"ÉCHEC {label} ({r.returncode})")
    return r.stdout

KEEPS = [(0.62,3.36),(3.86,6.90),(8.41,10.75),(11.17,15.39),(16.15,17.05),(17.20,19.26),(19.50,23.00),(23.15,46.20)]
PARENT_ZOOM = [(0.62,3.36,1.00),(3.86,6.90,1.17),(8.41,10.75,1.00),(11.17,15.39,1.13),(16.15,17.05,1.00),
             (17.20,19.26,1.18),(19.50,23.00,1.00),(23.15,28.90,1.12),(28.90,30.83,1.00),(30.83,32.85,1.32),
             (32.85,38.41,1.16),(38.41,43.90,1.00),(43.90,46.20,1.20)]
PARENT_EXPO = [-0.013,-0.010,-0.008,+0.004,-0.003,+0.003,-0.004,-0.016,+0.006,+0.006,+0.012,+0.023,+0.012]
CARDS_OLD = [(13.20,15.27),(25.50,28.90),(34.20,37.20)]; END_DUR = 3.0

def old_to_trimmed(t):
    acc=0.0
    for a,b in KEEPS:
        if t<=a: return acc+max(0.0,t-a)
        if t<=b: return acc+(t-a)
        acc+=b-a
    return acc

TRIMMED_DUR = sum(b-a for a,b in KEEPS)
CARDS_TRIM = [(old_to_trimmed(a),old_to_trimmed(b)) for a,b in CARDS_OLD]
SPK_TRIM = [(0.0,CARDS_TRIM[0][0]),(CARDS_TRIM[0][1],CARDS_TRIM[1][0]),(CARDS_TRIM[1][1],CARDS_TRIM[2][0]),(CARDS_TRIM[2][1],TRIMMED_DUR)]
FINAL_DUR = TRIMMED_DUR+END_DUR
print(f"parole {TRIMMED_DUR:.2f}s finale {FINAL_DUR:.2f}s cartes {CARDS_TRIM}")

# --- V3 : segmentation fine (bornes de sous-titres) + zoom mesuré par chunk (MediaPipe) ---
def _trim_to_raw(tt):
    acc=0.0
    for a,b in KEEPS:
        if tt <= acc+(b-a)+1e-9: return a+(tt-acc)
        acc+=b-a
    return KEEPS[-1][1]
def _trim_start(tt):  # borne de début : une limite exacte appartient au keep SUIVANT
    acc=0.0
    for a,b in KEEPS:
        if tt < acc+(b-a)-1e-9: return a+(tt-acc)
        acc+=b-a
    return KEEPS[-1][1]
def _trim_end(tt):    # borne de fin : une limite exacte appartient au keep COURANT
    acc=0.0
    for a,b in KEEPS:
        if tt <= acc+(b-a)+1e-9: return a+(tt-acc)
        acc+=b-a
    return KEEPS[-1][1]
_FACE={}
def _face_w(traw):
    k=round(traw*2)/2
    if k in _FACE: return _FACE[k]
    w=None
    try:
        import cv2, mediapipe as mp
        if not hasattr(_face_w,"_mesh"):
            _face_w._mesh=mp.solutions.face_mesh.FaceMesh(static_image_mode=True,max_num_faces=1,refine_landmarks=True)
            _face_w._cap=cv2.VideoCapture(RAW)
        cap=_face_w._cap
        cap.set(cv2.CAP_PROP_POS_MSEC,k*1000); ok,fr=cap.read()
        if ok:
            r=_face_w._mesh.process(cv2.cvtColor(fr,cv2.COLOR_BGR2RGB))
            if r.multi_face_landmarks:
                lm=r.multi_face_landmarks[0].landmark; w=100*(lm[454].x-lm[234].x)
    except Exception as e:
        print("MediaPipe indisponible, zooms par défaut:",e)
    _FACE[k]=w; return w
def _parent_expo(traw):
    for (a,b,_z),e in zip(PARENT_ZOOM,PARENT_EXPO):
        if a-0.05<=traw<=b: return e
    return PARENT_EXPO[-1]
def build_segments_v3():
    cues=json.load(open(os.path.join(ASSETS,"cues.json"),encoding="utf-8"))
    cue_pts=[old_to_trimmed(c["start_old"]) for c in cues]+[old_to_trimmed(c["end_old"]) for c in cues]
    def in_card(t): return any(a-0.01<=t<=b+0.01 for a,b in CARDS_TRIM)
    chunks=[]  # [trim_a, trim_b] dans UN seul keep, couverture complète des keeps (fenêtres cartes incluses)
    acc=0.0
    for ka,kb in KEEPS:
        ta,tb=acc,acc+(kb-ka); acc=tb
        pts={round(ta,3),round(tb,3)}
        for t in cue_pts+[26.48]:
            if ta-0.01<=t<=tb+0.01: pts.add(round(t,3))
        for a,b in CARDS_TRIM:
            for t in (a,b):
                if ta-0.01<=t<=tb+0.01: pts.add(round(t,3))
        sp=sorted(pts)
        raw_chunks=[[x,y] for x,y in zip(sp,sp[1:]) if y-x>0.04]
        merged=[]
        for ch in raw_chunks:
            if merged and abs(merged[-1][1]-ch[0])<0.01 and abs(merged[-1][1]-26.48)>0.01:  # 26.48 = coupure de prise protégée
                prev_card=in_card((merged[-1][0]+merged[-1][1])/2); ch_card=in_card((ch[0]+ch[1])/2)
                short = ch[1]-ch[0]<1.0 or merged[-1][1]-merged[-1][0]<1.0
                if prev_card==ch_card and (short or prev_card):
                    merged[-1][1]=ch[1]; continue
            merged.append(ch[:])
        chunks.extend(merged)
    # sliver juste après la coupure de prise (26.48) : fusionne vers l'aval pour garder le masque punch-in
    for i in range(len(chunks)-2):
        if abs(chunks[i][1]-26.48)<0.01 and chunks[i+1][1]-chunks[i+1][0]<0.30:
            chunks[i+1]=[chunks[i+1][0],chunks[i+2][1]]; del chunks[i+2]; break
    cta=[ch for ch in chunks if ch[0]>=37.20-0.01]
    if len(cta)>1:
        chunks=[ch for ch in chunks if ch[0]<37.20-0.01]+[[cta[0][0],cta[-1][1]]]
    segs=[]; expo=[]; alt=0
    print("=== V3 segments (rythme référence, zooms mesurés) ===")
    for i,(a,b) in enumerate(chunks):
        traw_mid=_trim_to_raw((a+b)/2); fw=_face_w(traw_mid)
        if in_card((a+b)/2):
            tgt=None; z=1.0
        else:
            if a>=37.20-0.01: tgt=52.0
            elif a<2.86: tgt=43.0
            else:
                alt+=1; tgt=50.0 if alt%2==1 else 37.0
            z=1.12 if fw is None else max(1.0,min(1.35,tgt/fw))
        segs.append((_trim_start(a),_trim_end(b),round(z,2)))
        expo.append(_parent_expo(traw_mid))
        print(f" chunk{i}: trimmed {a:5.2f}-{b:5.2f} brut_mid {traw_mid:5.2f} visage_brut {(fw if fw else -1):5.1f}% cible {(tgt if tgt else 0):.0f}% z={z:.2f}")
    for (a,b,_z) in segs:
        assert any(ka-0.06<=a and b<=kb+0.06 for ka,kb in KEEPS), f"segment hors keep: {(a,b)}"
    tot=sum(b-a for a,b,_ in segs)
    assert abs(tot-TRIMMED_DUR)<0.15, f"couverture {tot:.2f} != {TRIMMED_DUR:.2f}"
    print(f" V3: {len(segs)} segments, couverture brute {tot:.2f}s == parole {TRIMMED_DUR:.2f}s OK")
    return segs,expo
ZOOM_SEGS,EXPO=build_segments_v3()


def grade(i):
    br = -0.01 + EXPO[i]
    return (f"hqdn3d=2:1.5:3:3,eq=contrast=1.07:saturation=1.12:brightness={br:.3f},"
            f"colorbalance=rs=0.03:gs=0.0:bs=0.02:rm=0.04:gm=0.01:bm=-0.01:rh=0.03:gh=0.01:bh=-0.015,"
            f"unsharp=5:5:0.7:3:3:0.7,vignette=angle=PI/5")

# 1. maître V2
TRIMMED = os.path.join(WORK,"trimmed_master_v2.mp4")
if FORCE or not os.path.exists(TRIMMED):
    n=len(ZOOM_SEGS)
    fc=[f"[0:v]split={n}"+"".join(f"[sv{i}]" for i in range(n)), f"[0:a]asplit={n}"+"".join(f"[sa{i}]" for i in range(n))]
    for i,(a,b,z) in enumerate(ZOOM_SEGS):
        if z>1.0:
            cw=int(1080/z)//2*2; ch=int(1920/z)//2*2; chain=f"trim=start={a}:end={b},setpts=PTS-STARTPTS,crop={cw}:{ch}:{(1080-cw)//2}:60,scale=1080:1920:flags=lanczos"
        else:
            chain=f"trim=start={a}:end={b},setpts=PTS-STARTPTS"
        fc.append(f"[sv{i}]{chain},{grade(i)},fps=30,settb=AVTB,setsar=1,format=yuv420p[v{i}]")
        fc.append(f"[sa{i}]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,aresample=48000[a{i}]")
    fc.append("".join(f"[v{i}][a{i}]" for i in range(n))+f"concat=n={n}:v=1:a=1[vout][aout]")
    run([FF,"-y","-hide_banner","-loglevel","error","-i",RAW,"-filter_complex",";".join(fc),"-map","[vout]","-map","[aout]",
         "-c:v","libx264","-preset","veryfast","-crf","12","-pix_fmt","yuv420p","-c:a","pcm_s16le",TRIMMED],"1-maitre-v2")
else: print("maître V2 en cache")

# clips animés (04)
card_clips=[os.path.join(WORK,f"card_anim{i}.mp4") for i in (1,2,3)]+[os.path.join(WORK,"card_anim_end.mp4")]
if not all(os.path.exists(c) for c in card_clips):
    run([sys.executable, os.path.join(PROD,"scripts","04_anim_cards.py")], "0-cartes-animees")

# 2. musique V2 + sfx
def make_music(path,dur,bpm=94):
    sr=48000; n=int(dur*sr); bar=60.0/bpm*4
    prog=[([57,60,64],33),([53,57,60],29),([48,52,55],36),([55,59,62],31)]
    pad=np.zeros(n); bass=np.zeros(n); pluck=np.zeros(n); hat=np.zeros(n); rng=np.random.default_rng(11)
    for bi in range(int(math.ceil(dur/bar))+1):
        notes,root=prog[bi%4]; start=int(bi*bar*sr); seg_len=int(bar*sr*1.08); tt=np.arange(seg_len)/sr
        env=np.ones(seg_len); atk=int(0.45*sr); rel=int(0.45*sr); env[:atk]*=np.linspace(0,1,atk); env[-rel:]*=np.linspace(1,0,rel)
        seg=np.zeros(seg_len)
        for m in notes:
            f=440*2**((m-69)/12); seg+=(np.sin(2*np.pi*f*tt)+0.32*np.sin(4*np.pi*f*tt)+0.10*np.sin(6*np.pi*f*tt))/len(notes)
        bseg=np.zeros(seg_len); fb=440*2**((root+12-69)/12)
        for beat in range(4):
            bs=int(beat*bar/4*sr); bl=min(int(0.42*sr),seg_len-bs)
            if bl>0: bseg[bs:bs+bl]+=np.sin(2*np.pi*fb*tt[:bl])*np.exp(-tt[:bl]*6)*0.85
        pseg=np.zeros(seg_len); arp=[notes[0]+12,notes[1]+12,notes[2]+12,notes[1]+12]
        for step in range(8):
            ps=int(step*bar/8*sr); pl=min(int(0.55*sr),seg_len-ps)
            if pl<=0: continue
            f=440*2**((arp[step%4]-69)/12)
            pseg[ps:ps+pl]+=(np.sin(2*np.pi*f*tt[:pl])+0.25*np.sin(4*np.pi*f*tt[:pl]))*np.exp(-tt[:pl]*9)*0.30
        # motif mélodique (bars paires, 2e moitié) : montée pentatonique Am
        if bi%2==1:
            motif=[69,72,76,79,76]
            for k,m in enumerate(motif):
                ps=int((2.0+k*0.5)*bar/4*sr); pl=min(int(0.7*sr),seg_len-ps)
                if pl<=0: continue
                f=440*2**((m-69)/12)
                pseg[ps:ps+pl]+=(np.sin(2*np.pi*f*tt[:pl])+0.30*np.sin(4*np.pi*f*tt[:pl]))*np.exp(-tt[:pl]*5)*0.34
        hseg=np.zeros(seg_len)
        for beat in range(4):
            hs=int((beat+0.5)*bar/4*sr); hl=min(int(0.05*sr),seg_len-hs)
            if hl>0:
                noise=rng.standard_normal(hl); hp=np.diff(np.concatenate([[0],noise]))
                hseg[hs:hs+hl]+=hp*np.exp(-tt[:hl]*55)*0.10
        def add(dst,s):
            e=min(n,start+len(s))
            if e>start: dst[start:e]+=s[:e-start]
        add(pad,seg*env*0.42); add(bass,bseg*env); add(pluck,pseg*env); add(hat,hseg*env)
    def lowpass(x,alpha):
        y=np.empty_like(x); acc=0.0
        for i,v in enumerate(x): acc+=alpha*(v-acc); y[i]=acc
        return y
    music=lowpass(pad,0.16)*0.9+lowpass(pluck,0.30)+bass*0.38+hat
    music=np.tanh(music*1.15); fin=int(2.8*sr); music[-fin:]*=np.linspace(1,0,fin)
    music=music/(np.max(np.abs(music))+1e-9)*10**(-9/20)
    with wave.open(path,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((music*32767).astype(np.int16).tobytes())
    print("musique V2 ->",path)

def make_sfx(path,dur):
    sr=48000; n=int(dur*sr); x=np.zeros(n); rng=np.random.default_rng(3)
    bounds=[(CARDS_TRIM[0][0],1.0),(CARDS_TRIM[0][1],0.7),(CARDS_TRIM[1][0],1.0),(CARDS_TRIM[1][1],0.7),
            (CARDS_TRIM[2][0],1.0),(CARDS_TRIM[2][1],0.7),(TRIMMED_DUR,0.9)]
    for t0,gain in bounds:
        L=int(0.28*sr); s=int(t0*sr); e=min(n,s+L)
        if e<=s: continue
        tt=np.arange(e-s)/sr; env=np.sin(np.pi*np.arange(e-s)/(e-s))**2
        noise=rng.standard_normal(e-s)
        # passe-bas 1 pôle doux sur le burst
        y=np.empty_like(noise); acc=0.0
        for i,v in enumerate(noise): acc+=0.22*(v-acc); y[i]=acc
        x[s:e]+=y*env*gain*0.55
    # petite note de fin (logo) : E5 + B5, decay long, très douce
    s=int((TRIMMED_DUR+0.25)*sr); L=int(1.8*sr); e=min(n,s+L); tt=np.arange(e-s)/sr
    tone=(np.sin(2*np.pi*659.25*tt)+0.5*np.sin(2*np.pi*987.77*tt))*np.exp(-tt*2.2)*0.30
    x[s:e]+=tone
    x=x/(np.max(np.abs(x))+1e-9)*10**(-13/20)
    with wave.open(path,"wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x*32767).astype(np.int16).tobytes())
    print("sfx V2 ->",path)

MUSIC=os.path.join(WORK,"music_v2.wav"); make_music(MUSIC,FINAL_DUR+0.5)
SFX=os.path.join(WORK,"sfx_v2.wav"); make_sfx(SFX,FINAL_DUR+0.5)

# 3. assemblage vidéo V2 en deux passes (mémoire maîtrisée)
# Passe A : base (speaker + cartes animées) ; Passe B : habillage (dégradé, logo, sous-titres pop)
ASM=os.path.join(WORK,"assembled_video_v2.mp4")
BASE=os.path.join(WORK,"base_video_v2.mp4")
cues=json.load(open(os.path.join(ASSETS,"cues.json"),encoding="utf-8"))
if FORCE or not os.path.exists(ASM):
    if FORCE or not os.path.exists(BASE):
        inputs=[FF,"-y","-hide_banner","-loglevel","error","-i",TRIMMED]
        for c in card_clips: inputs+=["-i",c]
        fc=["[0:v]split=4[s0][s1][s2][s3]"]
        for i,(a,b) in enumerate(SPK_TRIM):
            fc.append(f"[s{i}]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS,fps=30,settb=AVTB,setsar=1,format=yuv420p[vspk{i}]")
        card_durs=[b-a for a,b in CARDS_TRIM]+[END_DUR]
        for ci,cd in enumerate(card_durs):
            idx=1+ci
            # zoom intégré aux clips dans 04_anim_cards.py (zoompan casse les timestamps du concat global : testé)
            if ci<3:
                fade=f"fade=t=in:st=0:d=0.22,fade=t=out:st={cd-0.22:.3f}:d=0.22"
            else:
                fade="fade=t=in:st=0:d=0.30:color=white"
            fc.append(f"[{idx}:v]trim=duration={cd:.3f},setpts=PTS-STARTPTS,fps=30,{fade},settb=AVTB,setsar=1,format=yuv420p[vcard{ci}]")
        fc.append("[vspk0][vcard0][vspk1][vcard1][vspk2][vcard2][vspk3][vcard3]concat=n=8:v=1:a=0[vout]")
        run(inputs+["-filter_complex",";".join(fc),"-map","[vout]","-t",f"{FINAL_DUR:.3f}",
                    "-c:v","libx264","-preset","veryfast","-crf","12","-pix_fmt","yuv420p","-r","30",BASE],"3a-base-v2")
    # passe B : habillage
    inputs=[FF,"-y","-hide_banner","-loglevel","error","-i",BASE]
    inputs+=["-loop","1","-framerate","30","-i",os.path.join(ASSETS,"lower_gradient.png")]  # 1
    inputs+=["-loop","1","-framerate","30","-i",os.path.join(ASSETS,"logo_mark.png")]        # 2
    for c in cues: inputs+=["-loop","1","-framerate","30","-i",os.path.join(ASSETS,c["file"])] # 3..
    fc=[f"[0:v][1:v]overlay=0:0:enable='lt(t,{TRIMMED_DUR-0.05:.2f})'[g1]"]
    card_durs=[b-a for a,b in CARDS_TRIM]+[END_DUR]
    seg_durs=[SPK_TRIM[0][1]-SPK_TRIM[0][0],card_durs[0],SPK_TRIM[1][1]-SPK_TRIM[1][0],card_durs[1],SPK_TRIM[2][1]-SPK_TRIM[2][0],card_durs[2],SPK_TRIM[3][1]-SPK_TRIM[3][0],END_DUR]
    spk_ranges=[]; pos=0.0
    for si,sd in enumerate(seg_durs):
        if si%2==0: spk_ranges.append((pos,pos+sd))
        pos+=sd
    enable_wm="+".join(f"between(t,{a:.2f},{b:.2f})" for a,b in spk_ranges)
    fc.append("[2:v]scale=140:-1,format=rgba,colorchannelmixer=aa=0.90[wm]")
    fc.append(f"[g1][wm]overlay=W-174:36:enable='{enable_wm}'[g2]")
    prev="g2"
    for ci,c in enumerate(cues):
        fs=old_to_trimmed(c["start_old"]); fe=old_to_trimmed(c["end_old"])
        pop=f"0.84+0.16*min(1,max(0,(t-{fs:.3f})/0.16))"
        fc.append(f"[{3+ci}:v]format=rgba,scale=w='iw*({pop})':h='ih*({pop})':eval=frame:flags=lanczos,"
                  f"fade=t=in:st={fs:.3f}:d=0.12:alpha=1,fade=t=out:st={max(fs,fe-0.14):.3f}:d=0.12:alpha=1,settb=AVTB[c{ci}]")
        fc.append(f"[{prev}][c{ci}]overlay=84:1580-h:enable='between(t,{fs:.3f},{fe:.3f})'[o{ci}]")
        prev=f"o{ci}"
    fc.append(f"[{prev}]format=yuv420p[vout]")
    run(inputs+["-filter_complex",";".join(fc),"-map","[vout]","-t",f"{FINAL_DUR:.3f}",
                "-c:v","libx264","-preset","medium","-crf","15","-pix_fmt","yuv420p","-r","30",ASM],"3b-habillage-v2")
else: print("assemblage V2 en cache")

# 4. audio V2
VOICE=os.path.join(WORK,"voice_v2.wav")
run([FF,"-y","-hide_banner","-loglevel","error","-i",TRIMMED,"-vn","-c:a","pcm_s16le","-ar","48000",VOICE],"4a-voix")
VCHAIN=("adeclick=w=55:o=75:a=2:t=2,afftdn=nf=-38:nr=10:tn=1,highpass=f=75,"
        "deesser=i=0.25:m=0.35:f=0.55,equalizer=f=3000:width_type=o:width=1.4:g=3,"
        "equalizer=f=6500:width_type=o:width=1.2:g=1.5,"
        "acompressor=threshold=-20dB:ratio=3:attack=8:release=140:makeup=2,"
        "aformat=sample_fmts=fltp:channel_layouts=stereo")
FDs=f"{FINAL_DUR:.3f}"
def render_mix(with_music,out_wav):
    if with_music:
        fc=(f"[0:a]{VCHAIN},apad,atrim=0:{FDs}[voice];[voice]asplit=2[vmain][vside];"
            f"[1:a]apad,atrim=0:{FDs},afade=t=in:st=0:d=1.0,afade=t=out:st={FINAL_DUR-2.8:.2f}:d=2.8,aformat=sample_fmts=fltp:channel_layouts=stereo[music];"
            f"[music][vside]sidechaincompress=threshold=0.05:ratio=2.8:attack=30:release=380:makeup=1[ducked];"
            f"[2:a]apad,atrim=0:{FDs},aformat=sample_fmts=fltp:channel_layouts=stereo[sfx];"
            f"[vmain][ducked][sfx]amix=inputs=3:duration=first:dropout_transition=0:weights=1 1.2 0.6[aout]")
        inp=[FF,"-y","-hide_banner","-loglevel","error","-i",VOICE,"-i",MUSIC,"-i",SFX]
    else:
        fc=f"[0:a]{VCHAIN},apad,atrim=0:{FDs}[aout]"; inp=[FF,"-y","-hide_banner","-loglevel","error","-i",VOICE]
    run(inp+["-filter_complex",fc,"-map","[aout]","-c:a","pcm_s16le","-ar","48000",out_wav],f"mix-v2-{'music' if with_music else 'voice'}")
def measure(wav):
    r=subprocess.run([FF,"-hide_banner","-i",wav,"-vn","-af","loudnorm=I=-14:TP=-1:LRA=7:print_format=json","-f","null","-"],capture_output=True,text=True)
    j=r.stderr[r.stderr.rindex("{"):]; return json.loads(j[:j.index("}")+1])
def finalize(with_music,out_mp4):
    mix=os.path.join(WORK,f"mix_v2_{'music' if with_music else 'voice'}.wav"); render_mix(with_music,mix)
    m=measure(mix); print("loudness mix:",m)
    ln=(f"loudnorm=I=-14:TP=-1:LRA=7:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
        if m.get("normalization_type")=="linear" else "loudnorm=I=-14:TP=-1:LRA=7")
    run([FF,"-y","-hide_banner","-loglevel","error","-i",ASM,"-i",mix,"-filter_complex",f"[1:a]{ln},alimiter=limit=0.84:level=false,aresample=48000[aout]",
         "-map","0:v","-map","[aout]","-c:v","copy","-c:a","aac","-b:a","192k","-movflags","+faststart",
         "-metadata","title=Video Pro AI - Formation V3 PROPRE","-metadata","comment=Montage V3 100% gratuit FFmpeg/Pillow - loudnorm -14 LUFS",
         "-t",FDs,out_mp4],f"final-v2-{'music' if with_music else 'voice'}")

MASTER=os.path.join(OUT,"VIDEO_PRO_AI_Formation_V3_PROPRE.mp4")
finalize(True,MASTER)
finalize(False,os.path.join(OUT,"VIDEO_PRO_AI_Formation_V3_PROPRE_voix-seule.mp4"))
LIGHT=os.path.join(OUT,"VIDEO_PRO_AI_Formation_V3_PROPRE_legere_WhatsApp.mp4")
run([FF,"-y","-hide_banner","-loglevel","error","-i",MASTER,"-c:v","libx264","-preset","fast","-b:v","2200k","-bufsize","4400k",
     "-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",LIGHT],"6-legere-v2")

# 5. miniature (même design approuvé, régénérée) + SRT
COVER_BASE=os.path.join(WORK,"cover_base_v2.jpg")
run([FF,"-y","-hide_banner","-loglevel","error","-ss","12","-i",RAW,"-frames:v","1","-vf",grade(3),COVER_BASE],"5a-cover")
from PIL import Image, ImageDraw, ImageFont
def load_font(size,weight=900,italic=False):
    p=os.path.join(PROD,"fonts","Montserrat-Italic-Variable.ttf" if italic else "Montserrat-Variable.ttf")
    f=ImageFont.truetype(p,size)
    try:
        vals=[]
        for a in f.get_variation_axes():
            nm=a["name"].decode() if isinstance(a["name"],bytes) else str(a["name"]); vals.append(weight if "Weight" in nm else a["default"])
        f.set_variation_by_axes(vals)
    except Exception: pass
    return f
cov=Image.open(COVER_BASE).convert("RGBA"); shade=Image.new("RGBA",cov.size,(0,0,0,0)); sd=ImageDraw.Draw(shade)
for y in range(cov.height):
    a=0
    if y>1080: a=int(200*(y-1080)/840)
    if y<340: a=max(a,int(170*(340-y)/340))
    sd.line([(0,y),(cov.width,y)],fill=(0,0,0,a))
cov.alpha_composite(shade); d=ImageDraw.Draw(cov)
mark=Image.open(os.path.join(ASSETS,"logo_mark.png")); mark.thumbnail((170,170)); cov.alpha_composite(mark,(64,48))
d.text((64,232),"VIDEO PRO AI",font=load_font(40,800),fill=(255,255,255,255),stroke_width=4,stroke_fill=(0,0,0,160))
d.text((64,1240),"TES VIDÉOS",font=load_font(118,900),fill=(255,255,255,255),stroke_width=8,stroke_fill=(0,0,0,255))
ft=load_font(104,900,True); tw=d.textlength("AMATEUR ?",font=ft)
d.rounded_rectangle([56,1400,72+tw+80,1568],radius=30,fill=(124,58,237,255)); d.text((96,1426),"AMATEUR ?",font=ft,fill=(255,255,255,255))
d.text((68,1600),"Transforme-les en contenu",font=load_font(48,700),fill=(255,255,255,255),stroke_width=4,stroke_fill=(0,0,0,200))
d.text((68,1662),"professionnel premium",font=load_font(48,700),fill=(255,255,255,255),stroke_width=4,stroke_fill=(0,0,0,200))
cov.convert("RGB").save(os.path.join(OUT,"miniature_VIDEO_PRO_AI_V3.jpg"),quality=92)

SENTENCES=[(0.74,3.30,"Tu veux vendre des formations à des milliers de personnes,"),(3.98,6.79,"mais tes vidéos ressemblent encore à des vidéos amateurs."),
(8.53,10.63,"Certains formateurs vendent des milliers de formations,"),(11.29,15.27,"mais ils savent aussi parfaitement mettre leur expertise en valeur à travers leur contenu."),
(16.27,19.14,"Parce qu'aujourd'hui, transmettre ton expertise ne suffit plus."),(19.62,22.87,"Il faut aussi savoir capter l'attention et inspirer confiance."),
(23.27,26.90,"Imagine transformer tes simples prises face caméra en véritable production audiovisuelle,"),
(26.90,30.97,"avec des plans cinématographiques et des illustrations captivantes."),(30.97,32.90,"C'est précisément notre spécialité chez Video Pro AI."),
(32.90,35.60,"Tu nous envoies tes vidéos brutes"),(35.60,38.41,"et nous les transformons en contenu professionnel premium."),
(38.41,41.61,"Si tu es formateur, coach ou entrepreneur et que tu veux une image vidéo"),(41.61,43.90,"à la hauteur de ton expertise,"),
(43.90,46.20,"contacte Video Pro AI dès maintenant.")]
def srt_time(t):
    t=max(0.0,t); h=int(t//3600); m=int((t%3600)//60); s=t%60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s-int(s))*1000)):03d}"
with open(os.path.join(OUT,"VIDEO_PRO_AI_Formation_V3_PROPRE.srt"),"w",encoding="utf-8") as fh:
    for i,(a,b,txt) in enumerate(SENTENCES,1): fh.write(f"{i}\n{srt_time(old_to_trimmed(a))} --> {srt_time(old_to_trimmed(b))}\n{txt}\n\n")
print("\nTERMINÉ V2:",MASTER)
