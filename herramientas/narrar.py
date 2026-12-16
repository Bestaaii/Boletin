"""Convierte un guion en MP3 con una voz gratuita en español de España.

Uso: python3 narrar.py GUION.txt SALIDA.mp3 CARPETA_VOZ "Título del episodio"

CARPETA_VOZ es la carpeta vits-piper-es_ES-sharvard-medium ya descomprimida.
Requiere: pip install "sherpa-onnx<2" soundfile numpy   (la 2.x sale muda con esta voz)
"""
import glob
import json
import subprocess
import sys
import tempfile

import numpy as np
import sherpa_onnx
import soundfile as sf

guion, salida, voz, titulo = sys.argv[1:5]

cfg = sherpa_onnx.OfflineTtsConfig(
    model=sherpa_onnx.OfflineTtsModelConfig(
        vits=sherpa_onnx.OfflineTtsVitsModelConfig(
            model=glob.glob(voz + "/*.onnx")[0],
            tokens=voz + "/tokens.txt",
            data_dir=voz + "/espeak-ng-data",
        ),
        num_threads=2,
    )
)
tts = sherpa_onnx.OfflineTts(cfg)
sr = tts.sample_rate

trozos = []
for parrafo in open(guion, encoding="utf-8").read().split("\n\n"):
    parrafo = " ".join(parrafo.split())
    if parrafo:
        audio = tts.generate(parrafo, sid=1, speed=1.0)  # sid=1: voz de mujer
        trozos += [np.array(audio.samples, dtype=np.float32),
                   np.zeros(int(sr * 0.6), dtype=np.float32)]
x = np.concatenate(trozos)
pico = float(abs(x).max())

with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
    sf.write(wav.name, x, sr)
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", wav.name,
         "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "44100", "-ac", "1", "-b:a", "64k",
         "-metadata", "title=" + titulo, "-metadata", "artist=Boletín de la mañana",
         "-metadata", "album=Boletín de la mañana", "-metadata", "language=spa", salida],
        check=True)

# Comprobaciones: que se abra entero, que no esté mudo y que dure de 3 a 5 minutos.
subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", salida, "-f", "null", "-"], check=True)
dur = float(json.loads(subprocess.run(
    ["ffprobe", "-v", "error", "-show_format", "-of", "json", salida],
    check=True, capture_output=True, text=True).stdout)["format"]["duration"])
print(f"duración {dur:.1f} s, pico {pico:.2f}")
if pico <= 0.1:
    sys.exit("ERROR: el audio está mudo")
if not 180 <= dur <= 300:
    sys.exit("ERROR: la duración debe estar entre 180 y 300 segundos; ajusta el guion")
