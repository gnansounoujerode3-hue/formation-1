#!/usr/bin/env python3
"""Génère les assets visuels (gratuits, locaux) :
- logo détouré (fond blanc -> transparent)
- dégradé bas de cadre pour la lisibilité des sous-titres sur chemise blanche
- 3 cartes plein écran violettes (style référence) + carte de fin avec logo + CTA
- sous-titres cinétiques PNG (mot-clé en pilule violette, comme la référence)

Polices : Montserrat variable (Google Fonts, OFL) - voir production/fonts/
"""
import os, json, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # production/
REPO = os.path.dirname(ROOT)
ASSETS = os.path.join(ROOT, "assets")
CAPDIR = os.path.join(ASSETS, "captions")
os.makedirs(CAPDIR, exist_ok=True)
W, H = 1080, 1920

F_BLACK = os.path.join(ROOT, "fonts/Montserrat-Variable.ttf")
F_BLACK_IT = os.path.join(ROOT, "fonts/Montserrat-Italic-Variable.ttf")

def font(path, size, weight=800):
    f = ImageFont.truetype(path, size)
    try:
        axes = f.get_variation_axes()
        # axe Weight : on force le poids demandé
        vals = []
        for a in axes:
            name = a["name"].decode() if isinstance(a["name"], bytes) else str(a["name"])
            vals.append(weight if "Weight" in name else a["default"])
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f

PURPLE_DARK = (13, 2, 30)
PURPLE_DEEP = (42, 7, 84)
PURPLE_MID = (91, 33, 182)
PURPLE_BRIGHT = (124, 58, 237)
PURPLE_LIGHT = (168, 85, 247)
WHITE = (255, 255, 255)
OFFWHITE = (233, 213, 255)

# ---------------------------------------------------------------- logo
# Le PNG source est un RGBA à fond transparent (le "blanc" de l'aperçu vient
# du fond de la visionneuse). On garde donc l'alpha d'origine pour les
# versions transparentes, et on aplatit sur blanc uniquement pour mesurer
# les boîtes + produire la version pour la carte de fin blanche.
logo_path = os.path.join(REPO, "LOGO (2).png")
logo_rgba = Image.open(logo_path).convert("RGBA")
flat_white = Image.new("RGBA", logo_rgba.size, (255, 255, 255, 255))
flat_white.alpha_composite(logo_rgba)
logo = flat_white.convert("RGB")
arr = np.array(logo).astype(int)
mask_content = (arr.min(axis=2) < 200)
ys, xs = np.where(mask_content)
bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
print("logo content bbox:", bbox)

# marque violette du haut uniquement (première plage de lignes violettes :
# le "play" ; la seconde plage est la pilule PRO du texte)
R, G, B = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
mask_purple = (B > R + 15) & (B > 90) & (B > G + 20)
purple_rows = np.where(mask_purple.sum(axis=1) > 5)[0]
# première plage contiguë
first_end = purple_rows[0]
for r in purple_rows:
    if r - first_end > 1:
        break
    first_end = r
mask_mark = mask_purple.copy()
mask_mark[first_end + 1:, :] = False
ys, xs = np.where(mask_mark)
pbbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max()))
print("logo purple mark bbox:", pbbox)

# marque seule (le "play" violet), alpha d'origine conservée
mark_rgba = logo_rgba.crop(pbbox)
mark_rgba = mark_rgba.crop(mark_rgba.getchannel("A").getbbox())
mark_rgba.save(os.path.join(ASSETS, "logo_mark.png"))
print("logo_mark:", mark_rgba.size)

# logo complet détouré (alpha d'origine)
full_rgba = logo_rgba.crop((bbox[0], bbox[1], bbox[2] + 1, bbox[3] + 1))
full_rgba.save(os.path.join(ASSETS, "logo_full_transparent.png"))
print("logo_full:", full_rgba.size)

# crop "sur blanc" pour la carte de fin
logo_white_crop = logo.crop((bbox[0], bbox[1], bbox[2] + 1, bbox[3] + 1))
logo_white_crop.save(os.path.join(ASSETS, "logo_full_white.jpg"), quality=95)

# ------------------------------------------------------------- dégradé bas
grad = Image.new("L", (1, H))
for y in range(H):
    if y < 1020:
        v = 0
    elif y < 1450:
        v = int(118 * (y - 1020) / 430)
    else:
        v = 118
    grad.putpixel((0, y), v)
grad = grad.resize((W, H))
black = Image.new("RGBA", (W, H), (0, 0, 0, 255))
black.putalpha(grad)
black.save(os.path.join(ASSETS, "lower_gradient.png"))

# ------------------------------------------------------------- helpers dessin
def v_gradient(w, h, top, mid, bottom):
    img = Image.new("RGB", (w, h))
    px = img.load()
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    half = h // 2
    for y in range(h):
        if y < half:
            t = y / max(1, half)
            c = tuple(int(top[i] + (mid[i] - top[i]) * t) for i in range(3))
        else:
            t = (y - half) / max(1, h - half)
            c = tuple(int(mid[i] + (bottom[i] - top[i]) * t) for i in range(3))
        arr[y, :, :] = c
    return Image.fromarray(arr, "RGB")

def fit_font(draw, text, path, max_w, start_size, weight):
    size = start_size
    while size > 24:
        f = font(path, size, weight)
        if draw.textlength(text, font=f) <= max_w:
            return f, size
        size -= 4
    return font(path, size, weight), size

def pill(draw, xy, text, fnt, pad_x=38, pad_y=16, radius=26):
    x, y = xy
    tw = draw.textlength(text, font=fnt)
    th = fnt.size
    box = [x, y, x + tw + pad_x * 2, y + th + pad_y * 2]
    # dégradé vertical violet dans la pilule (masque)
    pill_img = Image.new("RGBA", (int(box[2] - box[0]), int(box[3] - box[1])), (0, 0, 0, 0))
    g = v_gradient(pill_img.width, pill_img.height, PURPLE_LIGHT, PURPLE_BRIGHT, (109, 40, 217))
    mask = Image.new("L", pill_img.size, 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, pill_img.width - 1, pill_img.height - 1], radius=radius, fill=255)
    pill_img.paste(g, (0, 0), mask)
    pd = ImageDraw.Draw(pill_img)
    pd.text((pad_x, pad_y), text, font=fnt, fill=(255, 255, 255, 255))
    return pill_img, (int(box[0]), int(box[1]))

def draw_purple_base(w=W, h=H):
    img = v_gradient(w, h, PURPLE_DEEP, PURPLE_MID, PURPLE_DARK).convert("RGBA")
    # halo central
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([w//2 - 520, 520, w//2 + 520, 1420], fill=(147, 51, 234, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(140))
    img.alpha_composite(glow)
    # bokeh doux (cercles flous violets/blancs, très discrets)
    rnd = random.Random(42)
    bokeh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bokeh)
    for _ in range(14):
        x, y = rnd.randrange(-80, w + 80), rnd.randrange(h)
        r = rnd.randrange(30, 130)
        col = rnd.choice([(192, 132, 255), (255, 255, 255), (147, 51, 234)])
        bd.ellipse([x - r, y - r, x + r, y + r], fill=col + (rnd.randrange(10, 34),))
    bokeh = bokeh.filter(ImageFilter.GaussianBlur(28))
    img.alpha_composite(bokeh)
    return img

def top_brand(img):
    d = ImageDraw.Draw(img)
    mark = Image.open(os.path.join(ASSETS, "logo_mark.png"))
    mark.thumbnail((150, 150))
    img.alpha_composite(mark, (64, 56))
    d.text((64, 64 + mark.height + 10), "VIDEO PRO AI", font=font(F_BLACK, 34, 800), fill=(255, 255, 255, 220))

def card_base_lines(img, small_text, y, small_size=46):
    d = ImageDraw.Draw(img)
    f = font(F_BLACK, small_size, 700)
    d.text((84, y), small_text, font=f, fill=OFFWHITE,
           stroke_width=2, stroke_fill=(0, 0, 0, 90))
    return y + int(small_size * 1.55)

# ------------------------------------------------------------- CARTE 1
img = draw_purple_base(); top_brand(img); d = ImageDraw.Draw(img)
y = card_base_lines(img, "ILS SAVENT AUSSI PARFAITEMENT", 650)
d = ImageDraw.Draw(img)
f, _ = fit_font(d, "METTRE LEUR", F_BLACK, 880, 118, 900)
d.text((84, y), "METTRE LEUR", font=f, fill=WHITE); y += int(f.size * 1.08)
f, _ = fit_font(d, "EXPERTISE", F_BLACK, 880, 126, 900)
d.text((84, y), "EXPERTISE", font=f, fill=WHITE); y += int(f.size * 1.08) + 26
fp = font(F_BLACK_IT, 96, 900)
# ajuster pour tenir
while d.textlength("EN VALEUR", font=fp) > 800:
    fp = font(F_BLACK_IT, fp.size - 6, 900)
pill_img, pos = pill(d, (84, y), "EN VALEUR", fp)
img.alpha_composite(pill_img, pos)
y = pos[1] + pill_img.height + 44
d = ImageDraw.Draw(img)
d.text((88, y), "à travers leur contenu", font=font(F_BLACK_IT, 52, 600), fill=OFFWHITE)
img.convert("RGB").save(os.path.join(ASSETS, "card1_expertise.png"))

# ------------------------------------------------------------- CARTE 2
img = draw_purple_base(); top_brand(img); d = ImageDraw.Draw(img)
y = card_base_lines(img, "en véritable", 650)
f, _ = fit_font(d, "PRODUCTION", F_BLACK, 880, 122, 900)
d.text((84, y), "PRODUCTION", font=f, fill=WHITE); y += int(f.size * 1.08) + 24
fp, _ = fit_font(d, "AUDIOVISUELLE", F_BLACK_IT, 860, 96, 900)
pill_img, pos = pill(d, (84, y), "AUDIOVISUELLE", fp)
img.alpha_composite(pill_img, pos)
y = pos[1] + pill_img.height + 90
d = ImageDraw.Draw(img)
# deux puces outline
for label in ["Plans cinématographiques", "Illustrations captivantes"]:
    fc = font(F_BLACK, 50, 700)
    tw = d.textlength(label, font=fc)
    box = [84, y, 84 + tw + 76, y + 96]
    d.rounded_rectangle(box, radius=48, outline=(255, 255, 255, 230), width=4,
                        fill=(20, 4, 44, 150))
    d.text((84 + 38, y + 20), label, font=fc, fill=WHITE)
    y += 128
img.convert("RGB").save(os.path.join(ASSETS, "card2_production.png"))

# ------------------------------------------------------------- CARTE 3
img = draw_purple_base(); top_brand(img); d = ImageDraw.Draw(img)
y = card_base_lines(img, "Tu nous envoies tes vidéos brutes,", 610)
y = card_base_lines(img, "nous les transformons en", y)
f, _ = fit_font(d, "CONTENU", F_BLACK, 880, 130, 900)
d.text((84, y), "CONTENU", font=f, fill=WHITE); y += int(f.size * 1.08) + 20
f2, _ = fit_font(d, "PROFESSIONNEL", F_BLACK, 880, 108, 900)
d.text((84, y), "PROFESSIONNEL", font=f2, fill=WHITE); y += int(f2.size * 1.08) + 28
fp, _ = fit_font(d, "PREMIUM", F_BLACK_IT, 700, 104, 900)
pill_img, pos = pill(d, (84, y), "PREMIUM", fp)
img.alpha_composite(pill_img, pos)
img.convert("RGB").save(os.path.join(ASSETS, "card3_premium.png"))

# ------------------------------------------------------------- CARTE DE FIN (blanche, logo + CTA)
img = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(img)
logo_w = Image.open(os.path.join(ASSETS, "logo_full_white.jpg"))
logo_w.thumbnail((660, 660))
img.paste(logo_w, ((W - logo_w.width) // 2, 400))
y = 400 + logo_w.height + 70
txt = "Transforme tes vidéos brutes en contenu"
fw = d.textlength(txt, font=font(F_BLACK, 46, 600))
d.text(((W - fw)//2, y), txt, font=font(F_BLACK, 46, 600), fill=(40, 40, 46))
y += 66
txt2 = "professionnel premium, dès aujourd'hui."
fw = d.textlength(txt2, font=font(F_BLACK, 46, 600))
d.text(((W - fw)//2, y), txt2, font=font(F_BLACK, 46, 600), fill=(40, 40, 46))
y += 120
# CTA pilule violette centrée
cta = "CONTACTE VIDEO PRO AI"
fc, _ = fit_font(d, cta, F_BLACK_IT, 760, 62, 900)
pill_img, _ = pill(d, (0, 0), cta, fc, pad_x=46, pad_y=24, radius=40)
img.paste(pill_img, ((W - pill_img.width)//2, y), pill_img)
y += pill_img.height + 56
txt3 = "Formateurs  •  Coachs  •  Entrepreneurs"
fw = d.textlength(txt3, font=font(F_BLACK, 40, 700))
d.text(((W - fw)//2, y), txt3, font=font(F_BLACK, 40, 700), fill=(110, 110, 120))
img.save(os.path.join(ASSETS, "card_end.png"))

# ------------------------------------------------------------- SOUS-TITRES CINÉTIQUES
# Chaque cue : (t_start_old, t_end_old, [lignes]) ligne = ("small"|"big"|"pill", texte)
CUES = [
    (0.74, 2.28, [("small", "Tu veux vendre des"), ("big", "FORMATIONS")]),
    (2.28, 3.30, [("small", "à des milliers de"), ("big", "PERSONNES")]),
    (3.98, 5.15, [("small", "mais tes vidéos ressemblent"), ("big", "ENCORE À DES")]),
    (5.15, 6.79, [("small", "des vidéos"), ("pill", "AMATEURS")]),
    (8.53, 10.63, [("small", "Certains formateurs vendent"), ("pill", "DES MILLIERS DE FORMATIONS")]),
    (11.29, 13.20, [("small", "mais ils savent aussi"), ("big", "PARFAITEMENT")]),
    # 13.20-15.27 : carte 1 (pas de sous-titre par-dessus)
    (16.27, 17.00, [("mid", "Parce qu'aujourd'hui,")]),
    (17.32, 18.35, [("small", "transmettre ton"), ("big", "EXPERTISE")]),
    (18.35, 19.14, [("pill", "NE SUFFIT PLUS")]),
    (19.62, 21.72, [("small", "Il faut aussi savoir"), ("pill", "CAPTER L'ATTENTION")]),  # fin alignée sur l'onset réel "et inspirer..." (silence brut 21.55->21.72, mesuré)
    (21.72, 22.87, [("small", "et inspirer"), ("big", "CONFIANCE")]),
    (23.27, 25.50, [("small", "Imagine transformer tes"), ("big", "SIMPLES PRISES")]),
    # 25.50-28.90 : carte 2
    (28.90, 30.97, [("small", "et des illustrations"), ("big", "CAPTIVANTES")]),
    (30.97, 32.90, [("small", "C'est précisément notre"), ("big", "SPÉCIALITÉ")]),
    (32.90, 34.20, [("pill", "VIDEO PRO AI")]),
    # 34.20-37.20 : carte 3
    (37.20, 38.41, [("small", "contenu professionnel"), ("pill", "PREMIUM")]),
    (38.41, 39.35, [("small", "Si tu es"), ("big", "FORMATEUR")]),
    (39.35, 40.20, [("small", "coach ou"), ("big", "ENTREPRENEUR")]),
    (40.20, 41.61, [("small", "et que tu veux une"), ("big", "IMAGE VIDÉO")]),
    (41.61, 43.90, [("small", "à la hauteur de ton"), ("big", "EXPERTISE")]),
    (43.90, 44.90, [("small", "contacte"), ("pill", "VIDEO PRO AI")]),
    (44.90, 46.20, [("big", "DÈS MAINTENANT")]),
]

def render_cue(idx, lines):
    # mesurer avec un dessin temporaire
    tmp = Image.new("RGBA", (1200, 600), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    specs = []
    max_w = 0
    total_h = 0
    for kind, text in lines:
        if kind == "small":
            f, _ = fit_font(td, text, F_BLACK, 880, 54, 800); h = int(f.size * 1.25); pad = 6
        elif kind == "mid":
            f, _ = fit_font(td, text, F_BLACK, 880, 66, 800); h = int(f.size * 1.25); pad = 6
        elif kind == "big":
            f, _ = fit_font(td, text, F_BLACK, 880, 92, 900); h = int(f.size * 1.12); pad = 6
        else:  # pill
            f, _ = fit_font(td, text, F_BLACK_IT, 820, 80, 900); h = int(f.size * 1.35); pad = 10
        wdt = int(td.textlength(text, font=f)) + (76 if kind == "pill" else 0)
        specs.append((kind, text, f, h, pad))
        max_w = max(max_w, wdt)
        total_h += h + pad
    PAD = 26
    img = Image.new("RGBA", (max_w + PAD * 2, total_h + PAD * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    y = PAD
    for kind, text, f, h, pad in specs:
        if kind == "pill":
            pill_img, pos = pill(d, (PAD, y), text, f, pad_x=38, pad_y=12, radius=24)
            # ombre portée de la pilule
            shadow = Image.new("RGBA", pill_img.size, (0, 0, 0, 0))
            shd = ImageDraw.Draw(shadow)
            shd.rounded_rectangle([0, 0, pill_img.width - 1, pill_img.height - 1], radius=24, fill=(0, 0, 0, 120))
            shadow = shadow.filter(ImageFilter.GaussianBlur(8))
            img.alpha_composite(shadow, (pos[0] + 4, pos[1] + 10))
            img.alpha_composite(pill_img, pos)
        else:
            fill = WHITE
            # ombre
            d.text((PAD + 4, y + 5), text, font=f, fill=(0, 0, 0, 160),
                   stroke_width=7 if kind == "big" else 5, stroke_fill=(0, 0, 0, 160))
            d.text((PAD, y), text, font=f, fill=fill,
                   stroke_width=7 if kind == "big" else 5, stroke_fill=(8, 8, 10, 255))
        y += h + pad
    # rogner le transparent superflu (garder 6px de marge)
    bbox = img.getchannel("A").getbbox()
    if bbox:
        img = img.crop((max(0, bbox[0] - 6), max(0, bbox[1] - 6),
                        min(img.width, bbox[2] + 6), min(img.height, bbox[3] + 6)))
    path = os.path.join(CAPDIR, f"cue_{idx:02d}.png")
    img.save(path)
    return path, img.size

cue_meta = []
for i, (t0, t1, lines) in enumerate(CUES):
    p, size = render_cue(i, lines)
    cue_meta.append({"index": i, "start_old": t0, "end_old": t1,
                     "lines": lines, "file": f"captions/cue_{i:02d}.png", "size": size})
    print(i, t0, t1, lines, size)

with open(os.path.join(ASSETS, "cues.json"), "w", encoding="utf-8") as fh:
    json.dump(cue_meta, fh, ensure_ascii=False, indent=1)

# aperçu contact des cartes + quelques cues sur fond sombre
prev = Image.new("RGB", (W, H), (10, 10, 14))
prev.paste(Image.open(os.path.join(ASSETS, "card1_expertise.png")).resize((540, 960)), (0, 0))
prev.paste(Image.open(os.path.join(ASSETS, "card2_production.png")).resize((540, 960)), (540, 0))
prev.paste(Image.open(os.path.join(ASSETS, "card3_premium.png")).resize((540, 960)), (0, 960))
prev.paste(Image.open(os.path.join(ASSETS, "card_end.png")).resize((540, 960)), (540, 960))
os.makedirs(os.path.join(ROOT,"analysis"),exist_ok=True)
prev.save(os.path.join(ROOT, "analysis/cards_preview.jpg"), quality=88)  # dossier recréé (supprimé au nettoyage V1)
print("assets OK ->", ASSETS)
