"""
Divisão de um MP3 em faixas a partir dos capítulos do vídeo (sem interface gráfica).

Os capítulos vêm do arquivo .info.json gravado pelo yt-dlp. O corte é feito com o
ffmpeg sem reconverter o áudio (rápido e sem perda), e cada faixa recebe:
  - nome de arquivo = título do capítulo;
  - tags: título, número da faixa e álbum (título do set);
  - a capa do vídeo, quando informada.
"""

import json
import os
import re
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

WINDOWS = os.name == "nt"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

_RESERVADOS = {"CON", "PRN", "AUX", "NUL",
               *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


class ErroDivisao(Exception):
    """Falha ao dividir o MP3 em faixas."""


@dataclass
class Capitulo:
    inicio: float  # segundos
    fim: float     # segundos
    titulo: str


def nome_seguro(texto, limite=150):
    """Transforma um título em nome de arquivo válido no Windows e no Linux."""
    nome = re.sub(r"[/\\:]", "-", texto or "")
    nome = re.sub(r'[<>"|?*\x00-\x1f]', "", nome)
    nome = re.sub(r"\s+", " ", nome).strip().rstrip(". ")
    if not nome:
        nome = "faixa"
    if nome.split(".")[0].upper() in _RESERVADOS:
        nome = "_" + nome
    return nome[:limite].rstrip(". ") or "faixa"


def nome_unico(nome, usados):
    """Evita nomes repetidos (sem diferenciar maiúsculas de minúsculas)."""
    candidato, i = nome, 2
    while candidato.lower() in usados:
        candidato = f"{nome} ({i})"
        i += 1
    usados.add(candidato.lower())
    return candidato


def ler_capitulos(caminho_json):
    """Lê o .info.json do yt-dlp e devolve (título do vídeo, lista de Capitulo)."""
    dados = json.loads(Path(caminho_json).read_text(encoding="utf-8"))
    titulo = dados.get("title") or ""
    duracao = dados.get("duration")

    capitulos = []
    for i, c in enumerate(dados.get("chapters") or [], 1):
        inicio = float(c.get("start_time") or 0)
        fim = c.get("end_time")
        fim = float(fim) if fim is not None else (float(duracao) if duracao else None)
        if fim is None or fim <= inicio:
            continue
        capitulos.append(Capitulo(inicio, fim, (c.get("title") or "").strip() or f"Faixa {i}"))
    return titulo, capitulos


def comando_corte(ffmpeg, mp3, saida, capitulo, numero, total, album, capa=None):
    """Monta o comando do ffmpeg que extrai um capítulo e grava as tags."""
    args = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-ss", f"{capitulo.inicio:.3f}", "-i", str(mp3)]
    if capa:
        args += ["-i", str(capa)]
    args += ["-t", f"{capitulo.fim - capitulo.inicio:.3f}", "-map", "0:a", "-map_chapters", "-1"]
    if capa:
        args += ["-map", "1:v", "-c:v", "copy",
                 "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
    args += ["-c:a", "copy", "-id3v2_version", "3",
             "-metadata", f"title={capitulo.titulo}",
             "-metadata", f"track={numero}/{total}",
             "-metadata", f"album={album}",
             str(saida)]
    return args


class Divisor:
    """Corta o MP3 em faixas, uma por capítulo."""

    def __init__(self, ffmpeg, ao_log=None, ao_progresso=None):
        self.ffmpeg = ffmpeg
        self.ao_log = ao_log or (lambda linha: None)
        self.ao_progresso = ao_progresso or (lambda pct, texto: None)
        self.cancelado = False
        self._proc = None
        self._lock = threading.Lock()

    def dividir(self, mp3, capitulos, pasta_saida, album="", capa=None):
        """Cria as faixas em pasta_saida e devolve a lista de arquivos criados.

        Se for cancelado no meio, devolve apenas as faixas já criadas.
        """
        pasta_saida = Path(pasta_saida)
        pasta_saida.mkdir(parents=True, exist_ok=True)
        total = len(capitulos)
        usados, criados = set(), []

        for numero, cap in enumerate(capitulos, 1):
            if self.cancelado:
                break
            nome = nome_unico(nome_seguro(cap.titulo), usados)
            destino = pasta_saida / f"{nome}.mp3"
            codigo, saida = self._rodar(
                comando_corte(self.ffmpeg, mp3, destino, cap, numero, total, album, capa))
            if self.cancelado:
                destino.unlink(missing_ok=True)  # faixa incompleta
                break
            if codigo != 0:
                raise ErroDivisao(f'ffmpeg falhou na faixa {numero} ("{cap.titulo}"): '
                                  f"{saida.strip()[-300:]}")
            criados.append(destino)
            self.ao_log(f"[Faixas] {numero}/{total}: {destino.name}")
            self.ao_progresso(numero / total * 100, f"Dividindo em faixas... {numero}/{total}")
        return criados

    def _rodar(self, args):
        kwargs = {"creationflags": CREATE_NO_WINDOW} if WINDOWS else {}
        with self._lock:
            if self.cancelado:
                return -1, ""
            self._proc = subprocess.Popen(
                args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace", **kwargs)
            proc = self._proc
        saida, _ = proc.communicate()
        return proc.returncode, saida or ""

    def cancelar(self):
        with self._lock:
            self.cancelado = True
            proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:  # noqa: BLE001
                pass
