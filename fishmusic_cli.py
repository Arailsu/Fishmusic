#!/usr/bin/env python3
"""
fishmusic - linha de comando (usa o yt-dlp)

Baixa o áudio de um link do YouTube em MP3, salva o arquivo só com o título e grava
a capa do vídeo dentro do MP3 e/ou como imagem .jpg ao lado. Os valores padrão
(pasta, qualidade, capas, cookies) vêm das configurações salvas pelo app com janela.

Exemplos:
    python fishmusic_cli.py "https://www.youtube.com/watch?v=XXXXXXXXXXX"
    python fishmusic_cli.py URL -o ./musicas --bitrate 256K
    python fishmusic_cli.py URL --playlist           # álbum = playlist, faixas numeradas
    python fishmusic_cli.py URL --dividir            # set -> uma faixa por capítulo
    python fishmusic_cli.py URL --dividir --manter-completo
    python fishmusic_cli.py URL --sem-capa-arquivo   # só embute a capa no MP3
    python fishmusic_cli.py URL --cookies-navegador firefox

Use apenas para conteúdo seu, de domínio público, com licença que permita
o download, ou conforme permitido pelos termos de uso do YouTube.
"""

import argparse
import sys
from pathlib import Path

import configuracao
import ytdlp_core as core


def criar_parser(cfg):
    parser = argparse.ArgumentParser(description="fishmusic: baixa músicas do YouTube em MP3")
    parser.add_argument("url", help="link do vídeo, da playlist ou do set")
    parser.add_argument("-o", "--saida", default=cfg["pasta_destino"],
                        help="pasta de destino (padrão: a configurada no app)")
    parser.add_argument("--bitrate", default=cfg["bitrate"], choices=list(configuracao.BITRATES),
                        help="qualidade do MP3 (padrão: a configurada no app)")
    parser.add_argument("-p", "--playlist", action="store_true", help="baixar a playlist inteira")
    parser.add_argument("--dividir", action="store_true",
                        help="dividir o set em faixas, uma por capítulo do vídeo (precisa do ffmpeg)")
    parser.add_argument("--manter-completo", action="store_true",
                        help="com --dividir, manter também o arquivo completo do set")
    parser.add_argument("--sem-capa-embutida", action="store_true", help="não gravar a capa dentro do MP3")
    parser.add_argument("--sem-capa-arquivo", action="store_true", help="não salvar a capa como .jpg")
    parser.add_argument("--cookies-navegador", metavar="NAVEGADOR",
                        default=None if cfg["cookies_navegador"] == "Nenhum" else cfg["cookies_navegador"],
                        help="usar cookies de um navegador (firefox, chrome, edge, brave...)")
    parser.add_argument("--cookies-arquivo", metavar="ARQUIVO", default=cfg["cookies_arquivo"] or None,
                        help="usar um arquivo cookies.txt (formato Netscape)")
    return parser


def main(argv=None):
    cfg = configuracao.carregar()
    args = criar_parser(cfg).parse_args(argv)

    core.preparar_path()
    pasta = Path(args.saida).expanduser()
    pasta.mkdir(parents=True, exist_ok=True)

    if core.comando_ytdlp() is None:
        sys.exit("yt-dlp não encontrado. Instale com: pip install -r requirements.txt")
    if args.dividir and core.localizar_ffmpeg() is None:
        sys.exit("Para dividir em faixas é preciso ter o ffmpeg instalado (veja o README).")

    def mostrar_progresso(pct, texto):
        print(f"\r  {texto}   ", end="", flush=True)

    tarefa = core.TarefaDownload(
        args.url, pasta,
        playlist=args.playlist,
        embutir_capa=cfg["embutir_capa"] and not args.sem_capa_embutida,
        salvar_capa=cfg["salvar_capa"] and not args.sem_capa_arquivo,
        dividir=args.dividir,
        manter_completo=args.manter_completo,
        bitrate=args.bitrate,
        cookies_navegador=args.cookies_navegador,
        cookies_arquivo=args.cookies_arquivo,
        ao_log=lambda linha: print("\n" + linha),
        ao_progresso=mostrar_progresso,
    )
    try:
        codigo = tarefa.rodar()
    except KeyboardInterrupt:
        tarefa.cancelar()
        sys.exit("\nCancelado pelo usuário.")

    print()
    if codigo != 0:
        dica = core.dica_para_erro(tarefa.ultimo_erro)
        sys.exit((tarefa.ultimo_erro or "Erro no download.") + (f"\n\n{dica}" if dica else ""))
    print("✔ " + (tarefa.mensagem_sucesso or f"Concluído. Arquivos em: {pasta}"))


if __name__ == "__main__":
    main()
