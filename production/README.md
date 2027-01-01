# Production — « Vidéo sans titre (11).mp4 » → version pro

Montage réalisé **100 % gratuitement et en local** (aucune API payante, aucun
service externe appelé avec les fichiers) en s'inspirant de la vidéo de
référence `Video-10_Pro-AI_version-legere_WhatsApp (2).mp4` : sous-titres
cinétiques à mot-clé sur pilule violette, cartes plein écran violettes,
punch-ins sur les phrases-clés, voix dynamisée, carte de fin blanche avec le
logo et un bouton d'action.

## Livrables (`production/output/`)

| Fichier | Usage | Poids |
|---|---|---|
| `VIDEO_PRO_AI_Formation_PRO.mp4` | **Master principal** — voix + nappe musicale originale, 1080×1920, 30 fps, CRF 17 | 28 Mo |
| `VIDEO_PRO_AI_Formation_PRO_voix-seule.mp4` | Même image, **sans musique** (si vous préférez une voix nue) | 28 Mo |
| `VIDEO_PRO_AI_Formation_PRO_legere_WhatsApp.mp4` | Version partage WhatsApp (≈ 2,2 Mbit/s), même son | 13 Mo |
| `VIDEO_PRO_AI_Formation_PRO.srt` | Sous-titres corrigés complets (voir plus bas) | — |
| `miniature_VIDEO_PRO_AI.jpg` | Couverture « TES VIDÉOS AMATEUR ? » pour vos plateformes | — |

Specs du master : H.264 High, 1080×1920 (9:16), 30 fps, yuv420p, 44,85 s,
AAC 192 kbit/s 48 kHz, `faststart`. Loudness finale mesurée :
**−14,4 LUFS intégrés, true-peak −1,4 dBTP** (cible TikTok/YouTube/Instagram),
contre −19,2 LUFS sur la brute.

## Ce qui a été fait sur la brute (46,3 s → 41,9 s de parole + 3 s de fin)

1. **Rythme** — les silences de 0,5 à 1,7 s entre phrases sont ramenés à
   ≈ 0,23 s (détection `silencedetect` à −30 dB). La vidéo « respire » comme
   la référence, sans aucun blanc mort. Aucune parole n'est coupée.
2. **Phrase manquante retrouvée** — la piste de sous-titres d'origine avait un
   trou de 8,0 s à 16,2 s alors que l'orateur parle. Transcription locale
   Whisper (voir `scripts/03_transcribe.py`), vérifiée en double passe :
   > « Certains formateurs vendent des milliers de formations, mais ils
   > savent aussi parfaitement mettre leur expertise en valeur à travers
   > leur contenu. »
   Elle est désormais sous-titrée et illustrée par la carte 1.
3. **Étalonnage cinéma** — dénoise léger, contraste +7 %, saturation +12 %,
   balance chaude (highlights) / froide-violacée (ombres), netteté, vignettage.
   La chemise blanche, qui cramait un peu, redevient lisible.
4. **Punch-ins** — zooms fixes ×1,0 / ×1,12 / ×1,17 / ×1,20 coupés aux
   frontières de phrases (finition « Hormozi » de la référence), avec un
   gros plan sur le « DÈS MAINTENANT » final.
5. **Sous-titres cinétiques** (22 cues dessinés en Pillow, typo Montserrat) —
   même langage que la référence : ligne de contexte en blanc, mot-clé en
   capitales grasses ou en **pilule violette dégradée**. Contour noir épais +
   dégradé bas de cadre pour rester lisibles sur la chemise blanche
   (adaptation nécessaire : sur la référence, le sous-titre est sur un hoodie noir).
   Corrections apportées au passage : « vidéos amateurs », « capter
   l'attention » (et non « la tension »), marque écrite « VIDEO PRO AI ».
6. **3 cartes plein écran violettes** (voix continue par-dessus, zoom lent,
   court fondu interne) aux moments où la référence bascule en plein écran :
   - 10,2–12,2 s — « METTRE LEUR EXPERTISE **EN VALEUR** »
   - 21,2–24,6 s — « **PRODUCTION AUDIOVISUELLE** » + puces
     « Plans cinématographiques / Illustrations captivantes »
   - 29,9–32,9 s — « CONTENU PROFESSIONNEL **PREMIUM** »
7. **Logo** — la pastille « play » du logo (détourée depuis votre PNG, dont le
   fond est en fait transparent) en filigrane haut-droit sur les plans de
   l'orateur ; logo complet sur la **carte de fin blanche** (comme la fin de la
   référence) avec le bouton « CONTACTE VIDEO PRO AI » et la cible
   « Formateurs • Coachs • Entrepreneurs ».
8. **Son** — voix nettoyée (passe-haut 75 Hz, présence +3 dB à 3 kHz,
   compression douce), puis **loudnorm 2 passes à −14 LUFS**. Nappe musicale
   **originale générée en synthèse** (pads Am–F–C–G, arpège, basse pulsée à
   94 BPM — aucun sample, aucun droit à payer), mélangée en *sidechain* : elle
   se baisse sous la voix et respire dans les pauses, puis conclut sur la
   carte de fin. La version « voix seule » est livrée si vous la préférez nue.

## Limites assumées (on ne peut pas refaire le tournage)

- Le décor d'origine (fond gris/chemise blanche) reste : la référence a été
  tournée dans un studio violet. On compense par l'étalonnage, les cartes
  violettes et la marque — pas par un faux fond plaqué, qui serait moins propre.
- Les cartes sont du motion-design graphique (zoom lent + fondu), pas de la
  3D animée comme dans la référence.
- La musique est une nappe synthétique discrète, pensée comme un soutien de la voix,
  pas comme un morceau à part entière. D'où la version « voix seule » en secours.

## Outils utilisés (tous gratuits / open-source)

| Outil | Rôle | Source |
|---|---|---|
| FFmpeg 9.0.2 (GPL, x264) | montage, étalonnage, loudnorm, encodage | paquet PyPI `imageio-ffmpeg` |
| sherpa-onnx + Whisper base int8 | transcription FR locale de la phrase manquante | PyPI + paquet npm public `@jorgepirelarivas/krypton-whisper-base` (poids Whisper MIT, export sherpa-onnx Apache-2.0) |
| Pillow + NumPy | cartes, sous-titres, miniature, musique synthétique | PyPI |
| Montserrat (variable) | typographie des cartes/sous-titres | Google Fonts (OFL), dépôt `google/fonts` |

Aucun hébergement externe n'a été nécessaire pour les médias : tout est
calculé localement à partir de vos trois fichiers.

## Rejouer le montage

```bash
pip install imageio-ffmpeg pillow numpy sherpa-onnx soundfile
python3 production/scripts/01_assets.py       # logo, cartes, sous-titres PNG
python3 production/scripts/02_build_final.py  # montage complet -> production/output/
# --force : régénère aussi les intermédiaires mis en cache dans /tmp/video_pro_ai_build/
```

Scripts : `01_assets.py` (graphismes), `02_build_final.py` (timeline,
étalonnage, punch-ins, musique, loudnorm, miniature, version légère),
`03_transcribe.py` (transcription Whisper — utile pour vos prochaines brutes).

---

# V2 « Ultime » (branche `arena/0aace3d1-formation-1`)

Même timeline voix que la V1 (vérifiée au mot près), qualité poussée plus loin :

**Image**
- Correction d'exposition **par segment** (luminance mesurée sur les 12 segments,
  médiane ramenée à une valeur cible commune) : plus de pompage de luminosité
  aux punch-ins.
- Cartes **animées image par image** (`04_anim_cards.py`) : éléments en cascade
  (fondu + montée + pop échelonnés), flottement doux, reflet qui balaye l'écran,
  zoom lent intégré au rendu Pillow, écran final avec logo pop et bouton pulsant.
- Sous-titres « kinetic » : **pop d'échelle** 0.84→1.0 en 0.16 s + fondu alpha,
  ancrés en bas à gauche comme dans la référence.
- Grain cinéma testé puis **écarté sur mesures** : `noise=alls=5` à CRF16 ≈
  86 Mbit/s contre ≈5 Mbit/s sans grain — coût énorme, bénéfice invisible après
  compression des plateformes. Le léger grain source est conservé tel quel.

**Audio**
- Restauration douce validée (la source est déjà propre, SNR ≈31 dB) :
  déclics, souffle FFT à -38 dB, passe-haut 75 Hz, dé-esseur léger,
  présence +3 dB @3 kHz / +1.5 dB @6.5 kHz, compression douce. Transcription
  Whisper identique avant/après ⇒ aucun mot perdu.
- Ducking sidechain assoupli (attaque plus lente), whoosh synthétiques aux
  transitions de cartes, note finale sur l'écran logo.
- Loudnorm master : **-14.4 LUFS, TP -1.35 dBTP** (cible TikTok/Reels/Shorts).

**Assemblage technique**
- Rendu en **deux passes** (base puis habillage) : la passe unique avec ~29 flux
  dépassait la mémoire du sandbox (SIGKILL) ; CRF 15 preset medium.
- ⚠️ Bug corrigé : `zoompan` dans le graphe concat global cassait les
  timestamps (plans orateur noirs après la 1re carte). Le zoom est désormais
  **intégré au rendu Pillow** des cartes. Leçon : tester chaque filtre sur un
  extrait court avant le rendu complet.

**Livrables V2** (`production/output/`) :
`..._V2_ULTIME.mp4` (maître 9:16), `..._voix-seule.mp4`,
`..._legere_WhatsApp.mp4`, `..._16x9.mp4` (YouTube, fond flouté),
`..._-23LUFS_diffusion.mp4` (EBU R128, mesuré -23.0 LUFS / TP -10.0),
`.srt` + `.ass` + `.vtt`, miniatures A/B/C (`miniature_..._V2.jpg`, `_B`, `_C`).

**QC V2** : blackdetect = seuls les fondus d'entrée de cartes (0.1 s) ;
re-transcription des extraits début/fin du master = contenu conforme au SRT ;
toutes les jonctions vérifiées en luminance + visuellement (planches contact).

**Rejouer la V2** :
```bash
pip install imageio-ffmpeg pillow numpy sherpa-onnx soundfile
python3 production/scripts/01_assets.py        # (re)génère les graphismes statiques
python3 production/scripts/04_anim_cards.py    # cartes animées -> /tmp/video_pro_ai_build/
python3 production/scripts/05_build_v2.py      # master V2 + voix-seule + légère + SRT + miniature A
python3 production/scripts/06_declinations_v2.py  # 16:9, -23 LUFS, ASS/VTT, miniatures B/C
```

**Correctif V2.1 (audit de synchronisation)** : détection des silences sur la
brute → les déclenchements de sous-titres vérifiables sont alignés à ±0,01 s ;
un seul décalage trouvé (« et inspirer confiance » apparaissait 0,42 s trop tôt)
corrigé dans `01_assets.py` (borne 21,30 → 21,72 s sur la brute). Audit audio :
aucun pompage du ducking (écarts ≤2,2 dB cartes/parole) ; audit image : 0 %
de blancs écrêtés sur les 12 segments, aucun halo de netteté à 100 %.

**V2.2 — stack « vision » installée et appliquée** : PySceneDetect
(github.com/Breakthrough/PySceneDetect, 6,0k★ — détection de coupes),
MediaPipe FaceMesh (github.com/google-ai-edge/mediapipe, 38,5k★ — suivi de
visage 468 points), RapidOCR (github.com/RapidAI/RapidOCR, 9,0k★ — lecture
des textes incrustés), OpenCV headless. Installation PyPI :
`pip install --break-system-packages "scenedetect[opencv-headless]" "mediapipe==0.10.18" rapidocr-onnxruntime opencv-python-headless imageio-ffmpeg soundfile sherpa-onnx`
(opencv **headless** obligatoire : la version classique exige libGL, absente ;
mediapipe épinglé en 0.10.18 pour garder l'API `solutions`).
Résultats sur la brute : la prise est en fait **3 plans** — coupes à 23,03 s
(déjà masquée par un écart retiré + punch-in) et **30,83 s**, où le visage
passait brutalement de 46,6 % à 32,4 % de la largeur. Corrigé en V2.2 par un
punch-in z=1,32 placé exactement sur la coupure (mesuré après coup sur le
master : 46,8 % → 42,8 %, écart résiduel −4 pts contre −14,2 avant).
FaceMesh confirme aussi que le visage reste dans la fenêtre de recadrage sur
les 13 segments ; RapidOCR relit correctement les sous-titres incrustés
(t=1,4 s, 4,8 s, 17,8 s) et la miniature.

---

# V3 « Propre » — refonte au rythme de la référence (scripts 07 + 08)

Analyse de la référence à la stack vision : 25 plans en 36,3 s — ouverture
tenue à visage 43 % pendant 5,5 s pendant que les sous-titres changent toutes
les ~0,5 s ; séquence de cartes infographiques rapide (≈1 s chacune) ;
« danse » de punch-ins ±10-25 pts toutes les 0,25-1 s sur la partie liste ;
appel à l'action tenu en gros plan (≈55 %, 4,5 s).

`07_build_v3.py` applique cette grammaire à notre prise unique, avec des
mesures plutôt que des impressions :
- **21 segments** découpés aux bornes des sous-titres (synchro validée ±0,01 s),
  jamais à cheval sur un trou retiré (assertions dans le script) ;
- zoom de chaque chunk **calculé par MediaPipe** pour viser : ouverture tenue
  à 43 % (z≈1,0), alternance large 37 % / serré 50 % (amplitude mesurée
  ±8-13 pts, chaque changement masqué par le pop du sous-titre), CTA tenu
  (z=1,0, le visage passe à 56 % quand il se penche) ;
- la coupure de prise brute à 30,83 s est une frontière de segment protégée :
  continuité mesurée sur le master 46,8 % → 43,4 % ;
- le reste est hérité de la V2.2 (cartes animées, audio restauré, étalonnage).

QC V3 : loudnorm −14,40 LUFS / TP −1,44 ; blackdetect = seuls les fondus
d'entrée de cartes ; OCR relit les sous-titres aux plans punch-in ;
alternance large/serré vérifiée visuellement (7,0 s vs 9,0 s) sans clipping
du visage. Plafonds assumés vs référence : pas de karaoké mot-à-mot (aucun
timing mot fiable — les chunks validés priment), pas de micro-coupes à 0,25 s
sur prise unique (effet stroboscopique), cartes = design animé unique par
fenêtre plutôt que rafale d'infographies.

Livrables : `VIDEO_PRO_AI_Formation_V3_PROPRE*.mp4` (+ voix-seule, légère
WhatsApp, 16x9, −23 LUFS), `.srt/.ass/.vtt`, miniatures A/B/C V3.
Rejouer : `python3 production/scripts/07_build_v3.py` (configs dans
`/tmp/video_pro_ai_build_v3`, cartes liées depuis le cache V2 ou à régénérer
avec `04_anim_cards.py`), puis `08_declinations_v3.py`.
