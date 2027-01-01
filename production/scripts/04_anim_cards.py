#!/usr/bin/env python3
"""Cartes animées V2 — rendu image par image (30 fps) avec Pillow.

Chaque élément texte/pilule arrive en cascade (fondu + montée + léger pop),
puis flotte subtilement (sinus). Un reflet lumineux balaie la pilule.
La carte de fin anime le logo (pop), les lignes et le CTA (pulsation douce).

Sorties (intermédiaires, dans /tmp) : card_anim1.mp4, card_anim2.mp4,
card_anim3.mp4, card_anim_end.mp4 — 1080x1920, 30 fps, mêmes durées que V1
(2,07 s / 3,40 s / 3,00 s / 3,00 s) pour ne pas toucher à la synchro voix.
"""
import os, math, random, subprocess, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROD = os.path.join(REPO, "production")
ASSETS = os.path.join(PROD, "assets")
WORK = os.environ.get("VIDEO_PRO_WORK", "/tmp/video_pro_ai_build")
FRAMES = os.path.join(WORK, "anim_frames")
os.makedirs(FRAMES, exist_ok=True)
W, H, FPS = 1080, 1920, 30

import imageio_ffmpeg
FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()

F_BLACK = os.path.join(PROD, "fonts/Montserrat-Variable.ttf")
F_BLACK_IT = os.path.join(PROD, "fonts/Montserrat-Italic-Variable.ttf")

PURPLE_DARK=(13,2,30); PURPLE_DEEP=(42,7,84); PURPLE_MID=(91,33,182)
PURPLE_BRIGHT=(124,58,237); PURPLE_LIGHT=(168,85,247)
WHITE=(255,255,255); OFFWHITE=(233,213,255)

def font(path,size,weight=800):
    f=ImageFont.truetype(path,size)
    try:
        vals=[]
        for a in f.get_variation_axes():
            nm=a["name"].decode() if isinstance(a["name"],bytes) else str(a["name"])
            vals.append(weight if "Weight" in nm else a["default"])
        f.set_variation_by_axes(vals)
    except Exception: pass
    return f

def v_gradient(w,h,top,mid,bottom):
    arr=np.zeros((h,w,3),dtype=np.uint8); half=h//2
    for y in range(h):
        if y<half:
            t=y/max(1,half); c=tuple(int(top[i]+(mid[i]-top[i])*t) for i in range(3))
        else:
            t=(y-half)/max(1,h-half); c=tuple(int(mid[i]+(bottom[i]-top[i])*t) for i in range(3))
        arr[y,:,:]=c
    return Image.fromarray(arr,"RGB")

def fit_font(draw,text,path,max_w,start,weight):
    size=start
    while size>24:
        f=font(path,size,weight)
        if draw.textlength(text,font=f)<=max_w: return f
        size-=4
    return font(path,size,weight)

def pill_img(text,fnt,pad_x=38,pad_y=16,radius=26):
    tmp=Image.new("RGBA",(10,10)); td=ImageDraw.Draw(tmp)
    tw=td.textlength(text,font=fnt); th=fnt.size
    w=int(tw+pad_x*2); h=int(th+pad_y*2)
    img=Image.new("RGBA",(w,h),(0,0,0,0))
    g=v_gradient(w,h,PURPLE_LIGHT,PURPLE_BRIGHT,(109,40,217))
    mask=Image.new("L",(w,h),0); ImageDraw.Draw(mask).rounded_rectangle([0,0,w-1,h-1],radius=radius,fill=255)
    img.paste(g,(0,0),mask)
    ImageDraw.Draw(img).text((pad_x,pad_y),text,font=fnt,fill=(255,255,255,255))
    return img

def purple_base():
    img=v_gradient(W,H,PURPLE_DEEP,PURPLE_MID,PURPLE_DARK).convert("RGBA")
    glow=Image.new("RGBA",(W,H),(0,0,0,0)); gd=ImageDraw.Draw(glow)
    gd.ellipse([W//2-520,520,W//2+520,1420],fill=(147,51,234,70))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(140)))
    rnd=random.Random(42); bokeh=Image.new("RGBA",(W,H),(0,0,0,0)); bd=ImageDraw.Draw(bokeh)
    for _ in range(14):
        x,y=rnd.randrange(-80,W+80),rnd.randrange(H); r=rnd.randrange(30,130)
        col=rnd.choice([(192,132,255),(255,255,255),(147,51,234)])
        bd.ellipse([x-r,y-r,x+r,y+r],fill=col+(rnd.randrange(10,34),))
    img.alpha_composite(bokeh.filter(ImageFilter.GaussianBlur(28)))
    return img

def top_brand(img):
    d=ImageDraw.Draw(img)
    mark=Image.open(os.path.join(ASSETS,"logo_mark.png")); mark.thumbnail((150,150))
    img.alpha_composite(mark,(64,56))
    d.text((64,64+mark.height+10),"VIDEO PRO AI",font=font(F_BLACK,34,800),fill=(255,255,255,220))

def text_layer(draw_fn):
    """draw_fn(draw) dessine sur un calque vierge pleine taille ; retourne crop."""
    layer=Image.new("RGBA",(W,H),(0,0,0,0)); draw_fn(ImageDraw.Draw(layer))
    bbox=layer.getchannel("A").getbbox()
    if bbox is None: return None
    return layer.crop(bbox), bbox[0], bbox[1]

def ease_out(x):
    x=max(0.0,min(1.0,x)); return 1-(1-x)**3

def paste_anim(base, layer_xy, t, start, phase=0.0, pop=False, base_img=None):
    layer,x0,y0=layer_xy
    if t<start: return
    p=ease_out((t-start)/0.38)
    dy=int((1-p)*44 + math.sin(max(0.0,t-start-0.38)*1.5+phase)*5*p)
    lay=layer
    if pop:
        s=0.92+0.08*p
        if abs(s-1.0)>0.001:
            nw,nh=max(1,int(layer.width*s)),max(1,int(layer.height*s))
            lay=layer.resize((nw,nh),Image.LANCZOS)
            x=x0+(layer.width-nw)//2; y=y0+(layer.height-nh)//2+dy
        else:
            x,y=x0,y0+dy
    else:
        x,y=x0,y0+dy
    if p<1.0:
        a=lay.split()[3].point(lambda v:int(v*p))
        lay=lay.copy(); lay.putalpha(a)
    # clip aux bornes
    base.alpha_composite(lay,(int(x),int(y)))

def shine_sprite():
    spr=Image.new("RGBA",(620,340),(0,0,0,0)); d=ImageDraw.Draw(spr)
    d.ellipse([0,40,620,300],fill=(255,255,255,42))
    return spr.filter(ImageFilter.GaussianBlur(45))

SHINE=shine_sprite()

def render_clip(name, dur, frame_fn, zoom=None):
    folder=os.path.join(FRAMES,name); os.makedirs(folder,exist_ok=True)
    for f in os.listdir(folder): os.remove(os.path.join(folder,f))
    nfr=int(round(dur*FPS))
    for i in range(nfr):
        t=i/FPS
        img=frame_fn(t)
        if zoom:  # zoom doux intégré (crop centré + resize) — remplace zoompan (cassé sur flux vidéo)
            z=zoom[0]+(zoom[1]-zoom[0])*(i/max(1,nfr-1))
            cw=int(W/z); ch=int(H/z); cw-=cw%2; ch-=ch%2
            x0=(W-cw)//2; y0=(H-ch)//2
            img=img.crop((x0,y0,x0+cw,y0+ch)).resize((W,H),Image.LANCZOS)
        img.convert("RGB").save(os.path.join(folder,f"f_{i:04d}.png"))
    out=os.path.join(WORK,f"{name}.mp4")
    subprocess.run([FF,"-y","-hide_banner","-loglevel","error","-framerate",str(FPS),
                    "-i",os.path.join(folder,"f_%04d.png"),
                    "-c:v","libx264","-preset","veryfast","-crf","12","-pix_fmt","yuv420p","-r",str(FPS),out],check=True)
    print("clip:",out, f"({nfr} frames)")
    return out

# ------------------------------------------------------------ fabrique de layers
def layer_small(text,y,size=46,weight=700,color=OFFWHITE):
    def fn(d): d.text((84,y),text,font=font(F_BLACK,size,weight),fill=color,stroke_width=2,stroke_fill=(0,0,0,90))
    return text_layer(fn)
def layer_big(text,y,path=F_BLACK,max_w=880,start=118,weight=900):
    tmp=Image.new("RGBA",(10,10)); td=ImageDraw.Draw(tmp)
    f=fit_font(td,text,path,max_w,start,weight)
    def fn(d): d.text((84,y),text,font=f,fill=WHITE)
    return text_layer(fn)
def layer_pill(text,y,x=84,start=96):
    tmp=Image.new("RGBA",(10,10)); td=ImageDraw.Draw(tmp)
    f=fit_font(td,text,F_BLACK_IT,860,start,900)
    p=pill_img(text,f)
    layer=Image.new("RGBA",(W,H),(0,0,0,0)); layer.alpha_composite(p,(x,y))
    bbox=layer.getchannel("A").getbbox()
    return layer.crop(bbox), bbox[0], bbox[1]
def layer_sub(text,y):
    def fn(d): d.text((88,y),text,font=font(F_BLACK_IT,52,600),fill=OFFWHITE)
    return text_layer(fn)
def layer_chip(text,y):
    tmp=Image.new("RGBA",(10,10)); td=ImageDraw.Draw(tmp); fc=font(F_BLACK,50,700)
    tw=td.textlength(text,font=fc)
    def fn(d):
        d.rounded_rectangle([84,y,84+tw+76,y+96],radius=48,outline=(255,255,255,230),width=4,fill=(20,4,44,150))
        d.text((84+38,y+20),text,font=fc,fill=WHITE)
    return text_layer(fn)

# marques des positions verticales (identiques aux PNG statiques V1)
CARDS=[
    (2.07, [layer_small("ILS SAVENT AUSSI PARFAITEMENT",650),
            layer_big("METTRE LEUR",728,start=118), layer_big("EXPERTISE",866,start=126),
            layer_pill("EN VALEUR",1040), layer_sub("à travers leur contenu",1230)]),
    (3.40, [layer_small("en véritable",650),
            layer_big("PRODUCTION",728,start=122), layer_pill("AUDIOVISUELLE",886,start=96),
            layer_chip("Plans cinématographiques",1090), layer_chip("Illustrations captivantes",1218)]),
    (3.00, [layer_small("Tu nous envoies tes vidéos brutes,",610),
            layer_small("nous les transformons en",692),
            layer_big("CONTENU",786,start=124), layer_big("PROFESSIONNEL",940,start=104),
            layer_pill("PREMIUM",1096,start=104)]),
]
# positions y approximatives recalées ci-dessous par construction séquentielle :
# (les layers ci-dessus sont dessinées aux y indiqués ; on les garde tels quels)

def make_card_frame_fn(base_layers, dur):
    base=purple_base(); top_brand(base)
    layers=[l for l in base_layers if l]
    def frame_fn(t):
        img=base.copy()
        # reflet qui balaie la zone texte une fois
        sx=int(-500 + (t/max(dur,0.01))*(W+500))
        img.alpha_composite(SHINE,(sx-200,780))
        for i,lay in enumerate(layers):
            paste_anim(img,lay,t,start=0.08+i*0.14,phase=i*1.3,pop=(i==len(layers)-1))
        return img
    return frame_fn

# ------------------------------------------------------------ carte de fin animée
def make_end_frame_fn():
    white=Image.new("RGBA",(W,H),(255,255,255,255))
    logo=Image.open(os.path.join(ASSETS,"logo_full_white.jpg")).convert("RGBA")
    logo.thumbnail((660,660))
    tmp=Image.new("RGBA",(10,10)); td=ImageDraw.Draw(tmp)
    def txt_layer(text,y,size,weight,color,italic=False):
        f=font(F_BLACK_IT if italic else F_BLACK,size,weight)
        tw=td.textlength(text,font=f); x=(W-int(tw))//2
        def fn(d): d.text((x,y),text,font=f,fill=color)
        return text_layer(fn)
    l1=txt_layer("Transforme tes vidéos brutes en contenu",1075,46,600,(40,40,46))
    l2=txt_layer("professionnel premium, dès aujourd'hui.",1141,46,600,(40,40,46))
    cta_f,_ = None,None
    f=fit_font(td,"CONTACTE VIDEO PRO AI",F_BLACK_IT,760,62,900)
    p=pill_img("CONTACTE VIDEO PRO AI",f,pad_x=46,pad_y=24,radius=40)
    cta_layer=Image.new("RGBA",(W,H),(0,0,0,0)); cta_layer.alpha_composite(p,((W-p.width)//2,1330))
    bb=cta_layer.getchannel("A").getbbox(); cta=(cta_layer.crop(bb),bb[0],bb[1])
    l4=txt_layer("Formateurs  •  Coachs  •  Entrepreneurs",1540,40,700,(110,110,120))
    def frame_fn(t):
        img=white.copy()
        # logo : pop d'échelle + fondu
        p=ease_out(t/0.45); s=0.90+0.10*p
        nw,nh=int(logo.width*s),int(logo.height*s)
        lg=logo.resize((nw,nh),Image.LANCZOS)
        if p<1:
            a=lg.split()[3].point(lambda v:int(v*p)); lg=lg.copy(); lg.putalpha(a)
        cx,cy=W//2,400+logo.height//2
        img.alpha_composite(lg,(cx-nw//2,cy-nh//2))
        paste_anim(img,l1,t,0.40); paste_anim(img,l2,t,0.52)
        # CTA : arrive à 0.7s puis pulsation douce
        if t>=0.70:
            lay,x0,y0=cta
            p2=ease_out((t-0.70)/0.35)
            pulse=1.0+0.018*math.sin((t-1.05)*2.4)*ease_out((t-1.05)/0.4) if t>1.05 else 1.0
            s=pulse*(0.94+0.06*p2)
            nw,nh=int(lay.width*s),int(lay.height*s)
            lgs=lay.resize((nw,nh),Image.LANCZOS)
            if p2<1:
                a=lgs.split()[3].point(lambda v:int(v*p2)); lgs=lgs.copy(); lgs.putalpha(a)
            ccx,ccy=x0+lay.width//2,y0+lay.height//2
            img.alpha_composite(lgs,(ccx-nw//2,ccy-nh//2))
        paste_anim(img,l4,t,0.95)
        return img
    return frame_fn

if __name__=="__main__":
    outs=[]
    for i,(dur,layers) in enumerate(CARDS,1):
        outs.append(render_clip(f"card_anim{i}",dur,make_card_frame_fn(layers,dur),zoom=(1.0,1.035)))
    outs.append(render_clip("card_anim_end",3.0,make_end_frame_fn(),zoom=(1.03,1.0)))
    # planche-contact : frames milieu de chaque carte
    prev=Image.new("RGB",(W,H),(0,0,0))
    for i,(dur,layers) in enumerate(CARDS,1):
        folder=os.path.join(FRAMES,f"card_anim{i}")
        files=sorted(os.listdir(folder)); mid=Image.open(os.path.join(folder,files[len(files)//2]))
        prev.paste(mid.resize((540,960)),((i-1)*270 if i<3 else 0,960 if i==3 else 0))
    folder=os.path.join(FRAMES,"card_anim_end"); files=sorted(os.listdir(folder))
    prev.paste(Image.open(os.path.join(folder,files[len(files)//2])).resize((540,960)),(540,960))
    # recadrer proprement en 2x2 de 540x960
    sheet=Image.new("RGB",(1080,1920),(0,0,0))
    positions=[(0,0),(540,0),(0,960),(540,960)]
    srcs=[]
    for name in ["card_anim1","card_anim2","card_anim3","card_anim_end"]:
        folder=os.path.join(FRAMES,name); files=sorted(os.listdir(folder))
        srcs.append(Image.open(os.path.join(folder,files[len(files)//2])).resize((540,960)))
    for (x,y),im in zip(positions,srcs): sheet.paste(im,(x,y))
    sheet.save(os.path.join(WORK,"anim_cards_preview.jpg"),quality=88)
    print("aperçu:",os.path.join(WORK,"anim_cards_preview.jpg"))
    print("OK",outs)
