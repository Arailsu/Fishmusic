import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import faixas  # noqa: E402

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")


def sonda(arquivo):
    """Lê formato e streams de um arquivo com o ffprobe."""
    r = subprocess.run([FFPROBE, "-v", "error", "-print_format", "json", "-show_format",
                        "-show_streams", str(arquivo)], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def gerar_midia(pasta, segundos=6):
    """Gera um MP3 de teste (tom de 440 Hz) e uma capa JPG 320x180."""
    mp3, capa = Path(pasta) / "set.mp3", Path(pasta) / "set.jpg"
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", f"sine=frequency=440:duration={segundos}", "-b:a", "128k",
                    "-metadata", "artist=DJ Teste", str(mp3)], check=True)
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-f", "lavfi",
                    "-i", "color=c=red:s=320x180", "-frames:v", "1", str(capa)], check=True)
    return mp3, capa


class TesteNomes(unittest.TestCase):
    def test_caracteres_invalidos(self):
        self.assertEqual(faixas.nome_seguro('Intro: A/B?'), "Intro- A-B")
        self.assertEqual(faixas.nome_seguro('  Faixa "1" <ao vivo>.  '), "Faixa 1 ao vivo")

    def test_nome_reservado_e_vazio(self):
        self.assertEqual(faixas.nome_seguro("CON"), "_CON")
        self.assertEqual(faixas.nome_seguro("???"), "faixa")

    def test_nome_unico(self):
        usados = set()
        self.assertEqual(faixas.nome_unico("Música", usados), "Música")
        self.assertEqual(faixas.nome_unico("música", usados), "música (2)")
        self.assertEqual(faixas.nome_unico("Música", usados), "Música (3)")

    def test_ler_capitulos(self):
        with tempfile.TemporaryDirectory() as d:
            j = Path(d) / "x.info.json"
            j.write_text(json.dumps({
                "title": "Meu Set", "duration": 300,
                "chapters": [
                    {"start_time": 0, "end_time": 100, "title": "A"},
                    {"start_time": 100, "end_time": None, "title": ""},   # fim = duração
                    {"start_time": 250, "end_time": 250, "title": "inválido"},
                ]}), encoding="utf-8")
            titulo, caps = faixas.ler_capitulos(j)
        self.assertEqual(titulo, "Meu Set")
        self.assertEqual([(c.inicio, c.fim, c.titulo) for c in caps],
                         [(0, 100, "A"), (100, 300, "Faixa 2")])

    def test_sem_capitulos(self):
        with tempfile.TemporaryDirectory() as d:
            j = Path(d) / "x.info.json"
            j.write_text(json.dumps({"title": "Sem caps", "chapters": None}), encoding="utf-8")
            self.assertEqual(faixas.ler_capitulos(j)[1], [])


@unittest.skipUnless(FFMPEG and FFPROBE, "ffmpeg/ffprobe não encontrados")
class TesteCorte(unittest.TestCase):
    def test_divide_com_tags_e_capa(self):
        with tempfile.TemporaryDirectory() as d:
            mp3, capa = gerar_midia(d)
            caps = [faixas.Capitulo(0, 2, "Intro: A/B?"), faixas.Capitulo(2, 4, "Segunda"),
                    faixas.Capitulo(4, 6, "Final")]
            progresso = []
            div = faixas.Divisor(FFMPEG, ao_progresso=lambda p, t: progresso.append(p))
            criados = div.dividir(mp3, caps, Path(d) / "saida", album="Set de Teste", capa=capa)

            self.assertEqual([c.name for c in criados], ["Intro- A-B.mp3", "Segunda.mp3", "Final.mp3"])
            self.assertEqual(progresso[-1], 100.0)
            for i, arq in enumerate(criados, 1):
                info = sonda(arq)
                tags = {k.lower(): v for k, v in info["format"].get("tags", {}).items()}
                self.assertEqual(tags["title"], caps[i - 1].titulo)
                self.assertEqual(tags["track"], f"{i}/3")
                self.assertEqual(tags["album"], "Set de Teste")
                self.assertEqual(tags.get("artist"), "DJ Teste")          # herdada do MP3 original
                tipos = [s["codec_type"] for s in info["streams"]]
                self.assertIn("audio", tipos)
                self.assertIn("video", tipos)                             # capa embutida (APIC)
                self.assertAlmostEqual(float(info["format"]["duration"]), 2.0, delta=0.15)

    def test_divide_sem_capa(self):
        with tempfile.TemporaryDirectory() as d:
            mp3, _ = gerar_midia(d, 4)
            criados = faixas.Divisor(FFMPEG).dividir(
                mp3, [faixas.Capitulo(0, 2, "A"), faixas.Capitulo(2, 4, "B")], Path(d) / "s", album="X")
            for arq in criados:
                self.assertEqual([s["codec_type"] for s in sonda(arq)["streams"]], ["audio"])

    def test_erro_do_ffmpeg_vira_excecao(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(faixas.ErroDivisao):
                faixas.Divisor(FFMPEG).dividir(Path(d) / "nao_existe.mp3",
                                               [faixas.Capitulo(0, 2, "A")], Path(d) / "s")

    def test_cancelar_antes_de_comecar(self):
        with tempfile.TemporaryDirectory() as d:
            mp3, _ = gerar_midia(d, 4)
            div = faixas.Divisor(FFMPEG)
            div.cancelar()
            self.assertEqual(div.dividir(mp3, [faixas.Capitulo(0, 2, "A")], Path(d) / "s"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
