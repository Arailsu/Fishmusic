"""
Configurações do fishmusic, salvas em JSON entre uma sessão e outra.

Arquivo:
    Windows: %APPDATA%\\fishmusic\\config.json
    Linux:   ~/.config/fishmusic/config.json   (ou $XDG_CONFIG_HOME/fishmusic/)

A leitura é tolerante: arquivo ausente, corrompido ou com valores inválidos nunca
quebra o app; os valores problemáticos voltam ao padrão.
"""

import json
import os
import tempfile
from pathlib import Path

BITRATES = {
    "320K": "320 kbps (máxima)",
    "256K": "256 kbps",
    "192K": "192 kbps",
    "128K": "128 kbps",
}
NAVEGADORES = ["Nenhum", "firefox", "chrome", "edge", "brave", "chromium", "opera", "vivaldi"]

JANELA_MIN = (760, 600)
JANELA_MAX = (4000, 3000)


def pasta_configuracao():
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "fishmusic"


def arquivo_configuracao():
    return pasta_configuracao() / "config.json"


def padroes():
    return {
        "pasta_destino": str(Path.home() / "Music"),
        "bitrate": "320K",
        "embutir_capa": True,
        "salvar_capa": True,
        "cookies_navegador": "Nenhum",
        "cookies_arquivo": "",
        # Últimas opções usadas nas abas (valem para as próximas abas)
        "ultima_playlist": False,
        "ultimo_dividir": False,
        "ultimo_manter_completo": False,
        "janela": {"largura": 960, "altura": 740, "x": None, "y": None},
    }


def _inteiro(valor, minimo, maximo):
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None
    return min(max(valor, minimo), maximo)


def _janela_valida(valor, padrao):
    if not isinstance(valor, dict):
        return dict(padrao)
    janela = dict(padrao)
    largura = _inteiro(valor.get("largura"), JANELA_MIN[0], JANELA_MAX[0])
    altura = _inteiro(valor.get("altura"), JANELA_MIN[1], JANELA_MAX[1])
    if largura is not None:
        janela["largura"] = largura
    if altura is not None:
        janela["altura"] = altura
    x = _inteiro(valor.get("x"), -JANELA_MAX[0], JANELA_MAX[0])
    y = _inteiro(valor.get("y"), -JANELA_MAX[1], JANELA_MAX[1])
    if x is not None and y is not None:
        janela["x"], janela["y"] = x, y
    return janela


def carregar(caminho=None):
    """Lê as configurações salvas, completando com os padrões o que faltar."""
    cfg = padroes()
    try:
        dados = json.loads(Path(caminho or arquivo_configuracao()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return cfg
    if not isinstance(dados, dict):
        return cfg

    for chave, padrao in cfg.items():
        if chave not in dados:
            continue
        valor = dados[chave]
        if chave == "janela":
            cfg[chave] = _janela_valida(valor, padrao)
        elif chave == "bitrate":
            if valor in BITRATES:
                cfg[chave] = valor
        elif chave == "cookies_navegador":
            if valor in NAVEGADORES:
                cfg[chave] = valor
        elif chave == "pasta_destino":
            if isinstance(valor, str) and valor.strip():
                cfg[chave] = valor
        elif isinstance(padrao, bool):
            if isinstance(valor, bool):
                cfg[chave] = valor
        elif isinstance(padrao, str):
            if isinstance(valor, str):
                cfg[chave] = valor
    return cfg


def salvar(cfg, caminho=None):
    """Grava as configurações de forma segura. Devolve True se deu certo."""
    destino = Path(caminho or arquivo_configuracao())
    tmp = None
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=destino.parent, prefix="config.", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, destino)  # troca atômica: nunca deixa o arquivo pela metade
        return True
    except (OSError, TypeError, ValueError):
        if tmp:
            try:
                os.unlink(tmp)
            except OSError:
                pass
        return False
