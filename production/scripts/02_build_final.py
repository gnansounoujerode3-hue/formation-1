#!/usr/bin/env python3
"""Montage final 100 % gratuit / local / open-source.

Chaîne : FFmpeg (libx264 + filtres) + Pillow (graphismes) + NumPy (musique originale).

Étapes
1. Trim + punch-ins + étalonnage cinéma (fichier-maître intermédiaire)
2. Musique d'ambiance originale générée en synthèse (aucun sample, aucun droit)
3. Assemblage vidéo : rushes + 3 cartes violettes + carte de fin logo/CTA,
   dégradé bas, logo en filigrane, sous-titres cinétiques (liaison reference)
4. Mix voix (+ musique optionnelle en sidechain), loudnorm 2 passes à -14 LUFS
5. Miniature de couverture + sous-titres .srt corrigés (sidecar)

Choix de montage : coupes franches vers les cartes (comme la référence),
plutôt que des fondus enchaînés qui décaleraient la voix de 0,35 s par
transition et désynchroniseraient les lèvres. Les cartes ont un court
fondu interne (0,22 s) qui adoucit l'entrée/sortie.
"""
import os, sys, json, math, shutil, subprocess, wave
import numpy as np

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROD = os.path.join(REPO, "production")
ASSETS = os.path.join(PROD, "assets")
OUT = os.path.join(PROD, "output")
WORK = os.environ.get("VIDEO_PRO_WORK", "/tmp/video_pro_ai_build")
os.makedirs(WORK, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

RAW = os.path.join(REPO, "Vidéo sans titre (11).mp4")
FORCE = "--force" in sys.argv

def ffmpeg_exe():
    p = shutil.which("ffmpeg")
    if p:
        return p
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

FF = ffmpeg_exe()
print("ffmpeg:", FF)

def run(cmd, label=""):
    print("\n====", label or " ".join(cmd[:3]), "====")
    print(" ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd))
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    tail = "\n".join(r.stdout.splitlines()[-15:])
    print(tail)
    if r.returncode != 0:
        raise SystemExit(f"ÉCHEC {label} (code {r.returncode})")
    return r.stdout

# ------------------------------------------------------------ timeline source
# Segments conservés (les silences > ~0,4 s sont ramenés à ~0,23 s :
# rythme de la référence, qui ne laisse aucun blanc)
KEEPS = [
    (0.62, 3.36), (3.86, 6.90), (8.41, 10.75), (11.17, 15.39),
    (16.15, 17.05), (17.20, 19.26), (19.50, 23.00), (23.15, 46.20),
]
# Punch-ins (zoom fixe par segment, coupé aux phrases) : (début, fin, zoom)
ZOOM_SEGS = [
    (0.62, 3.36, 1.00), (3.86, 6.90, 1.17), (8.41, 10.75, 1.00),
    (11.17, 15.39, 1.13), (16.15, 17.05, 1.00), (17.20, 19.26, 1.18),
    (19.50, 23.00, 1.00), (23.15, 28.90, 1.12), (28.90, 32.85, 1.00),
    (32.85, 38.41, 1.16), (38.41, 43.90, 1.00), (43.90, 46.20, 1.20),
]
# Cartes plein écran (voix continue par-dessus, comme la référence)
CARDS_OLD = [(13.20, 15.27), (25.50, 28.90), (34.20, 37.20)]
END_DUR = 3.0

def old_to_trimmed(t):
    acc = 0.0
    for a, b in KEEPS:
        if t <= a:
            return acc + max(0.0, t - a)
        if t <= b:
            return acc + (t - a)
        acc += b - a
    return acc

TRIMMED_DUR = sum(b - a for a, b in KEEPS)
CARDS_TRIM = [(old_to_trimmed(a), old_to_trimmed(b)) for a, b in CARDS_OLD]
SPK_TRIM = [(0.0, CARDS_TRIM[0][0]), (CARDS_TRIM[0][1], CARDS_TRIM[1][0]),
            (CARDS_TRIM[1][1], CARDS_TRIM[2][0]), (CARDS_TRIM[2][1], TRIMMED_DUR)]
FINAL_DUR = TRIMMED_DUR + END_DUR
print(f"durée après coupes des silences : {TRIMMED_DUR:.2f}s | finale : {FINAL_DUR:.2f}s")
print("cartes (temps montage) :", [(round(a,2), round(b,2)) for a,b in CARDS_TRIM])

GRADE = ("hqdn3d=2:1.5:3:3,"
         "eq=contrast=1.07:saturation=1.12:brightness=-0.01,"
         "colorbalance=rs=0.03:gs=0.0:bs=0.02:rm=0.04:gm=0.01:bm=-0.01:rh=0.03:gh=0.01:bh=-0.015,"
         "unsharp=5:5:0.7:3:3:0.7,vignette=angle=PI/5")

# ------------------------------------------------------------ 1. maître coupé/étalonné
TRIMMED = os.path.join(WORK, "trimmed_master.mp4")
if FORCE or not os.path.exists(TRIMMED):
    n = len(ZOOM_SEGS)
    fc = [f"[0:v]split={n}" + "".join(f"[sv{i}]" for i in range(n)),
          f"[0:a]asplit={n}" + "".join(f"[sa{i}]" for i in range(n))]
    for i, (a, b, z) in enumerate(ZOOM_SEGS):
        if z > 1.0:
            cw = int(1080 / z) // 2 * 2
            ch = int(1920 / z) // 2 * 2
            cx = (1080 - cw) // 2
            cy = 60
            chain = (f"trim=start={a}:end={b},setpts=PTS-STARTPTS,"
                     f"crop={cw}:{ch}:{cx}:{cy},scale=1080:1920:flags=lanczos")
        else:
            chain = f"trim=start={a}:end={b},setpts=PTS-STARTPTS"
        fc.append(f"[sv{i}]{chain},{GRADE},fps=30,settb=AVTB,setsar=1,format=yuv420p[v{i}]")
        fc.append(f"[sa{i}]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,aresample=48000[a{i}]")
    fc.append("".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[vout][aout]")
    run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", RAW,
         "-filter_complex", ";".join(fc),
         "-map", "[vout]", "-map", "[aout]",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "12",
         "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", TRIMMED], "1-maitre-coupe-etalonne")
else:
    print("maître déjà rendu, réutilisé (--force pour refaire)")

# ------------------------------------------------------------ 2. musique originale
def make_music(path, dur, bpm=94):
    sr = 48000
    n = int(dur * sr)
    t = np.arange(n) / sr
    out = np.zeros(n)
    bar = 60.0 / bpm * 4
    # Am - F - C - G : pad (midi), basse (midi)
    prog = [([57, 60, 64], 33), ([53, 57, 60], 29), ([48, 52, 55], 36), ([55, 59, 62], 31)]
    pad = np.zeros(n)
    bass = np.zeros(n)
    pluck = np.zeros(n)
    hat = np.zeros(n)
    rng = np.random.default_rng(7)
    nbar = int(math.ceil(dur / bar)) + 1
    for bi in range(nbar):
        notes, root_midi = prog[bi % 4]
        start = int(bi * bar * sr)
        seg_len = int(bar * sr * 1.08)  # léger overlap = fondu entre accords
        tt = np.arange(seg_len) / sr
        env = np.ones(seg_len)
        atk = int(0.45 * sr); rel = int(0.45 * sr)
        env[:atk] *= np.linspace(0, 1, atk)
        env[-rel:] *= np.linspace(1, 0, rel)
        seg = np.zeros(seg_len)
        for m in notes:
            f = 440 * 2 ** ((m - 69) / 12)
            seg += (np.sin(2*np.pi*f*tt) + 0.32*np.sin(4*np.pi*f*tt)
                    + 0.10*np.sin(6*np.pi*f*tt)) / len(notes)
        # basse : pulsation à chaque temps
        bseg = np.zeros(seg_len)
        fb = 440 * 2 ** ((root_midi + 12 - 69) / 12)
        for beat in range(4):
            bs = int(beat * bar / 4 * sr)
            bl = min(int(0.42 * sr), seg_len - bs)
            if bl > 0:
                bseg[bs:bs+bl] += np.sin(2*np.pi*fb*tt[:bl]) * np.exp(-tt[:bl] * 6) * 0.85
        # arpège doux (croches alternées, octaves)
        pseg = np.zeros(seg_len)
        arp_notes = [notes[0] + 12, notes[1] + 12, notes[2] + 12, notes[1] + 12]
        for step in range(8):
            ps = int(step * bar / 8 * sr)
            pl = min(int(0.55 * sr), seg_len - ps)
            if pl <= 0: continue
            m = arp_notes[step % 4]
            f = 440 * 2 ** ((m - 69) / 12)
            decay = np.exp(-tt[:pl] * 9)
            pseg[ps:ps+pl] += (np.sin(2*np.pi*f*tt[:pl]) + 0.25*np.sin(4*np.pi*f*tt[:pl])) * decay * 0.30
        # charley synthétique sur les contretemps
        hseg = np.zeros(seg_len)
        for beat in range(4):
            hs = int((beat + 0.5) * bar / 4 * sr)
            hl = min(int(0.05 * sr), seg_len - hs)
            if hl > 0:
                noise = rng.standard_normal(hl)
                hp = np.diff(np.concatenate([[0], noise]))  # passe-haut brutal
                hseg[hs:hs+hl] += hp * np.exp(-tt[:hl] * 55) * 0.10
        def add(dst, s):
            e = min(n, start + len(s))
            if e > start: dst[start:e] += s[:e-start]
        add(pad, seg * env * 0.42)
        add(bass, bseg * env)
        add(pluck, pseg * env)
        add(hat, hseg * env)
    # passe-bas 1 pôle sur pad+arpège (douceur)
    def lowpass(x, alpha=0.18):
        y = np.empty_like(x); acc = 0.0
        for i, v in enumerate(x):
            acc += alpha * (v - acc); y[i] = acc
        return y
    music = lowpass(pad, 0.16) * 0.9 + lowpass(pluck, 0.30) + bass * 0.38 + hat
    music = np.tanh(music * 1.15)
    # fondu de fin (la queue sur la carte finale)
    fin = int(2.8 * sr)
    music[-fin:] *= np.linspace(1, 0, fin)
    peak = np.max(np.abs(music)) + 1e-9
    music = music / peak * 10 ** (-9 / 20)
    pcm = (music * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    print(f"musique : {path} ({dur:.1f}s, pic -9 dBFS)")

MUSIC = os.path.join(WORK, "music.wav")
make_music(MUSIC, FINAL_DUR + 0.5)

# ------------------------------------------------------------ 3. assemblage vidéo
ASM = os.path.join(WORK, "assembled_video.mp4")
cues = json.load(open(os.path.join(ASSETS, "cues.json"), encoding="utf-8"))
if FORCE or not os.path.exists(ASM):
    inputs = [FF, "-y", "-hide_banner", "-loglevel", "error", "-i", TRIMMED]
    card_files = ["card1_expertise.png", "card2_production.png", "card3_premium.png", "card_end.png"]
    for cf in card_files:
        inputs += ["-loop", "1", "-framerate", "30", "-i", os.path.join(ASSETS, cf)]
    inputs += ["-loop", "1", "-framerate", "30", "-i", os.path.join(ASSETS, "lower_gradient.png")]  # 5
    inputs += ["-loop", "1", "-framerate", "30", "-i", os.path.join(ASSETS, "logo_mark.png")]        # 6
    for c in cues:
        inputs += ["-loop", "1", "-framerate", "30", "-i", os.path.join(ASSETS, c["file"])]          # 7..
    fc = ["[0:v]split=4[s0][s1][s2][s3]"]
    for i, (a, b) in enumerate(SPK_TRIM):
        fc.append(f"[s{i}]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS,fps=30,settb=AVTB,setsar=1,format=yuv420p[vspk{i}]")
    card_durs = [b - a for a, b in CARDS_TRIM] + [END_DUR]
    for ci, cd in enumerate(card_durs):
        idx = 1 + ci
        if ci < 3:
            zoom = f"zoompan=z='1+0.045*on/(30*{cd:.3f})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:fps=30:s=1080x1920"
            fade = f"fade=t=in:st=0:d=0.22,fade=t=out:st={cd-0.22:.3f}:d=0.22"
        else:
            zoom = f"zoompan=z='1.045-0.045*on/(30*{cd:.3f})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:fps=30:s=1080x1920"
            fade = "fade=t=in:st=0:d=0.40:color=white"
        fc.append(f"[{idx}:v]trim=duration={cd:.3f},setpts=PTS-STARTPTS,{zoom},fps=30,{fade},settb=AVTB,setsar=1,format=yuv420p[vcard{ci}]")
    order = "[vspk0][vcard0][vspk1][vcard1][vspk2][vcard2][vspk3][vcard3]"
    fc.append(f"{order}concat=n=8:v=1:a=0[base]")
    # dégradé bas (sauf sur la carte de fin blanche)
    end_start = TRIMMED_DUR
    fc.append(f"[base][5:v]overlay=0:0:enable='lt(t,{end_start-0.05:.2f})'[g1]")
    # filigrane logo : uniquement sur les plans de l'orateur
    spk_ranges = []
    pos = 0.0
    seg_durs = [SPK_TRIM[0][1]-SPK_TRIM[0][0], card_durs[0], SPK_TRIM[1][1]-SPK_TRIM[1][0], card_durs[1],
                SPK_TRIM[2][1]-SPK_TRIM[2][0], card_durs[2], SPK_TRIM[3][1]-SPK_TRIM[3][0], END_DUR]
    for si, sd in enumerate(seg_durs):
        if si % 2 == 0:
            spk_ranges.append((pos, pos + sd))
        pos += sd
    enable_wm = "+".join(f"between(t,{a:.2f},{b:.2f})" for a, b in spk_ranges)
    fc.append(f"[6:v]scale=140:-1,format=rgba,colorchannelmixer=aa=0.90[wm]")
    fc.append(f"[g1][wm]overlay=W-174:36:enable='{enable_wm}'[g2]")
    # sous-titres cinétiques
    prev = "g2"
    for ci, c in enumerate(cues):
        fs = old_to_trimmed(c["start_old"]); fe = old_to_trimmed(c["end_old"])
        ih = c["size"][1]
        fc.append(f"[{7+ci}:v]format=rgba,fade=t=in:st={fs:.3f}:d=0.12:alpha=1,"
                  f"fade=t=out:st={max(fs, fe-0.14):.3f}:d=0.12:alpha=1,settb=AVTB[c{ci}]")
        fc.append(f"[{prev}][c{ci}]overlay=84:{1580-ih}:enable='between(t,{fs:.3f},{fe:.3f})'[o{ci}]")
        prev = f"o{ci}"
    fc.append(f"[{prev}]format=yuv420p[vout]")
    run(inputs + ["-filter_complex", ";".join(fc), "-map", "[vout]",
                  "-t", f"{FINAL_DUR:.3f}",
                  "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                  "-pix_fmt", "yuv420p", "-r", "30", ASM], "3-assemblage-video")
else:
    print("assemblage vidéo déjà rendu, réutilisé (--force pour refaire)")

# ------------------------------------------------------------ 4. audio : voix, musique, loudnorm
VOICE = os.path.join(WORK, "voice.wav")
run([FF, "-y", "-hide_banner", "-loglevel", "error", "-i", TRIMMED,
     "-vn", "-c:a", "pcm_s16le", "-ar", "48000", VOICE], "4a-extraction-voix")

VCHAIN = ("highpass=f=75,"
          "equalizer=f=3000:width_type=o:width=1.4:g=3,"
          "equalizer=f=6500:width_type=o:width=1.2:g=1.5,"
          "acompressor=threshold=-20dB:ratio=3:attack=8:release=140:makeup=2,"
          "aformat=sample_fmts=fltp:channel_layouts=stereo")
FDs = f"{FINAL_DUR:.3f}"

def render_mix(with_music, out_wav):
    if with_music:
        fc = (f"[0:a]{VCHAIN},apad,atrim=0:{FDs}[voice];"
              f"[voice]asplit=2[vmain][vside];"
              f"[1:a]apad,atrim=0:{FDs},afade=t=in:st=0:d=1.0,afade=t=out:st={FINAL_DUR-2.8:.2f}:d=2.8,"
              f"aformat=sample_fmts=fltp:channel_layouts=stereo[music];"
              f"[music][vside]sidechaincompress=threshold=0.03:ratio=4:attack=25:release=280:makeup=1[ducked];"
              f"[vmain][ducked]amix=inputs=2:duration=first:dropout_transition=0:weights=1 1.2[aout]")
        inp = [FF, "-y", "-hide_banner", "-loglevel", "error", "-i", VOICE, "-i", MUSIC]
    else:
        fc = f"[0:a]{VCHAIN},apad,atrim=0:{FDs}[aout]"
        inp = [FF, "-y", "-hide_banner", "-loglevel", "error", "-i", VOICE]
    run(inp + ["-filter_complex", fc, "-map", "[aout]", "-c:a", "pcm_s16le", "-ar", "48000", out_wav],
        f"mix-{'musique' if with_music else 'voix-seule'}")

def measure_loudnorm(wav):
    r = subprocess.run([FF, "-hide_banner", "-i", wav, "-vn",
                        "-af", "loudnorm=I=-14:TP=-1:LRA=7:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    txt = r.stderr
    j = txt[txt.rindex("{"):]
    return json.loads(j[:j.index("}") + 1])

def finalize(with_music, out_mp4):
    mix = os.path.join(WORK, f"mix_{'music' if with_music else 'voice'}.wav")
    render_mix(with_music, mix)
    m = measure_loudnorm(mix)
    print("loudness mesurée:", m)
    if m.get("normalization_type") == "linear":
        ln = (f"loudnorm=I=-14:TP=-1:LRA=7:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
              f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
              f"offset={m['target_offset']}:linear=true")
    else:
        ln = "loudnorm=I=-14:TP=-1:LRA=7"
    fc = f"[1:a]{ln},alimiter=limit=0.84:level=false,aresample=48000[aout]"
    inp = [FF, "-y", "-hide_banner", "-loglevel", "error", "-i", ASM, "-i", mix]
    run(inp + ["-filter_complex", fc, "-map", "0:v", "-map", "[aout]",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-movflags", "+faststart",
               "-metadata", "title=Video Pro AI - Formation (montage pro)",
               "-metadata", "comment=Montage 100% gratuit FFmpeg/Pillow - loudnorm -14 LUFS",
               "-t", FDs, out_mp4], f"final-{'musique' if with_music else 'voix-seule'}")

finalize(True, os.path.join(OUT, "VIDEO_PRO_AI_Formation_PRO.mp4"))
finalize(False, os.path.join(OUT, "VIDEO_PRO_AI_Formation_PRO_voix-seule.mp4"))

# ------------------------------------------------------------ 5. miniature + SRT
COVER_BASE = os.path.join(WORK, "cover_base.jpg")
run([FF, "-y", "-hide_banner", "-loglevel", "error", "-ss", "12", "-i", RAW,
     "-frames:v", "1", "-vf", GRADE, COVER_BASE], "5a-frame-couverture")
from PIL import Image, ImageDraw, ImageFilter
import importlib.util
spec = importlib.util.spec_from_file_location("assets_mod", os.path.join(PROD, "scripts", "01_assets.py"))
# (on réutilise les polices directement plutôt que d'exécuter le module assets)
def load_font(size, weight=900, italic=False):
    from PIL import ImageFont
    p = os.path.join(PROD, "fonts", "Montserrat-Italic-Variable.ttf" if italic else "Montserrat-Variable.ttf")
    f = ImageFont.truetype(p, size)
    try:
        axes = f.get_variation_axes(); vals = []
        for a in axes:
            nm = a["name"].decode() if isinstance(a["name"], bytes) else str(a["name"])
            vals.append(weight if "Weight" in nm else a["default"])
        f.set_variation_by_axes(vals)
    except Exception:
        pass
    return f

cov = Image.open(COVER_BASE).convert("RGBA")
# voilé bas + haut pour le texte
shade = Image.new("RGBA", cov.size, (0, 0, 0, 0))
sd = ImageDraw.Draw(shade)
for y in range(cov.height):
    a = 0
    if y > 1080: a = int(200 * (y - 1080) / 840)
    if y < 340: a = max(a, int(170 * (340 - y) / 340))
    sd.line([(0, y), (cov.width, y)], fill=(0, 0, 0, a))
cov.alpha_composite(shade)
d = ImageDraw.Draw(cov)
mark = Image.open(os.path.join(ASSETS, "logo_mark.png")); mark.thumbnail((170, 170))
cov.alpha_composite(mark, (64, 48))
d.text((64, 232), "VIDEO PRO AI", font=load_font(40, 800), fill=(255, 255, 255, 255),
       stroke_width=4, stroke_fill=(0, 0, 0, 160))
f1 = load_font(118, 900)
d.text((64, 1240), "TES VIDÉOS", font=f1, fill=(255, 255, 255, 255),
       stroke_width=8, stroke_fill=(0, 0, 0, 255))
# pilule "AMATEUR ?"
ft = load_font(104, 900, italic=True)
tw = d.textlength("AMATEUR ?", font=ft)
pill_y = 1400
d.rounded_rectangle([56, pill_y, 72 + tw + 80, pill_y + 168], radius=30, fill=(124, 58, 237, 255))
d.text((96, pill_y + 26), "AMATEUR ?", font=ft, fill=(255, 255, 255, 255))
d.text((68, 1600), "Transforme-les en contenu",
       font=load_font(48, 700), fill=(255, 255, 255, 255),
       stroke_width=4, stroke_fill=(0, 0, 0, 200))
d.text((68, 1662), "professionnel premium",
       font=load_font(48, 700), fill=(255, 255, 255, 255),
       stroke_width=4, stroke_fill=(0, 0, 0, 200))
cov.convert("RGB").save(os.path.join(OUT, "miniature_VIDEO_PRO_AI.jpg"), quality=92)
print("miniature OK")

SENTENCES = [
    (0.74, 3.30, "Tu veux vendre des formations à des milliers de personnes,"),
    (3.98, 6.79, "mais tes vidéos ressemblent encore à des vidéos amateurs."),
    (8.53, 10.63, "Certains formateurs vendent des milliers de formations,"),
    (11.29, 15.27, "mais ils savent aussi parfaitement mettre leur expertise en valeur à travers leur contenu."),
    (16.27, 19.14, "Parce qu'aujourd'hui, transmettre ton expertise ne suffit plus."),
    (19.62, 22.87, "Il faut aussi savoir capter l'attention et inspirer confiance."),
    (23.27, 26.90, "Imagine transformer tes simples prises face caméra en véritable production audiovisuelle,"),
    (26.90, 30.97, "avec des plans cinématographiques et des illustrations captivantes."),
    (30.97, 32.90, "C'est précisément notre spécialité chez Video Pro AI."),
    (32.90, 35.60, "Tu nous envoies tes vidéos brutes"),
    (35.60, 38.41, "et nous les transformons en contenu professionnel premium."),
    (38.41, 41.61, "Si tu es formateur, coach ou entrepreneur et que tu veux une image vidéo"),
    (41.61, 43.90, "à la hauteur de ton expertise,"),
    (43.90, 46.20, "contacte Video Pro AI dès maintenant."),
]
def srt_time(t):
    t = max(0.0, t)
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s-int(s))*1000)):03d}"
with open(os.path.join(OUT, "VIDEO_PRO_AI_Formation_PRO.srt"), "w", encoding="utf-8") as fh:
    for i, (a, b, txt) in enumerate(SENTENCES, 1):
        fh.write(f"{i}\n{srt_time(old_to_trimmed(a))} --> {srt_time(old_to_trimmed(b))}\n{txt}\n\n")
print("SRT OK")
# ------------------------------------------------------------ 6. version légère (WhatsApp / partage)
LIGHT = os.path.join(OUT, "VIDEO_PRO_AI_Formation_PRO_legere_WhatsApp.mp4")
if FORCE or not os.path.exists(LIGHT):
    run([FF, "-y", "-hide_banner", "-loglevel", "error",
         "-i", os.path.join(OUT, "VIDEO_PRO_AI_Formation_PRO.mp4"),
         "-c:v", "libx264", "-preset", "fast", "-b:v", "2200k", "-bufsize", "4400k",
         "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", LIGHT],
        "6-version-legere")
print("\nTERMINÉ :", os.path.join(OUT, "VIDEO_PRO_AI_Formation_PRO.mp4"))
