import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import configuracao  # noqa: E402


class TesteConfiguracao(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.arq = Path(self._dir.name) / "sub" / "config.json"

    def tearDown(self):
        self._dir.cleanup()

    def test_sem_arquivo_usa_padroes(self):
        self.assertEqual(configuracao.carregar(self.arq), configuracao.padroes())

    def test_salvar_e_carregar(self):
        cfg = configuracao.padroes()
        cfg.update(pasta_destino="/musicas", bitrate="192K", salvar_capa=False,
                   cookies_navegador="firefox", ultimo_dividir=True)
        cfg["janela"] = {"largura": 1200, "altura": 800, "x": 50, "y": 60}
        self.assertTrue(configuracao.salvar(cfg, self.arq))   # cria a pasta que faltava
        self.assertEqual(configuracao.carregar(self.arq), cfg)

    def test_acentos_sao_preservados(self):
        cfg = configuracao.padroes()
        cfg["pasta_destino"] = "C:/Users/João/Músicas"
        configuracao.salvar(cfg, self.arq)
        self.assertIn("João", self.arq.read_text(encoding="utf-8"))
        self.assertEqual(configuracao.carregar(self.arq)["pasta_destino"], "C:/Users/João/Músicas")

    def test_json_corrompido_volta_ao_padrao(self):
        self.arq.parent.mkdir(parents=True)
        self.arq.write_text("{ isto não é json", encoding="utf-8")
        self.assertEqual(configuracao.carregar(self.arq), configuracao.padroes())

    def test_raiz_que_nao_e_objeto(self):
        self.arq.parent.mkdir(parents=True)
        self.arq.write_text("[1, 2, 3]", encoding="utf-8")
        self.assertEqual(configuracao.carregar(self.arq), configuracao.padroes())

    def test_valores_invalidos_sao_substituidos(self):
        self.arq.parent.mkdir(parents=True)
        self.arq.write_text(json.dumps({
            "bitrate": "999K", "cookies_navegador": "netscape", "embutir_capa": "sim",
            "pasta_destino": "   ", "salvar_capa": False, "chave_desconhecida": 1,
            "janela": {"largura": "grande", "altura": 50, "x": 10},
        }), encoding="utf-8")
        cfg = configuracao.carregar(self.arq)
        padrao = configuracao.padroes()
        self.assertEqual(cfg["bitrate"], padrao["bitrate"])
        self.assertEqual(cfg["cookies_navegador"], padrao["cookies_navegador"])
        self.assertEqual(cfg["embutir_capa"], padrao["embutir_capa"])
        self.assertEqual(cfg["pasta_destino"], padrao["pasta_destino"])
        self.assertFalse(cfg["salvar_capa"])                       # este era válido
        self.assertNotIn("chave_desconhecida", cfg)
        self.assertEqual(cfg["janela"]["largura"], padrao["janela"]["largura"])
        self.assertEqual(cfg["janela"]["altura"], configuracao.JANELA_MIN[1])  # limitado ao mínimo
        self.assertIsNone(cfg["janela"]["x"])                      # x sem y é descartado

    def test_chaves_novas_ganham_padrao(self):
        self.arq.parent.mkdir(parents=True)
        self.arq.write_text(json.dumps({"bitrate": "256K"}), encoding="utf-8")
        cfg = configuracao.carregar(self.arq)
        self.assertEqual(cfg["bitrate"], "256K")
        self.assertEqual(set(cfg), set(configuracao.padroes()))

    def test_falha_ao_salvar_devolve_false_e_nao_deixa_temporario(self):
        bloqueio = Path(self._dir.name) / "arquivo"
        bloqueio.write_text("x")                    # uma pasta não pode ser criada dentro de um arquivo
        self.assertFalse(configuracao.salvar(configuracao.padroes(), bloqueio / "config.json"))
        self.assertEqual([p.name for p in Path(self._dir.name).iterdir()], ["arquivo"])

    def test_nenhum_temporario_sobra_apos_salvar(self):
        configuracao.salvar(configuracao.padroes(), self.arq)
        self.assertEqual([p.name for p in self.arq.parent.iterdir()], ["config.json"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
