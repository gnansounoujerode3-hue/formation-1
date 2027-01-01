#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
06_declinations_v2.py — Déclinaisons V2 « Ultime » (gratuites, ffmpeg/Pillow)

Entrées : production/output/VIDEO_PRO_AI_Formation_V3_PROPRE.mp4 (master -14 LUFS)
          /tmp/video_pro_ai_build/assembled_video_v2.mp4 (vidéo seule, passe B)
Sorties (production/output/) :
  - VIDEO_PRO_AI_Formation_V3_PROPRE_16x9.mp4              (YouTube/TV paysage, fond flouté)
  - VIDEO_PRO_AI_Formation_V3_PROPRE_-23LUFS_diffusion.mp4 (EBU R128, vidéo copiée)
  - VIDEO_PRO_AI_Formation_V3_PROPRE.ass / .vtt            (sous-titres depuis le SRT)
  - miniature_VIDEO_PRO_AI_V3_B.jpg / _C.jpg               (tests A/B/C avec la miniature d'origine)
"""
import json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(os.path.dirname(ROOT), "Vidéo sans titre (11).mp4")
OUT = os.path.join(ROOT, "output")
WORK = "/tmp/video_pro_ai_build_v3"
MASTER = os.path.join(OUT, "VIDEO_PRO_AI_Formation_V3_PROPRE.mp4")
ASM = os.path.join(WORK, "assembled_video_v2.mp4")
SRT = os.path.join(OUT, "VIDEO_PRO_AI_Formation_V3_PROPRE.srt")
F_BLACK = os.path.join(ROOT, "fonts", "Montserrat-Variable.ttf")
F_BLACK_IT = os.path.join(ROOT, "fonts", "Montserrat-Italic-Variable.ttf")
WORK2 = "/tmp/v3_declinaisons"; os.makedirs(WORK2, exist_ok=True)

try:
    import imageio_ffmpeg
    FF = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FF = "/tmp/tools/ffmpeg"

def run(cmd, tag):
    print(f"\n==== {tag} ====", flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:]); sys.exit(f"ÉCHEC {tag} ({r.returncode})")
    return r

# ---------------------------------------------------------------- 1. 16:9
O169 = os.path.join(OUT, "VIDEO_PRO_AI_Formation_V3_PROPRE_16x9.mp4")
if not os.path.exists(O169):
    vf = ("[0:v]split=2[bg][fg];"
          "[bg]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,gblur=sigma=18,eq=brightness=-0.25:saturation=1.2[bg2];"
          "[fg]scale=-2:1080[fg2];[bg2][fg2]overlay=(W-w)/2:0,setsar=1,format=yuv420p[vout]")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", ASM, "-i", MASTER,
         "-filter_complex", vf, "-map", "[vout]", "-map", "1:a",
         "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p",
         "-c:a", "copy", "-movflags", "+faststart", O169], "1-16x9")
else:
    print("16x9 en cache")

# ---------------------------------------------------------------- 2. -23 LUFS diffusion (2 passes mesurées, linéaire)
O23 = os.path.join(OUT, "VIDEO_PRO_AI_Formation_V3_PROPRE_-23LUFS_diffusion.mp4")
if not os.path.exists(O23):
    r = run([FF, "-hide_banner", "-i", MASTER, "-vn", "-af",
             "loudnorm=I=-23:TP=-1:LRA=11:print_format=json", "-f", "null", "-"], "2a-mesure")
    m = json.loads(r.stderr[r.stderr.index("{"):r.stderr.index("}") + 1])
    print("mesuré:", m)
    flt = (f"loudnorm=I=-23:TP=-1:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
           f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", MASTER,
         "-map", "0:v", "-map", "0:a", "-c:v", "copy", "-af", flt,
         "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", O23], "2b-diffusion23")
else:
    print("-23 LUFS en cache")

# ---------------------------------------------------------------- 3. ASS + VTT depuis le SRT
def parse_srt(path):
    txt = open(path, encoding="utf-8").read().strip()
    cues = []
    for block in re.split(r"\n\s*\n", txt):
        lines = block.splitlines()
        if len(lines) < 2: continue
        mo = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", lines[1])
        if not mo: continue
        g = list(map(int, mo.groups()))
        start = g[0]*3600 + g[1]*60 + g[2] + g[3]/1000.0
        end = g[4]*3600 + g[5]*60 + g[6] + g[7]/1000.0
        cues.append((start, end, " ".join(lines[2:])))
    return cues

def ass_ts(s):
    h = int(s//3600); m = int(s%3600//60); sec = s%60
    return f"{h}:{m:02d}:{sec:05.2f}"

def vtt_ts(s):
    h = int(s//3600); m = int(s%3600//60); sec = s%60
    return f"{h:02d}:{m:02d}:{sec:09.6f}".rstrip("0").rstrip(".") if False else f"{h:02d}:{m:02d}:{sec:06.3f}"

cues = parse_srt(SRT)
ass_head = """[Script Info]
Title: Video Pro AI - Formation V2
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Montserrat,54,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,3,1,2,60,60,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open(os.path.join(OUT, "VIDEO_PRO_AI_Formation_V3_PROPRE.ass"), "w", encoding="utf-8") as f:
    f.write(ass_head)
    for a, b, t in cues:
        f.write(f"Dialogue: 0,{ass_ts(a)},{ass_ts(b)},Default,,0,0,0,,{t.replace(',', chr(0x2C))}\\N".replace("\\N", "\\N") + "\n" if False else
                f"Dialogue: 0,{ass_ts(a)},{ass_ts(b)},Default,,0,0,0,,{t}\n")
with open(os.path.join(OUT, "VIDEO_PRO_AI_Formation_V3_PROPRE.vtt"), "w", encoding="utf-8") as f:
    f.write("WEBVTT - Video Pro AI Formation V2\n\n")
    for i, (a, b, t) in enumerate(cues, 1):
        f.write(f"{i}\n{vtt_ts(a)} --> {vtt_ts(b)}\n{t}\n\n")
print(f"sous-titres: {len(cues)} cues -> ASS + VTT")

# ---------------------------------------------------------------- 4. Miniatures B et C
from PIL import Image, ImageDraw, ImageFont, ImageFilter

def font(path, size, weight=900):
    f = ImageFont.truetype(path, size)
    try: f.set_variation_by_axes([weight])
    except Exception: pass
    return f

def fit(draw, text, path, max_w, start, weight=900):
    s = start
    while s > 10 and draw.textlength(text, font=font(path, s, weight)) > max_w: s -= 2
    return font(path, s, weight)

def pill(text, fnt, pad_x=38, pad_y=16, radius=26, italic=False):
    tmp = Image.new("RGBA", (10, 10)); d = ImageDraw.Draw(tmp)
    w = int(d.textlength(text, font=fnt)) + pad_x*2
    asc, desc = fnt.getmetrics()
    img = Image.new("RGBA", (w, asc+desc+pad_y*2), (0, 0, 0, 0))
    dd = ImageDraw.Draw(img)
    dd.rounded_rectangle([0, 0, img.width-1, img.height-1], radius, fill=(124, 58, 237, 255))
    dd.text((pad_x, pad_y), text, font=fnt, fill=(255, 255, 255, 255))
    return img

def header(img):
    mark = Image.open(os.path.join(ROOT, "assets", "logo_mark.png")).convert("RGBA")
    mark = mark.resize((150, int(150*mark.height/mark.width)), Image.LANCZOS)
    img.alpha_composite(mark, (56, 48))
    d = ImageDraw.Draw(img)
    d.text((60, 48+mark.height+14), "VIDEO PRO AI", font=font(F_BLACK, 44, 800), fill=(255, 255, 255, 255),
           stroke_width=2, stroke_fill=(0, 0, 0, 120))
    return img

def sub_text(img, text, y):
    d = ImageDraw.Draw(img)
    f = fit(d, text, F_BLACK, 940, 54, 700)
    d.text((60, y), text, font=f, fill=(255, 255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0, 110))
    return img

GRADE = ("hqdn3d=2:1.5:3:3,eq=contrast=1.07:saturation=1.12:brightness=-0.006,"
         "colorbalance=rs=0.03:gs=0.0:bs=0.02:rm=0.04:gm=0.01:bm=-0.01:rh=0.03:gh=0.01:bh=-0.015,"
         "unsharp=5:5:0.7:3:3:0.7,vignette=angle=PI/5")

# variante B : frame 17.8s (plan serré punch-in)
base_b = os.path.join(WORK2, "base_b.jpg")
run([FF, "-y", "-hide_banner", "-loglevel", "error", "-ss", "17.8", "-i", RAW,
     "-frames:v", "1", "-vf", GRADE, base_b], "4a-frame-B")
img = Image.open(base_b).convert("RGBA")
W, H = img.size
grad = Image.new("L", (1, H))
for y in range(H): grad.putpixel((0, y), int(200*max(0.0, (y-H*0.62)/(H*0.38))))
img.alpha_composite(Image.merge("RGBA", (Image.new("L", (W, H), 0), Image.new("L", (W, H), 0),
                                        Image.new("L", (W, H), 0), grad.resize((W, H)))), (0, 0))
d = ImageDraw.Draw(img)
f1 = fit(d, "VENDS DES MILLIERS", F_BLACK, 960, 118)
d.text((56, 1140), "VENDS DES MILLIERS", font=f1, fill=(255, 255, 255, 255), stroke_width=5, stroke_fill=(0, 0, 0, 130))
p = pill("DE FORMATIONS", font(F_BLACK_IT, 92, 900))
img.alpha_composite(p, (56, 1140+f1.size+36))
img = header(img)
img = sub_text(img, "avec des vidéos 100 % premium", 1140+f1.size+36+p.height+36)
img.convert("RGB").save(os.path.join(OUT, "miniature_VIDEO_PRO_AI_V3_B.jpg"), quality=90)
print("miniature B OK")

# variante C : fond violet studio, texte choc
img = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
px = img.load()
for y in range(1920):
    t = y/1919
    c = (int(58-32*t), int(22-16*t), int(140-78*t), 255)
    for x in range(0, 1080, 8):
        for xx in range(x, min(x+8, 1080)): px[xx, y] = c
bokeh = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0)); bd = ImageDraw.Draw(bokeh)
for (cx, cy, r) in [(240, 300, 150), (820, 520, 200), (420, 760, 110), (900, 220, 90), (140, 1080, 170)]:
    bd.ellipse([cx-r, cy-r, cx+r, cy+r], fill=(190, 150, 255, 46))
img.alpha_composite(bokeh.filter(ImageFilter.GaussianBlur(50)))
d = ImageDraw.Draw(img)
y = 780
lines = [("TES VIDÉOS", 128, (255, 255, 255, 255)), ("BRUTES", 128, (255, 255, 255, 255))]
for txt, sz, col in lines:
    f = fit(d, txt, F_BLACK, 960, sz)
    d.text((56, y), txt, font=f, fill=col, stroke_width=4, stroke_fill=(0, 0, 0, 60)); y += f.size + 18
pf = fit(d, "DEVIENNENT PREMIUM", F_BLACK_IT, 900, 84, 900)
p = pill("DEVIENNENT PREMIUM", pf)
img.alpha_composite(p, (56, y+8)); y += p.height + 44
img = header(img)
img = sub_text(img, "Video Pro AI s'occupe de tout", y)
img.convert("RGB").save(os.path.join(OUT, "miniature_VIDEO_PRO_AI_V3_C.jpg"), quality=90)
print("miniature C OK")
print("\nTERMINÉ déclinaisons V2")
