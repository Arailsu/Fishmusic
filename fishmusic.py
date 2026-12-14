#!/usr/bin/env python3
"""
fishmusic - baixe músicas do YouTube em MP3 (Tkinter + yt-dlp)

  - MP3 em alta qualidade, arquivo salvo só com o título e capa do vídeo
  - várias abas: cada uma baixa uma música, playlist ou set ao mesmo tempo
  - sets podem ser divididos em faixas pelos capítulos do vídeo
  - as configurações da última vez que você usou ficam salvas

Instalação:
    Windows (instalador):   baixe o fishmusic-Setup-x.y.z.exe em Releases
    Windows (com Python):   dê dois cliques em instalar_windows.bat
    Linux (Debian/Ubuntu):  bash instalar.sh

Executar:
    python fishmusic.py

Use apenas para conteúdo seu, de domínio público, com licença que permita
o download, ou conforme permitido pelos termos de uso do YouTube.
"""

import os
import queue
import re
import shutil
import subprocess
import sys
import threading

# Em um .exe "windowed" (PyInstaller) não existem stdout/stderr
for _nome in ("stdout", "stderr"):
    if getattr(sys, _nome) is None:
        setattr(sys, _nome, open(os.devnull, "w"))

import tkinter as tk  # noqa: E402
import tkinter.font as tkfont  # noqa: E402
from pathlib import Path  # noqa: E402
from tkinter import filedialog, messagebox, ttk  # noqa: E402

import configuracao  # noqa: E402
import tema  # noqa: E402
import widgets  # noqa: E402
import ytdlp_core as core  # noqa: E402

core.preparar_path()

NOME_APP = "fishmusic"
MAX_ABAS = 12
PASTA_RECURSOS = Path(getattr(sys, "_MEIPASS", core.PASTA_APP))


# ---------------------------------------------------------------- utilidades
def criar_fontes(raiz):
    disponiveis = set(tkfont.families(raiz))
    familia = next((n for n in ("Segoe UI", "Inter", "Ubuntu", "Helvetica Neue", "DejaVu Sans",
                                "Helvetica", "Arial") if n in disponiveis), "TkDefaultFont")
    mono = next((n for n in ("Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Courier New")
                 if n in disponiveis), "TkFixedFont")
    return {
        "normal": (familia, 10),
        "negrito": (familia, 10, "bold"),
        "pequena": (familia, 9),
        "grande": (familia, 13, "bold"),
        "titulo": (familia, 26, "bold"),
        "mono": (mono, 9),
        "medidor": tkfont.Font(root=raiz, family=familia, size=26, weight="bold"),
    }


def aplicar_estilo(raiz, fontes):
    """Estilo roxo/laranja para os widgets ttk (lista suspensa e barra de rolagem)."""
    estilo = ttk.Style(raiz)
    try:
        estilo.theme_use("clam")
    except tk.TclError:
        pass
    estilo.configure("Fish.TCombobox", fieldbackground=tema.CAMPO, background=tema.ROXO_PROFUNDO,
                     foreground=tema.TEXTO, arrowcolor=tema.LARANJA_CLARO, bordercolor=tema.BORDA,
                     lightcolor=tema.CAMPO, darkcolor=tema.CAMPO, selectbackground=tema.CAMPO,
                     selectforeground=tema.TEXTO, padding=6)
    estilo.map("Fish.TCombobox",
               fieldbackground=[("readonly", tema.CAMPO)], foreground=[("readonly", tema.TEXTO)],
               selectbackground=[("readonly", tema.CAMPO)], selectforeground=[("readonly", tema.TEXTO)],
               background=[("active", tema.ROXO)])
    estilo.configure("Fish.Vertical.TScrollbar", troughcolor=tema.CAMPO_LOG,
                     background=tema.ROXO_PROFUNDO, bordercolor=tema.CAMPO_LOG,
                     arrowcolor=tema.LARANJA_CLARO, lightcolor=tema.ROXO_PROFUNDO,
                     darkcolor=tema.ROXO_PROFUNDO)
    estilo.map("Fish.Vertical.TScrollbar", background=[("active", tema.ROXO)])
    raiz.option_add("*TCombobox*Listbox.background", tema.CAMPO)
    raiz.option_add("*TCombobox*Listbox.foreground", tema.TEXTO)
    raiz.option_add("*TCombobox*Listbox.selectBackground", tema.LARANJA)
    raiz.option_add("*TCombobox*Listbox.selectForeground", tema.TEXTO)


def criar_checkbox(master, texto, variavel, fontes, comando=None):
    return tk.Checkbutton(master, text=texto, variable=variavel, command=comando, bg=tema.PAINEL,
                          fg=tema.TEXTO, activebackground=tema.PAINEL,
                          activeforeground=tema.LARANJA_CLARO, selectcolor=tema.CAMPO,
                          disabledforeground=tema.TEXTO_APAGADO, font=fontes["normal"],
                          highlightthickness=0, bd=0, cursor="hand2", anchor="w")


def criar_entrada(master, variavel, fontes):
    return tk.Entry(master, textvariable=variavel, bg=tema.CAMPO, fg=tema.TEXTO,
                    insertbackground=tema.LARANJA_CLARO, readonlybackground=tema.CAMPO,
                    disabledforeground=tema.TEXTO_APAGADO, relief="flat", font=fontes["normal"],
                    highlightthickness=2, highlightbackground=tema.BORDA,
                    highlightcolor=tema.LARANJA)


def abrir_pasta(pasta, pai=None):
    """Abre a pasta no explorador de arquivos do sistema."""
    pasta = Path(pasta)
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(pasta))  # noqa: S606
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(pasta)])
        else:
            subprocess.Popen(["xdg-open", str(pasta)])
    except Exception as e:  # noqa: BLE001
        messagebox.showerror(NOME_APP, f"Não foi possível abrir a pasta:\n{e}", parent=pai)


# ---------------------------------------------------------------- barra de abas
class BarraAbas(tk.Frame):
    INATIVA = "#26093f"
    ATIVA = "#3b1572"
    CORES_ESTADO = {
        "ocioso": tema.TEXTO_APAGADO, "baixando": tema.LARANJA_CLARO, "concluido": tema.VERDE,
        "erro": tema.VERMELHO, "cancelado": tema.TEXTO_APAGADO,
    }

    def __init__(self, master, fontes, ao_selecionar, ao_fechar, ao_nova):
        super().__init__(master, bg=tema.FUNDO)
        self.fontes = fontes
        self.ao_selecionar = ao_selecionar
        self.ao_fechar = ao_fechar
        self.abas = {}       # pagina -> widgets da aba
        self.titulos = {}    # pagina -> título completo
        self.ativa = None

        self.btn_nova = tk.Label(self, text="+  Nova aba", bg=tema.FUNDO, fg=tema.LARANJA_CLARO,
                                 font=fontes["negrito"], cursor="hand2", padx=14, pady=10)
        self.btn_nova.pack(side="right")
        self.btn_nova.bind("<Button-1>", lambda _e: ao_nova())
        self.btn_nova.bind("<Enter>", lambda _e: self.btn_nova.configure(fg=tema.TEXTO))
        self.btn_nova.bind("<Leave>", lambda _e: self.btn_nova.configure(fg=tema.LARANJA_CLARO))

    def _curto(self, titulo):
        limite = max(8, 28 - 2 * len(self.abas))
        return titulo if len(titulo) <= limite else titulo[:limite - 1] + "…"

    def adicionar(self, chave, titulo):
        f = self.fontes
        quadro = tk.Frame(self, bg=self.INATIVA, cursor="hand2")
        quadro.pack(side="left", padx=(0, 4))
        faixa = tk.Frame(quadro, height=3, bg=self.INATIVA)
        faixa.pack(side="bottom", fill="x")
        ponto = tk.Label(quadro, text="●", bg=self.INATIVA, fg=self.CORES_ESTADO["ocioso"],
                         font=f["pequena"])
        ponto.pack(side="left", padx=(10, 4), pady=(9, 6))
        rotulo = tk.Label(quadro, text="", bg=self.INATIVA, fg=tema.TEXTO, font=f["negrito"])
        rotulo.pack(side="left", pady=(9, 6))
        fechar = tk.Label(quadro, text="✕", bg=self.INATIVA, fg=tema.TEXTO_SUAVE, font=f["pequena"],
                          cursor="hand2")
        fechar.pack(side="left", padx=(8, 10), pady=(9, 6))
        for w in (quadro, ponto, rotulo):
            w.bind("<Button-1>", lambda _e, k=chave: self.ao_selecionar(k))
        fechar.bind("<Button-1>", lambda _e, k=chave: self.ao_fechar(k))
        fechar.bind("<Enter>", lambda _e, w=fechar: w.configure(fg=tema.LARANJA_CLARO))
        fechar.bind("<Leave>", lambda _e, w=fechar: w.configure(fg=tema.TEXTO_SUAVE))

        self.abas[chave] = {"quadro": quadro, "faixa": faixa, "ponto": ponto,
                            "rotulo": rotulo, "fechar": fechar}
        self.titulos[chave] = titulo
        self._reaplicar_titulos()
        self._pintar(chave)

    def remover(self, chave):
        self.abas.pop(chave)["quadro"].destroy()
        self.titulos.pop(chave, None)
        if self.ativa is chave:
            self.ativa = None
        self._reaplicar_titulos()

    def selecionar(self, chave):
        anterior, self.ativa = self.ativa, chave
        if anterior in self.abas:
            self._pintar(anterior)
        self._pintar(chave)

    def atualizar(self, chave, titulo=None, estado=None):
        if chave not in self.abas:
            return
        if titulo is not None:
            self.titulos[chave] = titulo
            self.abas[chave]["rotulo"].configure(text=self._curto(titulo))
        if estado is not None:
            self.abas[chave]["ponto"].configure(fg=self.CORES_ESTADO.get(estado, tema.TEXTO_APAGADO))

    def _reaplicar_titulos(self):
        for chave, titulo in self.titulos.items():
            self.abas[chave]["rotulo"].configure(text=self._curto(titulo))

    def _pintar(self, chave):
        if chave not in self.abas:
            return
        w = self.abas[chave]
        ativa = chave is self.ativa
        fundo = self.ATIVA if ativa else self.INATIVA
        for nome in ("quadro", "ponto", "rotulo", "fechar"):
            w[nome].configure(bg=fundo)
        w["faixa"].configure(bg=tema.LARANJA if ativa else fundo)


# ---------------------------------------------------------------- página de download (uma aba)
class PaginaDownload(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=tema.FUNDO)
        self.app = app
        self.fontes = app.fontes
        self.tarefa = None
        self.thread = None
        self.ocupada = False
        self.encerrada = False
        self.estado = "ocioso"
        self.pasta_resultado = None

        cfg = app.cfg
        self.var_url = tk.StringVar()
        self.var_playlist = tk.BooleanVar(value=cfg["ultima_playlist"])
        self.var_dividir = tk.BooleanVar(value=cfg["ultimo_dividir"])
        self.var_manter = tk.BooleanVar(value=cfg["ultimo_manter_completo"])
        self.var_status = tk.StringVar(value="Pronto para baixar.")
        self._montar()
        self._atualizar_controles()
        self.atualizar_resumo()

    # ---- interface ----
    def _montar(self):
        f = self.fontes
        cartao = tk.Frame(self, bg=tema.PAINEL, highlightbackground=tema.BORDA, highlightthickness=1)
        cartao.pack(fill="both", expand=True, padx=18, pady=(14, 6))
        corpo = tk.Frame(cartao, bg=tema.PAINEL)
        corpo.pack(fill="both", expand=True, padx=22, pady=18)

        tk.Label(corpo, text="Link do YouTube", bg=tema.PAINEL, fg=tema.TEXTO,
                 font=f["grande"]).pack(anchor="w")
        tk.Label(corpo, text="Cole o link de uma música, de uma playlist ou de um set (mix longo).",
                 bg=tema.PAINEL, fg=tema.TEXTO_SUAVE, font=f["pequena"]).pack(anchor="w", pady=(0, 8))

        linha = tk.Frame(corpo, bg=tema.PAINEL)
        linha.pack(fill="x")
        self.entrada = criar_entrada(linha, self.var_url, f)
        self.entrada.pack(side="left", fill="x", expand=True, ipady=8)
        self.entrada.bind("<Return>", lambda _e: self.baixar())
        self.btn_colar = widgets.BotaoDegrade(linha, "Colar", self.colar, paradas=tema.DEGRADE_ROXO,
                                              largura=84, altura=38, fonte=f["negrito"])
        self.btn_colar.pack(side="left", padx=(10, 0))

        opcoes = tk.Frame(corpo, bg=tema.PAINEL)
        opcoes.pack(fill="x", pady=(14, 0))
        self.chk_playlist = criar_checkbox(opcoes, "Baixar playlist inteira", self.var_playlist, f,
                                           self._atualizar_controles)
        self.chk_playlist.pack(side="left", padx=(0, 22))
        self.chk_dividir = criar_checkbox(opcoes, "Dividir em faixas (capítulos do vídeo)",
                                          self.var_dividir, f, self._atualizar_controles)
        self.chk_dividir.pack(side="left", padx=(0, 22))
        self.chk_manter = criar_checkbox(opcoes, "Manter também o arquivo completo", self.var_manter, f)
        self.chk_manter.pack(side="left")

        self.lbl_dica = tk.Label(corpo, text="", bg=tema.PAINEL, fg=tema.TEXTO_SUAVE,
                                 font=f["pequena"], justify="left", anchor="w", wraplength=640)
        self.lbl_dica.pack(fill="x", pady=(6, 0))
        self.lbl_resumo = tk.Label(corpo, text="", bg=tema.PAINEL, fg=tema.TEXTO_APAGADO,
                                   font=f["pequena"], justify="left", anchor="w", wraplength=640)
        self.lbl_resumo.pack(fill="x", pady=(2, 0))

        botoes = tk.Frame(corpo, bg=tema.PAINEL)
        botoes.pack(fill="x", pady=(14, 12))
        self.btn_baixar = widgets.BotaoDegrade(botoes, "⬇  Baixar MP3", self.baixar,
                                               paradas=tema.DEGRADE_LARANJA, largura=176, altura=46,
                                               fonte=f["grande"])
        self.btn_baixar.pack(side="left")
        self.btn_cancelar = widgets.BotaoDegrade(botoes, "Cancelar", self.cancelar,
                                                 paradas=tema.DEGRADE_ROXO, largura=120, altura=46,
                                                 fonte=f["negrito"])
        self.btn_cancelar.pack(side="left", padx=(10, 0))
        self.btn_pasta = widgets.BotaoDegrade(botoes, "Abrir pasta", self.abrir_pasta,
                                              paradas=tema.DEGRADE_ROXO, largura=132, altura=46,
                                              fonte=f["negrito"])
        self.btn_pasta.pack(side="left", padx=(10, 0))

        self.barra = widgets.BarraProgresso(corpo, altura=16)
        self.barra.pack(fill="x")
        self.lbl_status = tk.Label(corpo, textvariable=self.var_status, bg=tema.PAINEL,
                                   fg=tema.TEXTO_SUAVE, font=f["normal"], anchor="w",
                                   justify="left", wraplength=640)
        self.lbl_status.pack(fill="x", pady=(8, 8))

        quadro_log = tk.Frame(corpo, bg=tema.CAMPO_LOG, highlightbackground=tema.BORDA,
                              highlightthickness=1)
        quadro_log.pack(fill="both", expand=True)
        rolagem = ttk.Scrollbar(quadro_log, orient="vertical", style="Fish.Vertical.TScrollbar")
        rolagem.pack(side="right", fill="y")
        self.log = tk.Text(quadro_log, height=7, bg=tema.CAMPO_LOG, fg=tema.TEXTO_SUAVE,
                           insertbackground=tema.LARANJA_CLARO, relief="flat", wrap="word",
                           state="disabled", font=f["mono"], padx=10, pady=8, highlightthickness=0,
                           yscrollcommand=rolagem.set)
        self.log.pack(side="left", fill="both", expand=True)
        rolagem.configure(command=self.log.yview)

    def focar(self):
        self.entrada.focus_set()

    def _atualizar_controles(self):
        ocupada = self.ocupada
        dividir = self.var_dividir.get()
        self.chk_dividir.configure(state="disabled" if ocupada else "normal")
        self.chk_playlist.configure(state="disabled" if ocupada or dividir else "normal")
        self.chk_manter.configure(state="disabled" if ocupada or not dividir else "normal")
        self.entrada.configure(state="readonly" if ocupada else "normal")
        self.btn_baixar.habilitar(not ocupada)
        self.btn_colar.habilitar(not ocupada)
        self.btn_cancelar.habilitar(ocupada)
        if dividir:
            dica = ("Set: um MP3 por capítulo do vídeo, dentro de uma pasta com o nome do set "
                    "(álbum = título do set, faixas numeradas).")
        elif self.var_playlist.get():
            dica = ("Playlist: cada vídeo vira um MP3 (álbum = nome da playlist, faixas numeradas "
                    "na ordem da playlist).")
        else:
            dica = "Música única: salva \"Título.mp3\" com a capa do vídeo."
        self.lbl_dica.configure(text=dica)

    def atualizar_resumo(self):
        cfg = self.app.cfg
        self.lbl_resumo.configure(
            text=f"Salvando em  {cfg['pasta_destino']}   ·   MP3 {configuracao.BITRATES[cfg['bitrate']]}")

    def _log(self, texto):
        self.log.configure(state="normal")
        self.log.insert("end", texto + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _definir_estado(self, estado):
        self.estado = estado
        self.app.barra_abas.atualizar(self, estado=estado)
        cor = {"erro": tema.VERMELHO, "concluido": tema.VERDE}.get(estado, tema.TEXTO_SUAVE)
        self.lbl_status.configure(fg=cor)

    # ---- ações ----
    def colar(self):
        try:
            texto = self.clipboard_get()
        except tk.TclError:
            return
        self.var_url.set(texto.strip())
        self.entrada.icursor("end")

    def baixar(self):
        if self.ocupada:
            return
        app = self.app
        url = self.var_url.get().strip()
        if not url.startswith(("http://", "https://")):
            messagebox.showwarning(NOME_APP, "Cole um link válido do YouTube.", parent=app)
            return
        if core.comando_ytdlp() is None:
            messagebox.showerror(NOME_APP, "O yt-dlp não foi encontrado.\nAbra as Configurações e "
                                 "clique em \"Atualizar yt-dlp\".", parent=app)
            return
        dividir = self.var_dividir.get()
        if dividir and core.localizar_ffmpeg() is None:
            messagebox.showerror(NOME_APP, "Para dividir em faixas é preciso ter o ffmpeg "
                                 "instalado (veja o README).", parent=app)
            return

        cfg = app.cfg
        pasta = Path(cfg["pasta_destino"]).expanduser()
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            messagebox.showerror(NOME_APP, f"Não foi possível usar a pasta de destino:\n{e}", parent=app)
            return

        # Lembra as opções desta aba para as próximas
        cfg.update(ultima_playlist=self.var_playlist.get(), ultimo_dividir=dividir,
                   ultimo_manter_completo=self.var_manter.get())
        app.salvar_config()

        navegador = cfg["cookies_navegador"]
        fila = app.fila
        self.tarefa = core.TarefaDownload(
            url, pasta,
            playlist=self.var_playlist.get(),
            embutir_capa=cfg["embutir_capa"],
            salvar_capa=cfg["salvar_capa"],
            dividir=dividir,
            manter_completo=self.var_manter.get(),
            bitrate=cfg["bitrate"],
            cookies_navegador=None if navegador == "Nenhum" else navegador,
            cookies_arquivo=cfg["cookies_arquivo"].strip() or None,
            ao_log=lambda linha: fila.put((self, "log", linha)),
            ao_progresso=lambda pct, texto: fila.put((self, "progresso", pct, texto)),
        )
        self.pasta_resultado = pasta
        self.barra.definir(0)
        self.var_status.set("Iniciando...")
        self._log(f"Iniciando: {url}")
        self.ocupada = True
        self._definir_estado("baixando")
        self._atualizar_controles()
        app.atualizar_rodape()

        self.thread = threading.Thread(target=self._trabalho, args=(self.tarefa,), daemon=True)
        self.thread.start()

    def _trabalho(self, tarefa):
        fila = self.app.fila
        try:
            codigo = tarefa.rodar()
        except Exception as e:  # noqa: BLE001
            fila.put((self, "erro", f"Não foi possível executar o download: {e}"))
            return
        if tarefa.cancelado:
            fila.put((self, "cancelado"))
        elif codigo == 0:
            fila.put((self, "fim", tarefa.mensagem_sucesso or "Download concluído!",
                      tarefa.pasta_resultado))
        else:
            msg = tarefa.ultimo_erro or f"O download terminou com código {codigo}."
            dica = core.dica_para_erro(msg)
            fila.put((self, "erro", msg + (f"\n\n{dica}" if dica else "")))

    def cancelar(self):
        if self.tarefa is not None and self.ocupada:
            self.var_status.set("Cancelando...")
            self.tarefa.cancelar()

    def abrir_pasta(self):
        abrir_pasta(self.pasta_resultado or Path(self.app.cfg["pasta_destino"]).expanduser(), self.app)

    def encerrar(self):
        """Chamado ao fechar a aba ou o app: cancela o que estiver em andamento."""
        self.encerrada = True
        if self.tarefa is not None and self.ocupada:
            self.tarefa.cancelar()

    # ---- mensagens vindas da thread de download (processadas pela interface) ----
    def receber(self, tipo, *dados):
        if self.encerrada:
            return
        if tipo == "log":
            self._log(dados[0])
            achou = re.search(r"Destination: (.+)$", dados[0])
            if achou and Path(achou.group(1)).stem:
                self.app.barra_abas.atualizar(self, titulo=Path(achou.group(1)).stem)
        elif tipo == "progresso":
            pct, texto = dados
            if pct is not None:
                self.barra.definir(pct)
            self.var_status.set(texto)
        elif tipo == "fim":
            mensagem, pasta = dados
            self.barra.definir(100)
            self.var_status.set(mensagem)
            self._log("✔ " + mensagem)
            self.pasta_resultado = pasta
            self._terminar("concluido")
        elif tipo == "erro":
            self.var_status.set("Falhou. Veja os detalhes no registro abaixo.")
            self._log("✘ " + dados[0])
            self._terminar("erro")
        elif tipo == "cancelado":
            self.var_status.set("Cancelado.")
            self._log("Cancelado pelo usuário.")
            self._terminar("cancelado")

    def _terminar(self, estado):
        self.ocupada = False
        self._definir_estado(estado)
        self._atualizar_controles()
        self.app.atualizar_rodape()


# ---------------------------------------------------------------- janela de configurações
class JanelaConfiguracoes(tk.Toplevel):
    LARGURA, ALTURA = 640, 700

    def __init__(self, app):
        super().__init__(app, bg=tema.FUNDO)
        self.app = app
        cfg = app.cfg
        self.title(f"{NOME_APP} · Configurações")
        self.transient(app)
        self.resizable(False, False)
        self.geometry(self._geometria())
        if getattr(app, "_icone", None) is not None:
            try:
                self.iconphoto(False, app._icone)
            except tk.TclError:
                pass

        self.var_pasta = tk.StringVar(value=cfg["pasta_destino"])
        self.var_bitrate = tk.StringVar(value=configuracao.BITRATES[cfg["bitrate"]])
        self.var_embutir = tk.BooleanVar(value=cfg["embutir_capa"])
        self.var_salvar = tk.BooleanVar(value=cfg["salvar_capa"])
        self.var_nav = tk.StringVar(value=cfg["cookies_navegador"])
        self.var_cookies = tk.StringVar(value=cfg["cookies_arquivo"])
        self.var_update = tk.StringVar(value="")
        self._atualizando = False

        self._montar()
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.after(80, self._prender)

    def _geometria(self):
        app = self.app
        x = app.winfo_x() + max((app.winfo_width() - self.LARGURA) // 2, 0)
        y = app.winfo_y() + max((app.winfo_height() - self.ALTURA) // 2, 0)
        return f"{self.LARGURA}x{self.ALTURA}+{x}+{y}"

    def _prender(self):
        try:
            self.grab_set()  # torna a janela modal
        except tk.TclError:
            pass

    def _secao(self, titulo):
        cartao = tk.Frame(self._corpo, bg=tema.PAINEL, highlightbackground=tema.BORDA,
                          highlightthickness=1)
        cartao.pack(fill="x", pady=(0, 10))
        interno = tk.Frame(cartao, bg=tema.PAINEL)
        interno.pack(fill="x", padx=14, pady=10)
        tk.Label(interno, text=titulo, bg=tema.PAINEL, fg=tema.LARANJA_CLARO,
                 font=self.app.fontes["negrito"]).pack(anchor="w", pady=(0, 6))
        return interno

    def _montar(self):
        f = self.app.fontes
        tk.Label(self, text="⚙  Configurações", bg=tema.FUNDO, fg=tema.TEXTO,
                 font=f["grande"]).pack(anchor="w", padx=24, pady=(16, 6))
        widgets.LinhaDegrade(self, altura=3).pack(fill="x", padx=24)

        botoes = tk.Frame(self, bg=tema.FUNDO)
        botoes.pack(side="bottom", fill="x", padx=24, pady=14)
        widgets.BotaoDegrade(botoes, "Salvar", self.salvar, paradas=tema.DEGRADE_LARANJA,
                             largura=140, altura=44, fonte=f["grande"],
                             fundo=tema.FUNDO).pack(side="right")
        widgets.BotaoDegrade(botoes, "Cancelar", self.destroy, paradas=tema.DEGRADE_ROXO,
                             largura=120, altura=44, fonte=f["negrito"],
                             fundo=tema.FUNDO).pack(side="right", padx=(0, 10))

        self._corpo = tk.Frame(self, bg=tema.FUNDO)
        self._corpo.pack(fill="both", expand=True, padx=24, pady=(14, 0))

        # Pasta de destino
        s = self._secao("Pasta de destino")
        linha = tk.Frame(s, bg=tema.PAINEL)
        linha.pack(fill="x")
        criar_entrada(linha, self.var_pasta, f).pack(side="left", fill="x", expand=True, ipady=6)
        widgets.BotaoDegrade(linha, "Escolher...", self.escolher_pasta, paradas=tema.DEGRADE_ROXO,
                             largura=110, altura=34, fonte=f["negrito"]).pack(side="left", padx=(10, 0))

        # Arquivo MP3
        s = self._secao("Arquivo MP3")
        linha = tk.Frame(s, bg=tema.PAINEL)
        linha.pack(fill="x", pady=(0, 6))
        tk.Label(linha, text="Qualidade", bg=tema.PAINEL, fg=tema.TEXTO,
                 font=f["normal"]).pack(side="left", padx=(0, 12))
        ttk.Combobox(linha, textvariable=self.var_bitrate, values=list(configuracao.BITRATES.values()),
                     state="readonly", width=22, style="Fish.TCombobox",
                     font=f["normal"]).pack(side="left")
        criar_checkbox(s, "Embutir a capa do vídeo dentro do MP3", self.var_embutir, f).pack(anchor="w")
        criar_checkbox(s, "Salvar também a capa como imagem (.jpg) ao lado do MP3",
                       self.var_salvar, f).pack(anchor="w")

        # Cookies
        s = self._secao("Cookies (só se o YouTube pedir login)")
        tk.Label(s, text="Use se aparecer o erro \"Sign in to confirm you're not a bot\". Faça login no "
                         "YouTube nesse navegador antes; às vezes é preciso fechá-lo.",
                 bg=tema.PAINEL, fg=tema.TEXTO_SUAVE, font=f["pequena"], justify="left", anchor="w",
                 wraplength=540).pack(fill="x", pady=(0, 8))
        linha = tk.Frame(s, bg=tema.PAINEL)
        linha.pack(fill="x", pady=(0, 6))
        tk.Label(linha, text="Navegador", bg=tema.PAINEL, fg=tema.TEXTO,
                 font=f["normal"]).pack(side="left", padx=(0, 12))
        ttk.Combobox(linha, textvariable=self.var_nav, values=configuracao.NAVEGADORES,
                     state="readonly", width=22, style="Fish.TCombobox",
                     font=f["normal"]).pack(side="left")
        linha = tk.Frame(s, bg=tema.PAINEL)
        linha.pack(fill="x")
        criar_entrada(linha, self.var_cookies, f).pack(side="left", fill="x", expand=True, ipady=6)
        widgets.BotaoDegrade(linha, "cookies.txt...", self.escolher_cookies,
                             paradas=tema.DEGRADE_ROXO, largura=124, altura=34,
                             fonte=f["negrito"]).pack(side="left", padx=(10, 0))

        # Componentes
        s = self._secao("Componentes")
        self.lbl_componentes = tk.Label(s, text=self._texto_componentes(), bg=tema.PAINEL,
                                        fg=tema.TEXTO, font=f["normal"], anchor="w")
        self.lbl_componentes.pack(fill="x", pady=(0, 8))
        linha = tk.Frame(s, bg=tema.PAINEL)
        linha.pack(fill="x")
        self.btn_atualizar = widgets.BotaoDegrade(linha, "Atualizar yt-dlp", self.atualizar_ytdlp,
                                                  paradas=tema.DEGRADE_ROXO, largura=170, altura=36,
                                                  fonte=f["negrito"])
        self.btn_atualizar.pack(side="left")
        tk.Label(linha, textvariable=self.var_update, bg=tema.PAINEL, fg=tema.TEXTO_SUAVE,
                 font=f["pequena"], anchor="w").pack(side="left", padx=(12, 0))

    @staticmethod
    def _texto_componentes():
        def marca(ok):
            return "✔" if ok else "✘"
        return (f"yt-dlp {marca(core.comando_ytdlp() is not None)}      "
                f"ffmpeg {marca(core.localizar_ffmpeg() is not None)}      "
                f"Deno {marca(shutil.which('deno') is not None)}")

    # ---- ações ----
    def escolher_pasta(self):
        pasta = filedialog.askdirectory(initialdir=self.var_pasta.get() or str(Path.home()),
                                        parent=self)
        if pasta:
            self.var_pasta.set(pasta)

    def escolher_cookies(self):
        arq = filedialog.askopenfilename(
            title="Escolha o arquivo cookies.txt", parent=self,
            filetypes=[("Arquivo de cookies", "*.txt"), ("Todos os arquivos", "*.*")])
        if arq:
            self.var_cookies.set(arq)

    def salvar(self):
        pasta = self.var_pasta.get().strip()
        if not pasta:
            messagebox.showwarning(NOME_APP, "Escolha a pasta de destino.", parent=self)
            return
        rotulo_para_valor = {v: k for k, v in configuracao.BITRATES.items()}
        navegador = self.var_nav.get()
        self.app.cfg.update(
            pasta_destino=pasta,
            bitrate=rotulo_para_valor.get(self.var_bitrate.get(), "320K"),
            embutir_capa=self.var_embutir.get(),
            salvar_capa=self.var_salvar.get(),
            cookies_navegador=navegador if navegador in configuracao.NAVEGADORES else "Nenhum",
            cookies_arquivo=self.var_cookies.get().strip(),
        )
        if not self.app.salvar_config():
            messagebox.showwarning(NOME_APP, "Não foi possível gravar o arquivo de configurações. "
                                   "As mudanças valem só nesta sessão.", parent=self)
        self.app.aplicar_configuracoes()
        self.destroy()

    def atualizar_ytdlp(self):
        if self._atualizando:
            return
        args = core.comando_atualizacao()
        if args is None:
            messagebox.showerror(NOME_APP, "O yt-dlp não foi encontrado na instalação. "
                                 "Reinstale o programa.", parent=self)
            return
        self._atualizando = True
        self.btn_atualizar.habilitar(False)
        self.var_update.set("Atualizando o yt-dlp...")
        fila = self.app.fila
        execucao = core.Execucao(args, ao_log=lambda linha: fila.put((self, "log", linha)),
                                 ao_progresso=lambda pct, texto: None)

        def trabalho():
            try:
                codigo = execucao.rodar()
            except Exception as e:  # noqa: BLE001
                fila.put((self, "fim_update", False, f"Erro: {e}"))
                return
            if codigo == 0:
                fila.put((self, "fim_update", True, "yt-dlp atualizado com sucesso."))
            else:
                fila.put((self, "fim_update", False,
                          execucao.ultimo_erro or f"A atualização falhou (código {codigo})."))

        threading.Thread(target=trabalho, daemon=True).start()

    def receber(self, tipo, *dados):
        if tipo == "log":
            self.var_update.set(dados[0][:80])
        elif tipo == "fim_update":
            _ok, mensagem = dados
            self._atualizando = False
            self.btn_atualizar.habilitar(True)
            self.var_update.set(mensagem[:90])
            self.lbl_componentes.configure(text=self._texto_componentes())


# ---------------------------------------------------------------- aplicativo
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = configuracao.carregar()
        self.title(NOME_APP)
        self.configure(bg=tema.FUNDO)
        self.minsize(*configuracao.JANELA_MIN)
        self._aplicar_geometria()
        self._carregar_icone()
        self.fontes = criar_fontes(self)
        aplicar_estilo(self, self.fontes)

        self.fila = queue.Queue()  # mensagens das threads de download para a interface
        self.paginas = []
        self.ativa = None
        self.janela_config = None

        self._montar()
        self.nova_aba()
        self.protocol("WM_DELETE_WINDOW", self._ao_fechar)
        self.after(100, self._processar_fila)
        self.after(400, self._verificar_dependencias)

    # ---- montagem ----
    def _aplicar_geometria(self):
        j = self.cfg["janela"]
        geometria = f"{j['largura']}x{j['altura']}"
        if j["x"] is not None and j["y"] is not None:
            x = min(max(j["x"], 0), max(self.winfo_screenwidth() - 120, 0))
            y = min(max(j["y"], 0), max(self.winfo_screenheight() - 120, 0))
            geometria += f"+{x}+{y}"
        self.geometry(geometria)

    def _carregar_icone(self):
        self._icone = None
        arquivo = PASTA_RECURSOS / "assets" / "fishmusic.png"
        try:
            self._icone = tk.PhotoImage(file=str(arquivo))
            self.iconphoto(True, self._icone)
        except (tk.TclError, OSError):
            self._icone = None

    def _montar(self):
        self.cabecalho = widgets.Cabecalho(self, self.fontes, "⚙  Configurações",
                                           self.abrir_configuracoes)
        self.cabecalho.pack(fill="x")
        self.barra_abas = BarraAbas(self, self.fontes, self.selecionar, self.fechar_aba, self.nova_aba)
        self.barra_abas.pack(fill="x", padx=18, pady=(10, 0))
        widgets.LinhaDegrade(self, altura=3).pack(fill="x", padx=18)
        self.rodape = tk.Label(self, text="", bg=tema.FUNDO, fg=tema.TEXTO_APAGADO,
                               font=self.fontes["pequena"], anchor="e")
        self.rodape.pack(side="bottom", fill="x", padx=22, pady=(0, 8))
        self.area = tk.Frame(self, bg=tema.FUNDO)
        self.area.pack(fill="both", expand=True)

    # ---- abas ----
    def nova_aba(self):
        if len(self.paginas) >= MAX_ABAS:
            messagebox.showinfo(NOME_APP, f"Limite de {MAX_ABAS} abas. Feche alguma para abrir outra.",
                                parent=self)
            return None
        pagina = PaginaDownload(self.area, self)
        self.paginas.append(pagina)
        self.barra_abas.adicionar(pagina, "Nova aba")
        self.selecionar(pagina)
        self.atualizar_rodape()
        return pagina

    def selecionar(self, pagina):
        if pagina is self.ativa:
            return
        if self.ativa is not None:
            self.ativa.pack_forget()
        pagina.pack(fill="both", expand=True)
        self.ativa = pagina
        self.barra_abas.selecionar(pagina)
        pagina.focar()

    def fechar_aba(self, pagina):
        if pagina.ocupada and not messagebox.askyesno(
                NOME_APP, "Esta aba está baixando. Cancelar o download e fechar a aba?", parent=self):
            return
        pagina.encerrar()
        indice = self.paginas.index(pagina)
        self.paginas.remove(pagina)
        self.barra_abas.remover(pagina)
        if self.ativa is pagina:
            self.ativa = None
            if self.paginas:
                self.selecionar(self.paginas[min(indice, len(self.paginas) - 1)])
        pagina.destroy()
        if not self.paginas:
            self.nova_aba()
        self.atualizar_rodape()

    def atualizar_rodape(self):
        n = sum(1 for p in self.paginas if p.ocupada)
        if n == 0:
            texto = "Nenhum download em andamento"
        else:
            texto = f"{n} download{'s' if n != 1 else ''} em andamento"
        self.rodape.configure(text=texto)

    # ---- configurações ----
    def abrir_configuracoes(self):
        if self.janela_config is not None and self.janela_config.winfo_exists():
            self.janela_config.lift()
            return
        self.janela_config = JanelaConfiguracoes(self)

    def salvar_config(self):
        return configuracao.salvar(self.cfg)

    def aplicar_configuracoes(self):
        for pagina in self.paginas:
            pagina.atualizar_resumo()

    def _guardar_janela(self):
        achou = re.match(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)", self.geometry())
        if achou:
            largura, altura, x, y = (int(v) for v in achou.groups())
            self.cfg["janela"] = {"largura": largura, "altura": altura, "x": x, "y": y}

    # ---- ciclo de vida ----
    def _verificar_dependencias(self):
        faltando = []
        if core.comando_ytdlp() is None:
            faltando.append("• yt-dlp: abra as Configurações e clique em \"Atualizar yt-dlp\" "
                            "(ou rode: pip install -r requirements.txt).")
        if core.localizar_ffmpeg() is None:
            faltando.append("• ffmpeg: necessário para converter para MP3 e gravar a capa.")
        if shutil.which("deno") is None:
            faltando.append("• Deno (runtime JavaScript): o yt-dlp precisa dele para o YouTube. "
                            "Sem ele, é comum aparecer o erro \"Sign in to confirm you're not a bot\".")
        if faltando:
            messagebox.showwarning(NOME_APP, "Não foram encontrados:\n\n" + "\n\n".join(faltando) +
                                   "\n\nInstale-os e reabra o programa (veja o README).", parent=self)

    def _processar_fila(self):
        try:
            while True:
                alvo, tipo, *dados = self.fila.get_nowait()
                try:
                    alvo.receber(tipo, *dados)
                except tk.TclError:
                    pass  # a aba ou a janela já foi fechada
        except queue.Empty:
            pass
        self.after(100, self._processar_fila)

    def _ao_fechar(self):
        ocupadas = [p for p in self.paginas if p.ocupada]
        if ocupadas and not messagebox.askyesno(
                NOME_APP, f"Há {len(ocupadas)} download(s) em andamento. Cancelar tudo e sair?",
                parent=self):
            return
        for pagina in self.paginas:
            pagina.encerrar()
        self._guardar_janela()
        self.salvar_config()
        self.destroy()


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
