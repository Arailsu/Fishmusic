"""Imita o yt-dlp nos testes (a URL define o comportamento).

  ok      -> progresso + conversão, sem criar arquivos
  bot     -> erro de "confirm you're not a bot" (código 1)
  lento   -> processo demorado (para testar o cancelamento)
  set     -> cria "Set de Teste.mp3/.jpg/.info.json" com 3 capítulos (usa o ffmpeg)
  semcap  -> igual a "set", mas sem capítulos
  playlist -> baixa 2 itens (mensagens "Downloading item")
"""
import json
import subprocess
import sys
import time
from pathlib import Path

url = sys.argv[-1]


def criar_arquivos(com_capitulos):
    pasta = Path(sys.argv[sys.argv.index("-o") + 1]).parent
    pasta.mkdir(parents=True, exist_ok=True)
    nome = "Set de Teste"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "sine=frequency=440:duration=6", "-b:a", "128k",
                    "-metadata", f"title={nome}", "-metadata", "artist=DJ Teste",
                    str(pasta / f"{nome}.mp3")], check=True)
    if "--write-thumbnail" in sys.argv:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi",
                        "-i", "color=c=red:s=320x180", "-frames:v", "1",
                        str(pasta / f"{nome}.jpg")], check=True)
    info = {"title": nome, "duration": 6, "chapters": [
        {"start_time": 0, "end_time": 2, "title": "Intro: A/B?"},
        {"start_time": 2, "end_time": 4, "title": "Segunda"},
        {"start_time": 4, "end_time": 6, "title": "Final"}] if com_capitulos else None}
    if "--write-info-json" in sys.argv:
        (pasta / f"{nome}.info.json").write_text(json.dumps(info), encoding="utf-8")


if url == "ok":
    print("[youtube] Extracting URL: ok", flush=True)
    for pct in ("  10.0%", "  55.5%", " 100.0%"):
        print(f"PROGRESSO|{pct}|1.50MiB/s|00:03", flush=True)
    print("[ExtractAudio] Destination: Titulo.mp3", flush=True)
elif url in ("set", "semcap"):
    print("PROGRESSO| 100.0%|2.00MiB/s|00:00", flush=True)
    criar_arquivos(com_capitulos=(url == "set"))
    print("[ExtractAudio] Destination: Set de Teste.mp3", flush=True)
elif url == "playlist":
    for n in (1, 2):
        print(f"[download] Downloading item {n} of 2", flush=True)
        print("PROGRESSO|  50.0%|1.00MiB/s|00:01", flush=True)
        print(f"[ExtractAudio] Destination: Musica {n}.mp3", flush=True)
    print("PROGRESSO| 100.0%|1.00MiB/s|00:00", flush=True)
elif url == "bot":
    print("ERROR: [youtube] abc: Sign in to confirm you’re not a bot.", flush=True)
    sys.exit(1)
elif url == "lento":
    print("PROGRESSO|   1.0%|1.00MiB/s|10:00", flush=True)
    time.sleep(60)
