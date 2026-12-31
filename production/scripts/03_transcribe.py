#!/usr/bin/env python3
"""Transcription locale gratuite (français) par morceau — sherpa-onnx + Whisper base.

Pourquoi : la piste de sous-titres d'origine de la vidéo brute est incomplète
(trou de 8,04 s à 16,21 s alors qu'il y a bien de la parole). Ce script a
servi à retrouver la phrase manquante, transcrite deux fois à l'identique
(langue forcée « fr » puis détection automatique) :

  « Certains formateurs vendent des milliers de formations, mais ils savent
    aussi parfaitement mettre leur expertise en valeur à travers leur
    contenu. »

Modèle (100 % gratuit, aucune API) :
  paquet npm `@jorgepirelarivas/krypton-whisper-base` (registre npm public)
  = export ONNX int8 du Whisper *base* multilingue d'OpenAI (licence MIT),
  redistribué par sherpa-onnx (Apache-2.0). Runtime : `pip install sherpa-onnx`.

Récupération du modèle (une fois) :
  mkdir -p /tmp/whisper-model && cd /tmp/whisper-model
  npm pack @jorgepirelarivas/krypton-whisper-base
  tar xzf krypton-whisper-base-*.tgz        # -> package/*.onnx + tokens.txt

Usage :
  WHISPER_DIR=/tmp/whisper-model/package python3 03_transcribe.py brute_16k.wav
  (le .wav doit être en 16 kHz mono ; sherpa-onnx ne traite que < 30 s,
   d'où le découpage par phrases ci-dessous)
"""
import os, sys, wave
import numpy as np
import sherpa_onnx

MODEL_DIR = os.environ.get("WHISPER_DIR", "/tmp/whisper-model/package")

def read_wav(p):
    w = wave.open(p)
    n, sr = w.getnframes(), w.getframerate()
    data = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768.0
    w.close()
    return data, sr

def main():
    wav_path = sys.argv[1]
    language = sys.argv[2] if len(sys.argv) > 2 else "fr"  # "" = détection auto
    rec = sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=os.path.join(MODEL_DIR, "base-encoder.int8.onnx"),
        decoder=os.path.join(MODEL_DIR, "base-decoder.int8.onnx"),
        tokens=os.path.join(MODEL_DIR, "base-tokens.txt"),
        language=language, task="transcribe", num_threads=2,
        decoding_method="greedy_search", tail_paddings=1000,
    )
    samples, sr = read_wav(wav_path)
    # phrases repérées par la détection de silences sur la brute (secondes)
    chunks = [(0.6, 3.0), (4.0, 6.8), (8.3, 15.4), (8.3, 10.8), (11.0, 15.4),
              (16.1, 19.3), (19.5, 23.4), (23.2, 31.0), (30.9, 38.5), (38.3, 46.3)]
    for a, b in chunks:
        seg = samples[int(a * sr):int(b * sr)]
        s = rec.create_stream()
        s.accept_waveform(sr, seg)
        rec.decode_stream(s)
        print(f"[{a:.1f}-{b:.1f}] {s.result.text}")

if __name__ == "__main__":
    main()
