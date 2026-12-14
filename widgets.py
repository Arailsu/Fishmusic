"""Componentes visuais do fishmusic desenhados em Canvas (degradês, botões e barra)."""

import math
import tkinter as tk

import tema


def _recuo_canto(i, n, raio):
    """Quanto a borda recua nas pontas arredondadas, na posição i de um lado de tamanho n."""
    d = min(i, n - 1 - i)
    if raio <= 0 or d >= raio:
        return 0
    return raio - math.sqrt(max(raio * raio - (raio - d - 0.5) ** 2, 0))


def degrade_horizontal(canvas, largura, altura, paradas, raio=0, tag="deg", x0=0, y0=0,
                       ate=None, passo=1):
    """Desenha um degradê da esquerda para a direita (com pontas arredondadas se raio > 0).

    'ate' limita até onde pintar, mas as cores continuam sendo calculadas sobre a
    largura total (útil para barras de progresso).
    """
    ate = largura if ate is None else min(largura, ate)
    for x in range(0, int(ate), passo):
        cor = tema.cor_degrade(paradas, x / max(largura - 1, 1))
        dy = _recuo_canto(x, largura, raio)
        canvas.create_rectangle(x0 + x, y0 + dy, x0 + x + passo, y0 + altura - dy,
                                fill=cor, outline="", tags=tag)


def desenhar_peixe(canvas, x, y, tam, tag="peixe"):
    """Desenha o peixinho do logotipo dentro do quadrado (x, y, tam x tam)."""
    s = tam
    canvas.create_polygon(x + .66 * s, y + .50 * s, x + .98 * s, y + .22 * s,
                          x + .88 * s, y + .50 * s, x + .98 * s, y + .78 * s,
                          fill=tema.LARANJA_ESCURO, outline="", tags=tag)           # cauda
    canvas.create_polygon(x + .30 * s, y + .31 * s, x + .44 * s, y + .10 * s,
                          x + .58 * s, y + .33 * s,
                          fill=tema.LARANJA_CLARO, outline="", tags=tag)            # barbatana
    canvas.create_oval(x + .06 * s, y + .26 * s, x + .78 * s, y + .74 * s,
                       fill=tema.LARANJA, outline="", tags=tag)                     # corpo
    canvas.create_oval(x + .14 * s, y + .31 * s, x + .62 * s, y + .48 * s,
                       fill=tema.LARANJA_CLARO, outline="", tags=tag)               # brilho
    canvas.create_oval(x + .17 * s, y + .36 * s, x + .29 * s, y + .48 * s,
                       fill="#ffffff", outline="", tags=tag)                        # olho
    canvas.create_oval(x + .19 * s, y + .39 * s, x + .25 * s, y + .45 * s,
                       fill=tema.ROXO_ESCURO, outline="", tags=tag)                 # pupila


class BotaoDegrade(tk.Canvas):
    """Botão com degradê e cantos arredondados, com efeito ao passar o mouse e ao clicar."""

    def __init__(self, master, texto, comando, paradas=None, largura=150, altura=42,
                 fonte=None, fundo=None, cor_texto=tema.TEXTO):
        super().__init__(master, width=largura, height=altura, highlightthickness=0, bd=0,
                         bg=fundo if fundo is not None else tema.PAINEL, cursor="hand2")
        self._largura, self._altura = largura, altura
        self._paradas = list(paradas or tema.DEGRADE_ROXO)
        self._texto = texto
        self._comando = comando
        self._fonte = fonte
        self._cor_texto = cor_texto
        self._ativo = True
        self._sobre = False
        self._pressionado = False
        self.bind("<Enter>", self._ao_entrar)
        self.bind("<Leave>", self._ao_sair)
        self.bind("<ButtonPress-1>", self._ao_pressionar)
        self.bind("<ButtonRelease-1>", self._ao_soltar)
        self._desenhar()

    # ---- API ----
    def habilitar(self, ativo):
        self._ativo = bool(ativo)
        self._sobre = self._pressionado = False
        self.configure(cursor="hand2" if self._ativo else "arrow")
        self._desenhar()

    def definir_texto(self, texto):
        self._texto = texto
        self._desenhar()

    @property
    def ativo(self):
        return self._ativo

    # ---- desenho ----
    def _desenhar(self):
        self.delete("all")
        if not self._ativo:
            paradas, cor_texto = tema.DEGRADE_DESABILITADO, tema.TEXTO_APAGADO
        else:
            paradas, cor_texto = self._paradas, self._cor_texto
            if self._pressionado:
                paradas = [tema.escurecer(c) for c in paradas]
            elif self._sobre:
                paradas = [tema.clarear(c) for c in paradas]
        degrade_horizontal(self, self._largura, self._altura, paradas, raio=self._altura // 2)
        deslocamento = 1 if self._pressionado else 0
        self.create_text(self._largura / 2, self._altura / 2 + deslocamento, text=self._texto,
                         fill=cor_texto, font=self._fonte)

    # ---- eventos ----
    def _ao_entrar(self, _evento):
        if self._ativo:
            self._sobre = True
            self._desenhar()

    def _ao_sair(self, _evento):
        self._sobre = self._pressionado = False
        if self._ativo:
            self._desenhar()

    def _ao_pressionar(self, _evento):
        if self._ativo:
            self._pressionado = True
            self._desenhar()

    def _ao_soltar(self, evento):
        if not self._ativo or not self._pressionado:
            return
        self._pressionado = False
        self._desenhar()
        if 0 <= evento.x < self._largura and 0 <= evento.y < self._altura:
            self._comando()


class BarraProgresso(tk.Canvas):
    """Barra de progresso com degradê roxo → laranja."""

    def __init__(self, master, altura=16, fundo=None):
        super().__init__(master, height=altura, highlightthickness=0, bd=0,
                         bg=fundo if fundo is not None else tema.PAINEL)
        self._altura = altura
        self._largura = 300
        self._valor = 0.0
        self.bind("<Configure>", self._ao_redimensionar)
        self._desenhar()

    def definir(self, valor):
        """Define o progresso de 0 a 100."""
        self._valor = max(0.0, min(100.0, float(valor)))
        self._desenhar()

    def _ao_redimensionar(self, evento):
        if evento.width != self._largura:
            self._largura = max(evento.width, 2)
            self._desenhar()

    def _desenhar(self):
        self.delete("all")
        raio = self._altura // 2
        degrade_horizontal(self, self._largura, self._altura, [tema.CAMPO, tema.CAMPO], raio=raio)
        pintar = int(self._largura * self._valor / 100)
        if pintar > 1:
            degrade_horizontal(self, self._largura, self._altura, tema.DEGRADE_PROGRESSO,
                               raio=raio, ate=pintar)


class LinhaDegrade(tk.Canvas):
    """Faixa fina com degradê que acompanha a largura da janela."""

    def __init__(self, master, altura=3, paradas=None, fundo=None):
        super().__init__(master, height=altura, highlightthickness=0, bd=0,
                         bg=fundo if fundo is not None else tema.FUNDO)
        self._altura = altura
        self._paradas = list(paradas or tema.DEGRADE_CABECALHO)
        self._largura = 0
        self.bind("<Configure>", self._ao_redimensionar)

    def _ao_redimensionar(self, evento):
        if evento.width != self._largura:
            self._largura = evento.width
            self.delete("all")
            degrade_horizontal(self, self._largura, self._altura, self._paradas, passo=2)


class Cabecalho(tk.Canvas):
    """Topo do app: degradê, peixinho, nome e botão de configurações."""

    ALTURA = 88

    def __init__(self, master, fontes, texto_botao, ao_configuracoes):
        super().__init__(master, height=self.ALTURA, highlightthickness=0, bd=0, bg=tema.FUNDO)
        self._fontes = fontes
        self._largura = 0
        self._agendado = None
        self._botao = BotaoDegrade(self, texto_botao, ao_configuracoes, paradas=tema.DEGRADE_ROXO,
                                   largura=176, altura=40, fonte=fontes["negrito"],
                                   fundo=tema.cor_degrade(tema.DEGRADE_CABECALHO, 0.93))
        self._janela_botao = self.create_window(0, self.ALTURA // 2, window=self._botao, anchor="e")
        self.bind("<Configure>", self._ao_redimensionar)

    def _ao_redimensionar(self, evento):
        if evento.width == self._largura:
            return
        self._largura = evento.width
        if self._agendado is not None:       # evita redesenhar a cada pixel arrastado
            self.after_cancel(self._agendado)
        self._agendado = self.after(30, self._desenhar)

    def _desenhar(self):
        self._agendado = None
        w, h = self._largura, self.ALTURA
        self.delete("deco")
        degrade_horizontal(self, w, h, tema.DEGRADE_CABECALHO, tag="deco", passo=2)
        desenhar_peixe(self, 22, 18, 52, tag="deco")
        self.create_text(88, 40, text="fish", anchor="w", fill=tema.TEXTO,
                         font=self._fontes["titulo"], tags="deco")
        largura_fish = self._fontes["medidor"].measure("fish")
        self.create_text(88 + largura_fish, 40, text="music", anchor="w", fill=tema.LARANJA_CLARO,
                         font=self._fontes["titulo"], tags="deco")
        self.create_text(90, 68, text="baixe suas músicas em MP3, com capa e tudo organizado",
                         anchor="w", fill=tema.TEXTO_SUAVE, font=self._fontes["pequena"], tags="deco")
        self.tag_lower("deco")
        self.coords(self._janela_botao, w - 24, h // 2)
