"""
Núcleo do fishmusic (sem interface gráfica).

Localiza o yt-dlp, monta os comandos e executa os processos, avisando a
interface por meio de callbacks. Fica separado da interface para poder ser
testado sem Tkinter.

O yt-dlp é sempre executado como um processo separado:
  - no executável do Windows: bin/yt-dlp.exe (que se atualiza sozinho com -U);
  - rodando com Python: "python -m yt_dlp" (atualizado com pip).
"""

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
from importlib.util import find_spec
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import faixas

WINDOWS = os.name == "nt"
FROZEN = bool(getattr(sys, "frozen", False))  # True dentro do .exe do PyInstaller
PASTA_APP = Path(sys.executable).parent if FROZEN else Path(__file__).resolve().parent
PASTA_BIN = PASTA_APP / "bin"  # yt-dlp, ffmpeg e deno que acompanham o instalador
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

PREFIXO_PROGRESSO = "PROGRESSO|"
BITRATES_VALIDOS = ("320K", "256K", "192K", "128K")
_ITEM = re.compile(r"^\[download\] Downloading item (\d+) of (\d+)")
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def _exe(nome):
    return nome + (".exe" if WINDOWS else "")


def preparar_path():
    """Coloca no PATH as pastas com ffmpeg, deno e yt-dlp que acompanham o app."""
    for pasta in (Path.home() / ".deno" / "bin", PASTA_BIN):
        if pasta.is_dir():
            os.environ["PATH"] = str(pasta) + os.pathsep + os.environ.get("PATH", "")


def _python_para_subprocesso():
    """Python usado para rodar 'python -m ...' (evita pythonw.exe, que não tem saída)."""
    exe = Path(sys.executable)
    if WINDOWS and exe.name.lower() == "pythonw.exe":
        candidato = exe.with_name("python.exe")
        if candidato.is_file():
            return str(candidato)
    return str(exe)


def comando_ytdlp():
    """Comando base para executar o yt-dlp, ou None se ele não for encontrado."""
    exe = PASTA_BIN / _exe("yt-dlp")
    if exe.is_file():
        return [str(exe)]
    if not FROZEN and find_spec("yt_dlp") is not None:
        return [_python_para_subprocesso(), "-m", "yt_dlp"]
    return None


def ffmpeg_embutido():
    return (PASTA_BIN / _exe("ffmpeg")).is_file()


def link_de_playlist(url):
    """True se o link aponta para uma playlist (parâmetro list= ou página /playlist)."""
    try:
        partes = urlparse(url)
    except ValueError:
        return False
    return "list" in parse_qs(partes.query) or partes.path.rstrip("/").endswith("/playlist")


def localizar_ffmpeg():
    """Caminho do ffmpeg (o embutido no app ou o do sistema), ou None."""
    embutido = PASTA_BIN / _exe("ffmpeg")
    if embutido.is_file():
        return str(embutido)
    return shutil.which("ffmpeg")


def montar_comando_download(url, pasta, playlist=False, embutir_capa=True, salvar_capa=True,
                            cookies_navegador=None, cookies_arquivo=None, info_json=False, bitrate="320K"):
    """Monta a linha de comando do yt-dlp para baixar o áudio em MP3 (320 kbps).

    - O arquivo é salvo apenas com o título do vídeo: "<título>.mp3".
    - embutir_capa: grava a miniatura do vídeo dentro do MP3.
    - salvar_capa:  salva a miniatura como "<título>.jpg" ao lado do MP3.
    - bitrate:      qualidade do MP3 (320K, 256K, 192K ou 128K).
    - info_json:    grava "<título>.info.json" (usado para ler os capítulos do vídeo).
    - playlist:     em links de playlist, cada MP3 recebe álbum = nome da playlist e
                    faixa = posição/total (ex.: 3/12), para os players manterem a ordem.
    """
    base = comando_ytdlp()
    if base is None:
        raise FileNotFoundError("yt-dlp não encontrado")

    args = base + [
        "--newline",
        "--progress-template",
        "download:" + PREFIXO_PROGRESSO
        + "%(progress._percent_str)s|%(progress._speed_str)s|%(progress._eta_str)s",
        "-o", str(Path(pasta) / "%(title)s.%(ext)s"),
        "--windows-filenames",  # evita caracteres inválidos em qualquer sistema
        "--yes-playlist" if playlist else "--no-playlist",
        # Melhor áudio disponível, convertido para MP3 na maior taxa (320 kbps)
        "-f", "bestaudio/best",
        "-x", "--audio-format", "mp3",
        "--audio-quality", bitrate if bitrate in BITRATES_VALIDOS else "320K",
        "--embed-metadata",  # grava título e demais dados no MP3
    ]

    # Só em playlists de verdade: em vídeos soltos esses campos não existem
    if playlist and link_de_playlist(url):
        args += [
            "--parse-metadata", "playlist_title:%(meta_album)s",
            "--parse-metadata", "%(playlist_index)s/%(n_entries)s:%(meta_track)s",
        ]

    if embutir_capa:
        args.append("--embed-thumbnail")
    if salvar_capa:
        args.append("--write-thumbnail")
    if embutir_capa or salvar_capa:
        args += ["--convert-thumbnails", "jpg"]  # o YouTube entrega webp; MP3 precisa de jpg

    if info_json:
        args.append("--write-info-json")

    if ffmpeg_embutido():
        args += ["--ffmpeg-location", str(PASTA_BIN)]

    if cookies_arquivo:
        args += ["--cookies", cookies_arquivo]
    elif cookies_navegador:
        args += ["--cookies-from-browser", cookies_navegador]

    args.append(url)
    return args


def comando_atualizacao():
    """Comando para atualizar o yt-dlp, ou None se não for possível."""
    exe = PASTA_BIN / _exe("yt-dlp")
    if exe.is_file():
        return [str(exe), "-U"]
    if not FROZEN:
        return [_python_para_subprocesso(), "-m", "pip", "install", "-U", "yt-dlp[default]"]
    return None


def dica_para_erro(texto):
    """Devolve uma dica em português para erros conhecidos (ou string vazia)."""
    t = texto or ""
    if "Sign in to confirm" in t:
        return ("DICA: 1) clique em \"Atualizar yt-dlp\"; 2) confirme que o Deno está instalado; "
                "3) escolha seu navegador em \"Cookies do navegador\" "
                "(com login feito no YouTube). Veja o README.")
    if "ffmpeg" in t and "not found" in t:
        return "DICA: o ffmpeg não foi encontrado. Instale-o e reabra o programa (veja o README)."
    return ""


class Execucao:
    """Executa um processo e repassa suas linhas de saída por callbacks."""

    def __init__(self, args, ao_log=None, ao_progresso=None):
        self.args = args
        self.ao_log = ao_log or (lambda linha: None)
        self.ao_progresso = ao_progresso or (lambda pct, texto: None)
        self.proc = None
        self.cancelado = False
        self.ultimo_erro = ""
        self._item = None  # (posição, total) quando baixa uma playlist
        self._lock = threading.Lock()

    def rodar(self):
        """Bloqueia até o processo terminar e devolve o código de saída."""
        kwargs = {}
        if WINDOWS:
            kwargs["creationflags"] = CREATE_NO_WINDOW  # sem janela de console piscando
        else:
            kwargs["start_new_session"] = True  # permite encerrar o grupo todo ao cancelar

        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
               "PYTHONUNBUFFERED": "1"}

        with self._lock:
            if self.cancelado:
                return -1
            self.proc = subprocess.Popen(
                self.args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                env=env, **kwargs,
            )

        try:
            for linha in self.proc.stdout:
                self._tratar_linha(_ANSI.sub("", linha).rstrip())
            return self.proc.wait()
        finally:
            self.proc.stdout.close()

    def _tratar_linha(self, linha):
        if not linha:
            return

        item = _ITEM.match(linha)
        if item:
            self._item = (int(item.group(1)), int(item.group(2)))
            self.ao_progresso(None, f"Faixa {self._item[0]}/{self._item[1]} · iniciando...")
            self.ao_log(linha)
            return

        if linha.startswith(PREFIXO_PROGRESSO):
            partes = (linha[len(PREFIXO_PROGRESSO):].split("|") + ["", "", ""])[:3]
            pct_txt, vel, eta = (p.strip() for p in partes)
            try:
                pct = float(pct_txt.rstrip("%"))
            except ValueError:
                pct = None
            prefixo, geral = "", pct
            if self._item:  # em playlists, a barra mostra o progresso de todas as faixas
                n, total = self._item
                prefixo = f"Faixa {n}/{total} · "
                if pct is not None:
                    geral = ((n - 1) * 100 + pct) / total
            self.ao_progresso(geral, f"{prefixo}Baixando... {pct_txt}  |  {vel}  |  falta {eta}")
            return

        if linha.startswith("ERROR"):
            self.ultimo_erro = linha
        if linha.startswith(("[ExtractAudio]", "[ThumbnailsConvertor]", "[EmbedThumbnail]",
                             "[Metadata]", "[Fixup")):
            if self._item:
                n, total = self._item
                self.ao_progresso(n / total * 100,
                                  f"Faixa {n}/{total} · convertendo para MP3 e gravando a capa...")
            else:
                self.ao_progresso(100.0, "Convertendo para MP3 e gravando a capa...")
        self.ao_log(linha)

    def cancelar(self):
        """Encerra o processo (e os filhos, como o ffmpeg)."""
        with self._lock:
            self.cancelado = True
            proc = self.proc
        if proc is None or proc.poll() is not None:
            return
        try:
            if WINDOWS:
                subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                               capture_output=True, creationflags=CREATE_NO_WINDOW)
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except Exception:  # noqa: BLE001
            try:
                proc.terminate()
            except Exception:  # noqa: BLE001
                pass


def _caminho_livre(caminho):
    """Se o arquivo já existe, acrescenta " (2)", " (3)"... ao nome."""
    caminho = Path(caminho)
    candidato, i = caminho, 2
    while candidato.exists():
        candidato = caminho.with_name(f"{caminho.stem} ({i}){caminho.suffix}")
        i += 1
    return candidato


class TarefaDownload:
    """Baixa um link como MP3, opcionalmente dividindo o set em faixas pelos capítulos.

    Tem a mesma interface da Execucao: rodar() (devolve 0 em caso de sucesso),
    cancelar(), cancelado e ultimo_erro. Em caso de sucesso, mensagem_sucesso
    descreve o que foi salvo.
    """

    def __init__(self, url, pasta, playlist=False, embutir_capa=True, salvar_capa=True,
                 dividir=False, manter_completo=False, bitrate="320K",
                 cookies_navegador=None, cookies_arquivo=None,
                 ao_log=None, ao_progresso=None):
        self.url = url
        self.pasta = Path(pasta)
        self.playlist = playlist
        self.embutir_capa = embutir_capa
        self.salvar_capa = salvar_capa
        self.dividir = dividir
        self.manter_completo = manter_completo
        self.bitrate = bitrate
        self.cookies_navegador = cookies_navegador
        self.cookies_arquivo = cookies_arquivo
        self.ao_log = ao_log or (lambda linha: None)
        self.ao_progresso = ao_progresso or (lambda pct, texto: None)

        self.cancelado = False
        self.ultimo_erro = ""
        self.mensagem_sucesso = None
        self.pasta_resultado = self.pasta  # onde ficaram os arquivos (usado por "Abrir pasta")
        self._exec = None
        self._divisor = None
        self._lock = threading.Lock()

    # ---------- API pública ----------
    def rodar(self):
        return self._rodar_com_faixas() if self.dividir else self._rodar_simples()

    def cancelar(self):
        with self._lock:
            self.cancelado = True
            exec_, divisor = self._exec, self._divisor
        if exec_ is not None:
            exec_.cancelar()
        if divisor is not None:
            divisor.cancelar()

    # ---------- Execução ----------
    def _baixar(self, pasta, **opcoes):
        """Roda o yt-dlp gravando em 'pasta'. Devolve o código de saída."""
        args = montar_comando_download(
            self.url, pasta, cookies_navegador=self.cookies_navegador,
            cookies_arquivo=self.cookies_arquivo, bitrate=self.bitrate, **opcoes)
        with self._lock:
            self._exec = Execucao(args, ao_log=self.ao_log, ao_progresso=self.ao_progresso)
            if self.cancelado:
                self._exec.cancelado = True
        codigo = self._exec.rodar()
        self.ultimo_erro = self._exec.ultimo_erro
        return codigo

    def _rodar_simples(self):
        return self._baixar(self.pasta, playlist=self.playlist,
                            embutir_capa=self.embutir_capa, salvar_capa=self.salvar_capa)

    def _rodar_com_faixas(self):
        self.pasta.mkdir(parents=True, exist_ok=True)
        # O set completo é baixado numa pasta temporária dentro do destino
        tmp = Path(tempfile.mkdtemp(prefix=".baixando_set_", dir=self.pasta))
        try:
            codigo = self._baixar(
                tmp, playlist=False, info_json=True, embutir_capa=self.embutir_capa,
                salvar_capa=self.embutir_capa or self.salvar_capa)  # o .jpg é a fonte da capa das faixas
            if self.cancelado:
                return -1
            if codigo != 0:
                return codigo
            return self._dividir(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _dividir(self, tmp):
        mp3s = sorted(tmp.glob("*.mp3"))
        if not mp3s:
            self.ultimo_erro = "ERROR: o MP3 não foi encontrado depois do download."
            return 1
        mp3 = mp3s[0]
        capa = next(iter(sorted(tmp.glob("*.jpg"))), None)

        titulo, capitulos = "", []
        for arquivo_json in sorted(tmp.glob("*.info.json")):
            try:
                titulo, capitulos = faixas.ler_capitulos(arquivo_json)
            except (OSError, ValueError) as e:
                self.ao_log(f"[Faixas] não foi possível ler os capítulos: {e}")
            break

        # Sem capítulos: salva o set inteiro, como um download comum
        if len(capitulos) < 2:
            destino = _caminho_livre(self.pasta / mp3.name)
            shutil.move(str(mp3), str(destino))
            if self.salvar_capa and capa:
                shutil.move(str(capa), str(_caminho_livre(self.pasta / (destino.stem + ".jpg"))))
            self.mensagem_sucesso = ("Este vídeo não tem capítulos, então o set foi salvo "
                                     "como um único MP3.")
            return 0

        ffmpeg = localizar_ffmpeg()
        if ffmpeg is None:
            self.ultimo_erro = "ERROR: ffmpeg not found (necessário para dividir em faixas)."
            self._guardar_completo(mp3)
            return 1

        if self.embutir_capa and capa is None:
            self.ao_log("[Faixas] capa não encontrada: as faixas serão criadas sem capa.")

        pasta_faixas = self.pasta / faixas.nome_seguro(titulo or mp3.stem)
        divisor = faixas.Divisor(ffmpeg, ao_log=self.ao_log, ao_progresso=self.ao_progresso)
        with self._lock:
            self._divisor = divisor
            if self.cancelado:
                divisor.cancelado = True

        try:
            criadas = divisor.dividir(mp3, capitulos, pasta_faixas, album=titulo,
                                      capa=capa if self.embutir_capa else None)
        except faixas.ErroDivisao as e:
            self.ultimo_erro = f"ERROR: {e}"
            self._guardar_completo(mp3)  # não perde o download
            return 1

        if self.cancelado:  # remove o que foi criado pela metade
            for arq in criadas:
                arq.unlink(missing_ok=True)
            try:
                pasta_faixas.rmdir()
            except OSError:
                pass
            return -1

        if self.salvar_capa and capa:
            shutil.copy2(str(capa), str(pasta_faixas / (faixas.nome_seguro(titulo or mp3.stem) + ".jpg")))
        if self.manter_completo:
            shutil.move(str(mp3), str(_caminho_livre(self.pasta / mp3.name)))

        self.pasta_resultado = pasta_faixas
        self.mensagem_sucesso = f"{len(criadas)} faixas salvas em: {pasta_faixas}"
        if self.manter_completo:
            self.mensagem_sucesso += " (o arquivo completo também foi mantido)"
        return 0

    def _guardar_completo(self, mp3):
        """Em caso de falha ao dividir, mantém o set inteiro para não perder o download."""
        destino = _caminho_livre(self.pasta / mp3.name)
        shutil.move(str(mp3), str(destino))
        self.ao_log(f"[Faixas] o set completo foi salvo em: {destino}")

