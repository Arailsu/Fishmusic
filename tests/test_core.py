import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ytdlp_core as core  # noqa: E402

FALSO = str(Path(__file__).resolve().parent / "falso_ytdlp.py")


class TesteNucleo(unittest.TestCase):
    def setUp(self):
        self._orig = core.comando_ytdlp
        core.comando_ytdlp = lambda: [sys.executable, FALSO]

    def tearDown(self):
        core.comando_ytdlp = self._orig

    def test_comando_mp3_320_com_nome_so_titulo(self):
        a = core.montar_comando_download("URL", "/tmp/x")
        self.assertIn("-x", a)
        self.assertEqual(a[a.index("--audio-format") + 1], "mp3")
        self.assertEqual(a[a.index("--audio-quality") + 1], "320K")
        self.assertEqual(a[a.index("-f") + 1], "bestaudio/best")
        modelo = a[a.index("-o") + 1]
        self.assertTrue(modelo.endswith("%(title)s.%(ext)s"))
        self.assertNotIn("%(id)s", modelo)  # nome só com o título
        self.assertIn("--embed-metadata", a)
        self.assertIn("--no-playlist", a)
        self.assertEqual(a[-1], "URL")

    def test_capa_embutida_e_salva_por_padrao(self):
        a = core.montar_comando_download("URL", "/tmp/x")
        self.assertIn("--embed-thumbnail", a)
        self.assertIn("--write-thumbnail", a)
        self.assertEqual(a[a.index("--convert-thumbnails") + 1], "jpg")

    def test_somente_capa_embutida(self):
        a = core.montar_comando_download("URL", "/tmp/x", embutir_capa=True, salvar_capa=False)
        self.assertIn("--embed-thumbnail", a)
        self.assertNotIn("--write-thumbnail", a)

    def test_somente_capa_salva(self):
        a = core.montar_comando_download("URL", "/tmp/x", embutir_capa=False, salvar_capa=True)
        self.assertIn("--write-thumbnail", a)
        self.assertNotIn("--embed-thumbnail", a)

    def test_sem_capa(self):
        a = core.montar_comando_download("URL", "/tmp/x", embutir_capa=False, salvar_capa=False)
        for opcao in ("--embed-thumbnail", "--write-thumbnail", "--convert-thumbnails"):
            self.assertNotIn(opcao, a)

    def test_playlist_e_cookies(self):
        a = core.montar_comando_download("URL", "/tmp/x", playlist=True, cookies_navegador="firefox")
        self.assertIn("--yes-playlist", a)
        self.assertEqual(a[a.index("--cookies-from-browser") + 1], "firefox")

    def test_link_de_playlist(self):
        for url in ("https://www.youtube.com/playlist?list=PL123",
                    "https://www.youtube.com/watch?v=abc&list=PL123",
                    "https://youtu.be/abc?list=PL123",
                    "https://music.youtube.com/playlist?list=OLAK5uy_x"):
            self.assertTrue(core.link_de_playlist(url), url)
        for url in ("https://www.youtube.com/watch?v=abc", "https://youtu.be/abc",
                    "https://www.youtube.com/@canal/playlists", ""):
            self.assertFalse(core.link_de_playlist(url), url)

    def test_playlist_grava_album_e_numero_da_faixa(self):
        a = core.montar_comando_download("https://www.youtube.com/playlist?list=PL1", "/tmp/x",
                                         playlist=True)
        self.assertIn("--yes-playlist", a)
        self.assertIn("playlist_title:%(meta_album)s", a)
        self.assertIn("%(playlist_index)s/%(n_entries)s:%(meta_track)s", a)
        self.assertEqual(a.count("--parse-metadata"), 2)

    def test_sem_tags_de_playlist_em_video_solto(self):
        for url, playlist in (("https://www.youtube.com/watch?v=abc", True),          # link não é playlist
                              ("https://www.youtube.com/playlist?list=PL1", False)):  # playlist desligada
            a = core.montar_comando_download(url, "/tmp/x", playlist=playlist)
            self.assertNotIn("--parse-metadata", a, (url, playlist))

    def test_arquivo_de_cookies_tem_prioridade(self):
        a = core.montar_comando_download("URL", "/tmp/x", cookies_arquivo="c.txt",
                                         cookies_navegador="chrome")
        self.assertIn("--cookies", a)
        self.assertNotIn("--cookies-from-browser", a)

    def test_bitrate_configuravel(self):
        for br in ("320K", "256K", "192K", "128K"):
            a = core.montar_comando_download("URL", "/tmp/x", bitrate=br)
            self.assertEqual(a[a.index("--audio-quality") + 1], br)
        a = core.montar_comando_download("URL", "/tmp/x", bitrate="999K")   # inválido -> máxima
        self.assertEqual(a[a.index("--audio-quality") + 1], "320K")

    def test_progresso_geral_de_playlist(self):
        pct, textos = [], []
        ex = core.Execucao(core.montar_comando_download("playlist", "/tmp/x"),
                           ao_progresso=lambda p, t: (pct.append(p), textos.append(t)))
        self.assertEqual(ex.rodar(), 0)
        self.assertEqual([p for p in pct if p is not None], [25.0, 50.0, 75.0, 100.0, 100.0])
        self.assertIn("Faixa 2/2", textos[-1])
        self.assertTrue(textos[0].startswith("Faixa 1/2"))

    def test_download_com_sucesso(self):
        progressos, logs = [], []
        ex = core.Execucao(core.montar_comando_download("ok", "/tmp/x"),
                           ao_log=logs.append, ao_progresso=lambda p, t: progressos.append(p))
        self.assertEqual(ex.rodar(), 0)
        self.assertEqual(progressos[:3], [10.0, 55.5, 100.0])
        self.assertTrue(any("ExtractAudio" in l for l in logs))
        self.assertEqual(ex.ultimo_erro, "")

    def test_erro_de_bot_gera_dica(self):
        ex = core.Execucao(core.montar_comando_download("bot", "/tmp/x"))
        self.assertEqual(ex.rodar(), 1)
        self.assertIn("Sign in to confirm", ex.ultimo_erro)
        self.assertIn("DICA", core.dica_para_erro(ex.ultimo_erro))

    def test_cancelar_encerra_o_processo(self):
        primeiro = threading.Event()
        ex = core.Execucao(core.montar_comando_download("lento", "/tmp/x"),
                           ao_progresso=lambda p, t: primeiro.set())
        resultado = []
        t = threading.Thread(target=lambda: resultado.append(ex.rodar()))
        t.start()
        self.assertTrue(primeiro.wait(10))
        inicio = time.time()
        ex.cancelar()
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertLess(time.time() - inicio, 8)
        self.assertTrue(ex.cancelado)

    def test_cancelar_antes_de_iniciar(self):
        ex = core.Execucao(core.montar_comando_download("ok", "/tmp/x"))
        ex.cancelar()
        self.assertEqual(ex.rodar(), -1)

    def test_sem_ytdlp_levanta_erro(self):
        core.comando_ytdlp = lambda: None
        with self.assertRaises(FileNotFoundError):
            core.montar_comando_download("URL", "/tmp/x")


if __name__ == "__main__":
    unittest.main(verbosity=2)
