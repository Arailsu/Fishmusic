#!/usr/bin/env python3
"""
Gera o ícone do fishmusic (assets/fishmusic.png e assets/fishmusic.ico) sem bibliotecas externas.

Uso:  python packaging/gerar_icone.py
"""
import math
import struct
import zlib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TAMANHOS_ICO = (16, 32, 48, 64, 128, 256)


def hex_rgb(cor):
    cor = cor.lstrip("#")
    return tuple(int(cor[i:i + 2], 16) for i in (0, 2, 4))


def mistura(c1, c2, t):
    t = max(0.0, min(1.0, t))
    return tuple(a + (b - a) * t for a, b in zip(c1, c2))


def sobre(base, cor, alfa):
    """Compõe 'cor' com opacidade 'alfa' sobre 'base' (ambos RGB)."""
    return tuple(b + (c - b) * alfa for b, c in zip(base, cor))


def em_poligono(x, y, pontos):
    dentro = False
    j = len(pontos) - 1
    for i, (xi, yi) in enumerate(pontos):
        xj, yj = pontos[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def em_elipse(x, y, cx, cy, rx, ry):
    return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1


def em_quadrado_arredondado(x, y, ini, fim, raio):
    if not (ini <= x <= fim and ini <= y <= fim):
        return False
    cx = min(max(x, ini + raio), fim - raio)
    cy = min(max(y, ini + raio), fim - raio)
    return (x - cx) ** 2 + (y - cy) ** 2 <= raio ** 2


ROXO_1, ROXO_2 = hex_rgb("#3b0a85"), hex_rgb("#a04dff")
LARANJA_CIMA, LARANJA_BAIXO = hex_rgb("#ffb62e"), hex_rgb("#ff4d00")
CAUDA, BARBATANA = hex_rgb("#ff4d00"), hex_rgb("#ffa51f")
BRANCO, PUPILA = (255, 255, 255), hex_rgb("#2d0a5e")

POLIGONO_CAUDA = [(0.62, 0.52), (0.87, 0.31), (0.80, 0.52), (0.87, 0.73)]
POLIGONO_BARBATANA = [(0.33, 0.36), (0.44, 0.21), (0.54, 0.38)]
BOLHAS = [(0.16, 0.30, 0.030), (0.23, 0.20, 0.021), (0.13, 0.19, 0.014)]


def cor_no_ponto(u, v):
    """Cor RGBA (alfa 0 a 1) no ponto (u, v) do quadrado unitário."""
    if not em_quadrado_arredondado(u, v, 0.03, 0.97, 0.22):
        return (0, 0, 0, 0.0)
    cor = mistura(ROXO_1, ROXO_2, (u + v) / 2)
    cor = sobre(cor, (255, 122, 0), max(0.0, 0.35 - math.hypot(u - 1.0, v - 1.0)) * 0.9)  # brilho laranja no canto
    if em_poligono(u, v, POLIGONO_CAUDA):
        cor = CAUDA
    if em_poligono(u, v, POLIGONO_BARBATANA):
        cor = BARBATANA
    if em_elipse(u, v, 0.43, 0.52, 0.27, 0.20):
        cor = mistura(LARANJA_CIMA, LARANJA_BAIXO, (v - 0.32) / 0.40)
        if em_elipse(u, v, 0.40, 0.45, 0.17, 0.06):
            cor = sobre(cor, BRANCO, 0.30)
    if em_elipse(u, v, 0.28, 0.47, 0.040, 0.040):
        cor = BRANCO
    if em_elipse(u, v, 0.275, 0.47, 0.022, 0.022):
        cor = PUPILA
    for bx, by, br in BOLHAS:
        if em_elipse(u, v, bx, by, br, br):
            cor = sobre(cor, BRANCO, 0.55)
    return (*cor, 1.0)


def renderizar(tam, ss):
    """Renderiza tam x tam pixels RGBA com ss x ss amostras por pixel (suavização)."""
    pixels = bytearray()
    for py in range(tam):
        for px in range(tam):
            r = g = b = a = 0.0
            for sy in range(ss):
                for sx in range(ss):
                    cr, cg, cb, ca = cor_no_ponto((px + (sx + .5) / ss) / tam, (py + (sy + .5) / ss) / tam)
                    r, g, b, a = r + cr * ca, g + cg * ca, b + cb * ca, a + ca
            n = ss * ss
            if a == 0:
                pixels += b"\x00\x00\x00\x00"
            else:
                pixels += bytes((round(r / a), round(g / a), round(b / a), round(a / n * 255)))
    return pixels


def codificar_png(tam, rgba):
    def bloco(tipo, dados):
        return (struct.pack(">I", len(dados)) + tipo + dados +
                struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF))
    linhas = b"".join(b"\x00" + bytes(rgba[y * tam * 4:(y + 1) * tam * 4]) for y in range(tam))
    return (b"\x89PNG\r\n\x1a\n" + bloco(b"IHDR", struct.pack(">IIBBBBB", tam, tam, 8, 6, 0, 0, 0)) +
            bloco(b"IDAT", zlib.compress(linhas, 9)) + bloco(b"IEND", b""))


def codificar_ico(imagens_png):
    """imagens_png: lista de (tamanho, bytes_png). O Windows aceita PNG dentro do .ico."""
    cabecalho = struct.pack("<HHH", 0, 1, len(imagens_png))
    offset = 6 + 16 * len(imagens_png)
    entradas, dados = b"", b""
    for tam, png in imagens_png:
        entradas += struct.pack("<BBBBHHII", 0 if tam >= 256 else tam, 0 if tam >= 256 else tam,
                                0, 0, 1, 32, len(png), offset + len(dados))
        dados += png
    return cabecalho + entradas + dados


def main():
    saida = RAIZ / "assets"
    saida.mkdir(exist_ok=True)
    pngs = []
    for tam in TAMANHOS_ICO:
        ss = 3 if tam >= 128 else 5
        png = codificar_png(tam, renderizar(tam, ss))
        pngs.append((tam, png))
        if tam == 256:
            (saida / "fishmusic.png").write_bytes(png)
    (saida / "fishmusic.ico").write_bytes(codificar_ico(pngs))
    print("Gerado:", saida / "fishmusic.png", "e", saida / "fishmusic.ico")


if __name__ == "__main__":
    main()
