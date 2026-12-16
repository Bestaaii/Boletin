"""Añade un episodio y regenera feed.xml e index.html. Conserva los últimos 14.

Uso: python3 publicar.py EPISODIO.json AUDIO.mp3

EPISODIO.json: {"id": "2026-12-18", "titulo": "...", "resumen": "...",
                "fuentes": [["Nombre del medio", "https://..."], ...]}
Si el id ya existe, lo sustituye.
"""
import html
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime, parsedate_to_datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BASE = "https://bestaaii.github.io/Boletin"
TITULO = "Boletín de la mañana"
DESCRIPCION = ("Las noticias del día en menos de cinco minutos: España, Europa, Colombia, "
               "el mundo, bolsa y tecnología. Narrado con voz sintética.")
MAXIMO = 14

nuevo = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
audio = Path(sys.argv[2])
if not re.fullmatch(r"\d{4}-\d{2}-\d{2}(-[a-z0-9]+)?", nuevo["id"]):
    sys.exit("ERROR: el id debe ser AAAA-MM-DD, con un sufijo opcional")
for nombre, url in nuevo["fuentes"]:
    if not url.startswith("https://"):
        sys.exit(f"ERROR: fuente sin https: {url}")

carpeta = RAIZ / "episodios"
carpeta.mkdir(exist_ok=True)
destino = carpeta / f"{nuevo['id']}.mp3"
if audio.resolve() != destino.resolve():
    shutil.copyfile(audio, destino)
segundos = round(float(subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(destino)],
    check=True, capture_output=True, text=True).stdout))
nuevo |= {"bytes": destino.stat().st_size, "segundos": segundos,
          "publicado": format_datetime(datetime.now(timezone.utc))}

indice = RAIZ / "episodios.json"
lista = json.loads(indice.read_text(encoding="utf-8")) if indice.exists() else []
lista = [nuevo] + [e for e in lista if e["id"] != nuevo["id"]]
lista.sort(key=lambda e: parsedate_to_datetime(e["publicado"]), reverse=True)
lista = lista[:MAXIMO]
indice.write_text(json.dumps(lista, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

vigentes = {f"{e['id']}.mp3" for e in lista}
for viejo in carpeta.glob("*.mp3"):
    if viejo.name not in vigentes:
        viejo.unlink()

esc = lambda t: html.escape(t, quote=True)


def duracion(s):
    return f"{s // 60}:{s % 60:02d}"


def notas(e):
    fuentes = "".join(f'<li><a href="{esc(u)}">{esc(n)}</a></li>' for n, u in e["fuentes"])
    return f"<p>{esc(e['resumen'])}</p><p>Fuentes:</p><ul>{fuentes}</ul>"


items = "".join(f"""
    <item>
      <title>{esc(e['titulo'])}</title>
      <description>{esc(notas(e))}</description>
      <enclosure url="{BASE}/episodios/{e['id']}.mp3" length="{e['bytes']}" type="audio/mpeg"/>
      <guid isPermaLink="false">boletin-{e['id']}</guid>
      <pubDate>{e['publicado']}</pubDate>
      <itunes:duration>{e['segundos']}</itunes:duration>
      <itunes:episodeType>full</itunes:episodeType>
      <itunes:explicit>false</itunes:explicit>
    </item>""" for e in lista)

feed = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{TITULO}</title>
    <link>{BASE}/</link>
    <atom:link href="{BASE}/feed.xml" rel="self" type="application/rss+xml"/>
    <description>{DESCRIPCION}</description>
    <language>es-es</language>
    <lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>
    <itunes:block>Yes</itunes:block>
    <itunes:author>{TITULO}</itunes:author>
    <itunes:type>episodic</itunes:type>
    <itunes:explicit>false</itunes:explicit>
    <itunes:image href="{BASE}/portada.jpg"/>
    <itunes:category text="News"><itunes:category text="Daily News"/></itunes:category>{items}
  </channel>
</rss>
"""
ET.fromstring(feed.encode("utf-8"))  # falla aquí si el XML no es válido
(RAIZ / "feed.xml").write_text(feed, encoding="utf-8")

articulos = "".join(f"""
<article>
<h2>{esc(e['titulo'])}</h2>
<p class="dato">{duracion(e['segundos'])} min</p>
<audio controls preload="none" src="episodios/{e['id']}.mp3"></audio>
<details><summary>Resumen y fuentes</summary>{notas(e)}</details>
</article>""" for e in lista)

(RAIZ / "index.html").write_text(f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>{TITULO}</title>
<link rel="alternate" type="application/rss+xml" title="{TITULO}" href="feed.xml">
<style>
body{{margin:0;background:#F6F1E4;color:#1B2436;font:18px/1.55 system-ui,sans-serif}}
main{{max-width:40rem;margin:0 auto;padding:2rem 1.25rem 4rem}}
header img{{width:9rem;height:9rem;border-radius:1rem;display:block}}
h1{{font-size:2rem;line-height:1.15;margin:1.25rem 0 .5rem}}
h2{{font-size:1.15rem;margin:0}}
article{{border-top:1px solid #1B243633;padding:1.25rem 0}}
.dato{{margin:.15rem 0 .75rem;color:#4A5468;font-size:.95rem}}
audio{{width:100%}}
summary{{cursor:pointer;margin-top:.75rem}}
a{{color:#A8321A;overflow-wrap:anywhere}}
footer{{border-top:1px solid #1B243633;padding-top:1.25rem;color:#4A5468;font-size:.9rem}}
</style>
</head>
<body><main>
<header><img src="portada.jpg" alt=""><h1>{TITULO}</h1><p>{DESCRIPCION}</p>
<p><a href="feed.xml">Dirección para la app de pódcast (RSS)</a></p></header>{articulos}
<footer>Voz: modelo Piper «sharvard», entrenado con el
<a href="https://datashare.ed.ac.uk/handle/10283/574">corpus Sharvard</a>
(<a href="https://creativecommons.org/licenses/by/3.0/">CC BY 3.0</a>).</footer>
</main></body></html>
""", encoding="utf-8")
print(f"{len(lista)} episodio(s) en el feed; último: {lista[0]['id']} ({duracion(segundos)})")
