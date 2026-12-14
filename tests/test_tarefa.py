import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ytdlp_core as core  # noqa: E402

FALSO = str(Path(__file__).resolve().parent / "falso_ytdlp.py")
FFMPEG, FFPROBE = shutil.which("ffmpeg"), shutil.which("ffprobe")


def streams(arquivo):
    r = subprocess.run([FFPROBE, "-v", "error", "-print_format", "json", "-show_streams", str(arquivo)],
                       capture_output=True, text=True, check=True)
    return [s["codec_type"] for s in json.loads(r.stdout)["streams"]]


@unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe não encontrados")
class TesteTarefa(unittest.TestCase):
    def setUp(self):
        self._orig = core.comando_ytdlp
        core.comando_ytdlp = lambda: [sys.executable, FALSO]
        self._dir = tempfile.TemporaryDirectory()
        self.pasta = Path(self._dir.name)

    def tearDown(self):
        core.comando_ytdlp = self._orig
        self._dir.cleanup()

    def nomes(self, pasta=None):
        return sorted(p.name for p in (pasta or self.pasta).iterdir())

    def tarefa(self, url, **kw):
        self.progressos = []
        return core.TarefaDownload(url, self.pasta, ao_progresso=lambda p, t: self.progressos.append(p), **kw)

    def test_divide_em_faixas_com_capa(self):
        t = self.tarefa("set", dividir=True)
        self.assertEqual(t.rodar(), 0)
        # só a pasta do set: sem temporários e sem o arquivo completo solto
        self.assertEqual(self.nomes(), ["Set de Teste"])
        pasta = self.pasta / "Set de Teste"
        self.assertEqual(self.nomes(pasta), ["Final.mp3", "Intro- A-B.mp3", "Segunda.mp3", "Set de Teste.jpg"])
        for mp3 in pasta.glob("*.mp3"):
            self.assertEqual(sorted(streams(mp3)), ["audio", "video"])  # capa embutida em cada faixa
        self.assertIn("3 faixas", t.mensagem_sucesso)
        self.assertEqual(self.progressos[-1], 100.0)

    def test_pasta_resultado(self):
        t = self.tarefa("set", dividir=True)
        self.assertEqual(t.pasta_resultado, self.pasta)       # antes de rodar: pasta de destino
        t.rodar()
        self.assertEqual(t.pasta_resultado, self.pasta / "Set de Teste")
        t2 = self.tarefa("ok")
        t2.rodar()
        self.assertEqual(t2.pasta_resultado, self.pasta)

    def test_manter_arquivo_completo(self):
        self.assertEqual(self.tarefa("set", dividir=True, manter_completo=True).rodar(), 0)
        self.assertEqual(self.nomes(), ["Set de Teste", "Set de Teste.mp3"])

    def test_somente_capa_embutida_nao_salva_jpg(self):
        self.assertEqual(self.tarefa("set", dividir=True, salvar_capa=False).rodar(), 0)
        pasta = self.pasta / "Set de Teste"
        self.assertEqual(self.nomes(pasta), ["Final.mp3", "Intro- A-B.mp3", "Segunda.mp3"])
        self.assertEqual(sorted(streams(pasta / "Final.mp3")), ["audio", "video"])

    def test_somente_capa_salva_faixas_sem_capa_embutida(self):
        self.assertEqual(self.tarefa("set", dividir=True, embutir_capa=False).rodar(), 0)
        pasta = self.pasta / "Set de Teste"
        self.assertIn("Set de Teste.jpg", self.nomes(pasta))
        self.assertEqual(streams(pasta / "Final.mp3"), ["audio"])

    def test_sem_capitulos_salva_o_set_inteiro(self):
        t = self.tarefa("semcap", dividir=True)
        self.assertEqual(t.rodar(), 0)
        self.assertEqual(self.nomes(), ["Set de Teste.jpg", "Set de Teste.mp3"])
        self.assertIn("não tem capítulos", t.mensagem_sucesso)

    def test_sem_dividir_usa_download_simples(self):
        t = self.tarefa("ok")
        self.assertEqual(t.rodar(), 0)
        self.assertIsNone(t.mensagem_sucesso)
        self.assertEqual(self.nomes(), [])

    def test_erro_do_yt_dlp_limpa_temporarios(self):
        t = self.tarefa("bot", dividir=True)
        self.assertEqual(t.rodar(), 1)
        self.assertIn("Sign in to confirm", t.ultimo_erro)
        self.assertEqual(self.nomes(), [])

    def test_cancelar_durante_o_download(self):
        t = self.tarefa("lento", dividir=True)
        resultado = []
        th = threading.Thread(target=lambda: resultado.append(t.rodar()))
        th.start()
        while not self.progressos:   # espera o processo realmente começar
            th.join(0.05)
        t.cancelar()
        th.join(10)
        self.assertFalse(th.is_alive())
        self.assertTrue(t.cancelado)
        self.assertEqual(self.nomes(), [])  # pasta temporária removida

    def test_sem_ffmpeg_guarda_o_set_completo(self):
        original = core.localizar_ffmpeg
        core.localizar_ffmpeg = lambda: None
        try:
            t = self.tarefa("set", dividir=True)
            self.assertEqual(t.rodar(), 1)
        finally:
            core.localizar_ffmpeg = original
        self.assertIn("ffmpeg", t.ultimo_erro)
        self.assertIn("Set de Teste.mp3", self.nomes())  # o download não se perde


if __name__ == "__main__":
    unittest.main(verbosity=2)
