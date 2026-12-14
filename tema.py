"""Paleta de cores do fishmusic (roxo e laranja fortes) e funções de degradê."""

# Fundos
FUNDO = "#12041f"          # roxo quase preto
PAINEL = "#1e0836"         # cartões
CAMPO = "#2a0e49"          # campos de texto
CAMPO_LOG = "#17062a"
BORDA = "#5a2a9c"

# Textos
TEXTO = "#ffffff"
TEXTO_SUAVE = "#c9b3ee"
TEXTO_APAGADO = "#8d73b8"

# Roxos
ROXO_ESCURO = "#2d0a5e"
ROXO_PROFUNDO = "#4c1d95"
ROXO = "#7b2ff7"
ROXO_VIVO = "#a04dff"

# Laranjas
LARANJA_CLARO = "#ffa51f"
LARANJA = "#ff7a00"
LARANJA_ESCURO = "#ff4d00"

# Estados
VERDE = "#3ddc97"
VERMELHO = "#ff5470"

# Degradês prontos (lista de cores, da esquerda para a direita)
DEGRADE_CABECALHO = [ROXO_ESCURO, "#6a1fd0", LARANJA, LARANJA_CLARO]
DEGRADE_LARANJA = [LARANJA_CLARO, LARANJA_ESCURO]
DEGRADE_ROXO = [ROXO_VIVO, ROXO_PROFUNDO]
DEGRADE_PROGRESSO = [ROXO_VIVO, LARANJA, LARANJA_CLARO]
DEGRADE_DESABILITADO = ["#4a3668", "#382852"]


def hex_para_rgb(cor):
    cor = cor.lstrip("#")
    return int(cor[0:2], 16), int(cor[2:4], 16), int(cor[4:6], 16)


def rgb_para_hex(r, g, b):
    limitar = lambda v: max(0, min(255, int(round(v))))  # noqa: E731
    return "#{:02x}{:02x}{:02x}".format(limitar(r), limitar(g), limitar(b))


def misturar(cor1, cor2, t):
    """Mistura duas cores: t=0 devolve cor1, t=1 devolve cor2."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = hex_para_rgb(cor1)
    r2, g2, b2 = hex_para_rgb(cor2)
    return rgb_para_hex(r1 + (r2 - r1) * t, g1 + (g2 - g1) * t, b1 + (b2 - b1) * t)


def cor_degrade(paradas, t):
    """Cor na posição t (0 a 1) de um degradê com várias paradas igualmente espaçadas."""
    if len(paradas) == 1:
        return paradas[0]
    t = max(0.0, min(1.0, t))
    posicao = t * (len(paradas) - 1)
    i = min(int(posicao), len(paradas) - 2)
    return misturar(paradas[i], paradas[i + 1], posicao - i)


def clarear(cor, fator=0.18):
    return misturar(cor, "#ffffff", fator)


def escurecer(cor, fator=0.22):
    return misturar(cor, "#000000", fator)
