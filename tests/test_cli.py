import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import configuracao  # noqa: E402
import fishmusic_cli as cli  # noqa: E402
import ytdlp_core as core  # noqa: E402

FALSO = str(Path(__file__).resolve().parent / "falso_ytdlp.py")


class TesteCLI(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.pasta = Path(self._dir.name)
        self._orig = (core.comando_ytdlp, configuracao.arquivo_configuracao)
        core.comando_ytdlp = lambda: [sys.executable, FALSO]
        self.arq_cfg = self.pasta / "cfg" / "config.json"
        configuracao.arquivo_configuracao = lambda: self.arq_cfg

    def tearDown(self):
        core.comando_ytdlp, configuracao.arquivo_configuracao = self._orig
        self._dir.cleanup()

    def rodar(self, *argv):
        with redirect_stdout(io.StringIO()) as saida:
            cli.main(list(argv))
        return saida.getvalue()

    def test_padroes_vem_das_configuracoes_salvas(self):
        cfg = configuracao.padroes()
        cfg.update(pasta_destino=str(self.pasta / "minhas"), bitrate="192K", cookies_navegador="firefox")
        configuracao.salvar(cfg)
        args = cli.criar_parser(configuracao.carregar()).parse_args(["URL"])
        self.assertEqual((args.saida, args.bitrate, args.cookies_navegador),
                         (str(self.pasta / "minhas"), "192K", "firefox"))
        args = cli.criar_parser(configuracao.carregar()).parse_args(["URL", "--bitrate", "128K"])
        self.assertEqual(args.bitrate, "128K")                   # a linha de comando vence

    def test_download_simples(self):
        saida = self.rodar("ok", "-o", str(self.pasta / "m"))
        self.assertIn("Concluído", saida)
        self.assertTrue((self.pasta / "m").is_dir())

    def test_erro_sai_com_mensagem_e_dica(self):
        with self.assertRaises(SystemExit) as erro:
            self.rodar("bot", "-o", str(self.pasta / "m"))
        self.assertIn("Sign in to confirm", str(erro.exception.code))
        self.assertIn("DICA", str(erro.exception.code))

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg não encontrado")
    def test_dividir_em_faixas(self):
        saida = self.rodar("set", "-o", str(self.pasta / "m"), "--dividir")
        self.assertIn("3 faixas", saida)
        self.assertEqual(len(list((self.pasta / "m" / "Set de Teste").glob("*.mp3"))), 3)


if __name__ == "__main__":
    unittest.main()
