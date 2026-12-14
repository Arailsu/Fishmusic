"""Testa a lógica da interface com um Tkinter simulado (não valida a aparência)."""
import importlib
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_tk  # noqa: E402

MODULOS_GUI = ("fishmusic", "widgets")


class TarefaFalsa:
    """Substitui core.TarefaDownload: a URL define o comportamento."""
    instancias = []

    def __init__(self, url, pasta, **kw):
        self.url, self.kw = url, kw
        self.cancelado, self.ultimo_erro, self.mensagem_sucesso = False, "", None
        self.pasta_resultado = Path(pasta)
        self.iniciou, self.liberar = threading.Event(), threading.Event()
        TarefaFalsa.instancias.append(self)

    def rodar(self):
        self.iniciou.set()
        self.kw["ao_log"]("[ExtractAudio] Destination: /x/Minha Música.mp3")
        self.kw["ao_progresso"](42.0, "Baixando... 42%")
        if self.url.endswith("espera"):
            self.liberar.wait(5)
        if self.cancelado:
            return -1
        if self.url.endswith("erro"):
            self.ultimo_erro = "ERROR: [youtube] abc: Sign in to confirm you’re not a bot."
            return 1
        self.mensagem_sucesso = "Download concluído! (simulado)"
        return 0

    def cancelar(self):
        self.cancelado = True
        self.liberar.set()


class ExecucaoFalsa:
    def __init__(self, args, ao_log=None, ao_progresso=None):
        self.ultimo_erro = ""

    def rodar(self):
        return 0


class TesteGUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._antigos = fake_tk.instalar()
        for nome in MODULOS_GUI:
            sys.modules.pop(nome, None)
        cls.fm = importlib.import_module("fishmusic")
        cls.mb = sys.modules["tkinter.messagebox"]
        cls.fd = sys.modules["tkinter.filedialog"]

    @classmethod
    def tearDownClass(cls):
        for nome in MODULOS_GUI:
            sys.modules.pop(nome, None)
        fake_tk.desinstalar(cls._antigos)

    def setUp(self):
        fm = self.fm
        self._dir = tempfile.TemporaryDirectory()
        self.arq_cfg = Path(self._dir.name) / "config.json"
        self._orig = (fm.configuracao.arquivo_configuracao, fm.core.comando_ytdlp, fm.core.localizar_ffmpeg,
                      fm.core.TarefaDownload, fm.core.comando_atualizacao, fm.core.Execucao)
        fm.configuracao.arquivo_configuracao = lambda: self.arq_cfg
        fm.core.comando_ytdlp = lambda: ["yt-dlp-falso"]
        fm.core.localizar_ffmpeg = lambda: "/usr/bin/ffmpeg"
        fm.core.TarefaDownload = TarefaFalsa
        fm.core.comando_atualizacao = lambda: ["atualizar-falso"]
        fm.core.Execucao = ExecucaoFalsa
        TarefaFalsa.instancias.clear()
        self.mb.chamadas.clear()
        self.mb.resposta_askyesno = True
        self.app = fm.App()

    def tearDown(self):
        for t in TarefaFalsa.instancias:
            t.liberar.set()
        fm = self.fm
        (fm.configuracao.arquivo_configuracao, fm.core.comando_ytdlp, fm.core.localizar_ffmpeg,
         fm.core.TarefaDownload, fm.core.comando_atualizacao, fm.core.Execucao) = self._orig
        self._dir.cleanup()

    # ---- utilidades
    def baixar(self, pagina, url):
        pagina.var_url.set(url)
        pagina.baixar()

    def esperar(self, pagina):
        pagina.thread.join(5)
        self.assertFalse(pagina.thread.is_alive())

    def processar(self):
        self.app._processar_fila()

    # ---- testes
    def test_abre_com_uma_aba_visivel(self):
        self.assertEqual(len(self.app.paginas), 1)
        self.assertTrue(self.app.paginas[0].visivel)
        self.assertIs(self.app.ativa, self.app.paginas[0])
        self.assertEqual(self.app.title(), "fishmusic")

    def test_nova_aba_troca_a_pagina_visivel(self):
        primeira = self.app.paginas[0]
        segunda = self.app.nova_aba()
        self.assertEqual(len(self.app.paginas), 2)
        self.assertTrue(segunda.visivel)
        self.assertFalse(primeira.visivel)
        self.app.selecionar(primeira)
        self.assertTrue(primeira.visivel)
        self.assertFalse(segunda.visivel)

    def test_clique_na_aba_seleciona(self):
        p1 = self.app.paginas[0]
        p2 = self.app.nova_aba()
        self.app.barra_abas.abas[p1]["rotulo"].disparar("<Button-1>")
        self.assertIs(self.app.ativa, p1)
        self.assertTrue(p1.visivel and not p2.visivel)

    def test_duas_abas_baixam_ao_mesmo_tempo(self):
        p1 = self.app.paginas[0]
        p2 = self.app.nova_aba()
        self.baixar(p1, "https://youtu.be/a-espera")
        self.baixar(p2, "https://youtu.be/b-espera")
        for t in TarefaFalsa.instancias:
            self.assertTrue(t.iniciou.wait(5))
        self.assertTrue(p1.ocupada and p2.ocupada)             # as duas rodando juntas
        self.assertEqual(self.app.rodape.cget("text"), "2 downloads em andamento")
        for t in TarefaFalsa.instancias:
            t.liberar.set()
        self.esperar(p1)
        self.esperar(p2)
        self.processar()
        self.assertEqual((p1.estado, p2.estado), ("concluido", "concluido"))
        self.assertFalse(p1.ocupada or p2.ocupada)
        self.assertEqual(self.app.rodape.cget("text"), "Nenhum download em andamento")
        self.assertEqual(self.app.barra_abas.titulos[p1], "Minha Música")   # título vindo do log
        self.assertIn("Download concluído", p1.var_status.get())

    def test_cancelar_so_afeta_a_propria_aba(self):
        p1 = self.app.paginas[0]
        p2 = self.app.nova_aba()
        self.baixar(p1, "https://youtu.be/a-espera")
        self.baixar(p2, "https://youtu.be/b-espera")
        for t in TarefaFalsa.instancias:
            t.iniciou.wait(5)
        p1.cancelar()
        self.esperar(p1)
        self.processar()
        self.assertEqual(p1.estado, "cancelado")
        self.assertTrue(p2.ocupada)                              # a outra continua baixando
        TarefaFalsa.instancias[1].liberar.set()
        self.esperar(p2)
        self.processar()
        self.assertEqual(p2.estado, "concluido")

    def test_erro_mostra_dica(self):
        p = self.app.paginas[0]
        self.baixar(p, "https://youtu.be/x-erro")
        self.esperar(p)
        self.processar()
        self.assertEqual(p.estado, "erro")
        self.assertIn("DICA", p.log.conteudo)
        self.assertFalse(p.ocupada)

    def test_link_invalido_nao_inicia(self):
        p = self.app.paginas[0]
        self.baixar(p, "isto nao e um link")
        self.assertEqual(TarefaFalsa.instancias, [])
        self.assertEqual(self.mb.chamadas[-1][0], "warning")

    def test_sem_ytdlp_avisa_e_nao_inicia(self):
        self.fm.core.comando_ytdlp = lambda: None
        p = self.app.paginas[0]
        self.baixar(p, "https://youtu.be/a")
        self.assertEqual(TarefaFalsa.instancias, [])
        self.assertEqual(self.mb.chamadas[-1][0], "error")

    def test_dividir_sem_ffmpeg_avisa(self):
        self.fm.core.localizar_ffmpeg = lambda: None
        p = self.app.paginas[0]
        p.var_dividir.set(True)
        self.baixar(p, "https://youtu.be/a")
        self.assertEqual(TarefaFalsa.instancias, [])
        self.assertEqual(self.mb.chamadas[-1][0], "error")

    def test_fechar_aba_ocupada_pergunta_antes(self):
        p1 = self.app.paginas[0]
        p2 = self.app.nova_aba()
        self.baixar(p2, "https://youtu.be/b-espera")
        TarefaFalsa.instancias[0].iniciou.wait(5)
        self.mb.resposta_askyesno = False
        self.app.fechar_aba(p2)
        self.assertEqual(len(self.app.paginas), 2)               # o usuário recusou
        self.assertFalse(TarefaFalsa.instancias[0].cancelado)
        self.mb.resposta_askyesno = True
        self.app.fechar_aba(p2)
        self.assertEqual(self.app.paginas, [p1])
        self.assertTrue(TarefaFalsa.instancias[0].cancelado)     # o download foi cancelado
        self.assertTrue(p1.visivel)
        self.assertNotIn(p2, self.app.barra_abas.abas)
        p2.thread.join(5)
        self.processar()                                         # mensagens tardias são ignoradas

    def test_fechar_ultima_aba_cria_outra(self):
        antiga = self.app.paginas[0]
        self.app.fechar_aba(antiga)
        self.assertEqual(len(self.app.paginas), 1)
        self.assertIsNot(self.app.paginas[0], antiga)

    def test_limite_de_abas(self):
        for _ in range(self.fm.MAX_ABAS - 1):
            self.assertIsNotNone(self.app.nova_aba())
        self.assertIsNone(self.app.nova_aba())
        self.assertEqual(self.mb.chamadas[-1][0], "info")

    def test_dividir_desativa_playlist_e_ativa_manter(self):
        p = self.app.paginas[0]
        self.assertEqual(p.chk_manter.cget("state"), "disabled")
        p.var_dividir.set(True)
        p._atualizar_controles()
        self.assertEqual(p.chk_playlist.cget("state"), "disabled")
        self.assertEqual(p.chk_manter.cget("state"), "normal")

    def test_controles_bloqueados_durante_o_download(self):
        p = self.app.paginas[0]
        self.baixar(p, "https://youtu.be/a-espera")
        TarefaFalsa.instancias[0].iniciou.wait(5)
        self.assertFalse(p.btn_baixar.ativo)
        self.assertTrue(p.btn_cancelar.ativo)
        self.assertEqual(p.entrada.cget("state"), "readonly")
        TarefaFalsa.instancias[0].liberar.set()
        self.esperar(p)
        self.processar()
        self.assertTrue(p.btn_baixar.ativo)
        self.assertFalse(p.btn_cancelar.ativo)
        self.assertEqual(p.entrada.cget("state"), "normal")

    def test_colar_usa_a_area_de_transferencia(self):
        p = self.app.paginas[0]
        self.fm.tk.Tk.area_transferencia = "  https://youtu.be/colado  \n"
        p.colar()
        self.assertEqual(p.var_url.get(), "https://youtu.be/colado")
        self.fm.tk.Tk.area_transferencia = None
        p.colar()                                                # sem conteúdo: não quebra
        self.assertEqual(p.var_url.get(), "https://youtu.be/colado")

    def test_tarefa_recebe_as_configuracoes(self):
        self.app.cfg.update(bitrate="192K", embutir_capa=False, cookies_navegador="firefox",
                            pasta_destino=str(Path(self._dir.name) / "musicas"))
        p = self.app.paginas[0]
        self.baixar(p, "https://youtu.be/a")
        self.esperar(p)
        kw = TarefaFalsa.instancias[0].kw
        self.assertEqual((kw["bitrate"], kw["embutir_capa"], kw["cookies_navegador"]),
                         ("192K", False, "firefox"))
        self.assertTrue((Path(self._dir.name) / "musicas").is_dir())   # a pasta foi criada

    def test_ultimas_opcoes_das_abas_ficam_salvas(self):
        p = self.app.paginas[0]
        p.var_dividir.set(True)
        p.var_manter.set(True)
        self.baixar(p, "https://youtu.be/a")
        self.esperar(p)
        outro = self.fm.App()                                    # "reabrir o app"
        nova = outro.paginas[0]
        self.assertTrue(nova.var_dividir.get() and nova.var_manter.get())
        self.assertFalse(nova.var_playlist.get())

    def test_janela_de_configuracoes_salva_e_aplica(self):
        self.app.abrir_configuracoes()
        dlg = self.app.janela_config
        dlg.var_pasta.set("/minhas/musicas")
        dlg.var_bitrate.set("192 kbps")
        dlg.var_embutir.set(False)
        dlg.var_salvar.set(False)
        dlg.var_nav.set("firefox")
        dlg.var_cookies.set("/c.txt")
        dlg.salvar()
        cfg = self.app.cfg
        self.assertEqual((cfg["pasta_destino"], cfg["bitrate"], cfg["embutir_capa"], cfg["salvar_capa"],
                          cfg["cookies_navegador"], cfg["cookies_arquivo"]),
                         ("/minhas/musicas", "192K", False, False, "firefox", "/c.txt"))
        self.assertTrue(dlg.destruido)
        self.assertIn("/minhas/musicas", self.app.paginas[0].lbl_resumo.cget("text"))
        self.assertIn("192 kbps", self.app.paginas[0].lbl_resumo.cget("text"))
        recarregada = self.fm.configuracao.carregar()                 # o que foi gravado no disco
        self.assertEqual(recarregada["bitrate"], "192K")
        self.assertEqual(recarregada["cookies_navegador"], "firefox")
        self.assertEqual(self.fm.App().cfg["pasta_destino"], "/minhas/musicas")

    def test_configuracoes_nao_abre_duas_janelas(self):
        self.app.abrir_configuracoes()
        primeira = self.app.janela_config
        self.app.abrir_configuracoes()
        self.assertIs(self.app.janela_config, primeira)
        primeira.destroy()
        self.app.abrir_configuracoes()
        self.assertIsNot(self.app.janela_config, primeira)

    def test_pasta_vazia_nao_salva(self):
        self.app.abrir_configuracoes()
        dlg = self.app.janela_config
        dlg.var_pasta.set("   ")
        dlg.salvar()
        self.assertFalse(dlg.destruido)
        self.assertEqual(self.mb.chamadas[-1][0], "warning")

    def test_escolher_pasta_e_cookies(self):
        self.app.abrir_configuracoes()
        dlg = self.app.janela_config
        self.fd.retorno = "/escolhida"
        dlg.escolher_pasta()
        dlg.escolher_cookies()
        self.assertEqual((dlg.var_pasta.get(), dlg.var_cookies.get()), ("/escolhida", "/escolhida"))
        self.fd.retorno = ""
        dlg.escolher_pasta()                                       # cancelou o seletor: mantém
        self.assertEqual(dlg.var_pasta.get(), "/escolhida")

    def test_atualizar_ytdlp_pela_janela(self):
        self.app.abrir_configuracoes()
        dlg = self.app.janela_config
        dlg.atualizar_ytdlp()
        for _ in range(200):
            if self.app.fila.qsize():
                break
            time.sleep(0.01)
        self.processar()
        self.assertIn("atualizado com sucesso", dlg.var_update.get())
        self.assertTrue(dlg.btn_atualizar.ativo)

    def test_janela_lembra_tamanho_e_posicao(self):
        self.app.geometry("1000x700+30+40")
        self.app._ao_fechar()
        self.assertTrue(self.app.destruido)
        self.assertEqual(self.fm.configuracao.carregar()["janela"],
                         {"largura": 1000, "altura": 700, "x": 30, "y": 40})
        novo = self.fm.App()
        self.assertEqual(novo.geometry(), "1000x700+30+40")

    def test_fechar_app_ocupado_pergunta(self):
        p = self.app.paginas[0]
        self.baixar(p, "https://youtu.be/a-espera")
        TarefaFalsa.instancias[0].iniciou.wait(5)
        self.mb.resposta_askyesno = False
        self.app._ao_fechar()
        self.assertFalse(self.app.destruido)
        self.mb.resposta_askyesno = True
        self.app._ao_fechar()
        self.assertTrue(self.app.destruido)
        self.assertTrue(TarefaFalsa.instancias[0].cancelado)

    def test_posicao_fora_da_tela_e_corrigida(self):
        cfg = self.fm.configuracao.padroes()
        cfg["janela"] = {"largura": 900, "altura": 700, "x": 5000, "y": 5000}
        self.fm.configuracao.salvar(cfg)
        novo = self.fm.App()
        x = int(novo.geometry().split("+")[1])
        self.assertLessEqual(x, 1920 - 120)


    # ---- componentes visuais (só a lógica; a aparência precisa de olhos humanos)
    def test_botao_so_dispara_ao_soltar_dentro(self):
        cliques = []
        b = self.fm.widgets.BotaoDegrade(self.app, "X", lambda: cliques.append(1), largura=100, altura=40)
        b.disparar("<ButtonPress-1>")
        b.disparar("<ButtonRelease-1>", x=10, y=10)
        self.assertEqual(cliques, [1])
        b.disparar("<ButtonPress-1>")
        b.disparar("<ButtonRelease-1>", x=500, y=10)        # soltou fora do botão
        self.assertEqual(cliques, [1])
        b.habilitar(False)
        b.disparar("<ButtonPress-1>")
        b.disparar("<ButtonRelease-1>", x=10, y=10)
        self.assertEqual(cliques, [1])                        # desabilitado: ignora
        self.assertFalse(b.ativo)

    def test_barra_de_progresso_limita_valores(self):
        barra = self.fm.widgets.BarraProgresso(self.app)
        barra.definir(150)
        self.assertEqual(barra._valor, 100.0)
        barra.definir(-5)
        self.assertEqual(barra._valor, 0.0)
        barra.disparar("<Configure>", width=400)
        self.assertEqual(barra._largura, 400)
        barra.definir(50)

    def test_cabecalho_redesenha_ao_redimensionar(self):
        cab = self.app.cabecalho
        cab.disparar("<Configure>", width=900)
        self.assertEqual(len(cab.agendados), 1)               # redesenho agendado (debounce)
        cab.disparar("<Configure>", width=910)
        self.assertEqual(len(cab.agendados), 1)               # o anterior foi cancelado
        for func, args in list(cab.agendados.values()):
            func(*args)
        self.assertIsNone(cab._agendado)

    def test_degrade_horizontal(self):
        class Registro:
            def __init__(self):
                self.retangulos = []

            def create_rectangle(self, x0, y0, x1, y1, **kw):
                self.retangulos.append((x0, y0, x1, y1, kw["fill"]))
        reg = Registro()
        self.fm.widgets.degrade_horizontal(reg, 100, 40, ["#000000", "#ffffff"], raio=20)
        self.assertEqual(len(reg.retangulos), 100)
        self.assertEqual(reg.retangulos[0][4], "#000000")
        self.assertEqual(reg.retangulos[-1][4], "#ffffff")
        self.assertGreater(reg.retangulos[0][1], 0)           # ponta arredondada recua
        self.assertEqual(reg.retangulos[50][1], 0)            # meio da barra: sem recuo
        reg2 = Registro()
        self.fm.widgets.degrade_horizontal(reg2, 100, 40, ["#000000", "#ffffff"], ate=30)
        self.assertEqual(len(reg2.retangulos), 30)             # preenche só até 30


    def test_abrir_pasta_usa_a_pasta_do_resultado(self):
        chamadas = []
        original = self.fm.abrir_pasta
        self.fm.abrir_pasta = lambda pasta, pai=None: chamadas.append(Path(pasta))
        try:
            p = self.app.paginas[0]
            p.abrir_pasta()                                       # antes de baixar: pasta de destino
            self.assertEqual(chamadas[-1], Path(self.app.cfg["pasta_destino"]).expanduser())
            p.pasta_resultado = Path("/resultado")
            p.abrir_pasta()
            self.assertEqual(chamadas[-1], Path("/resultado"))
        finally:
            self.fm.abrir_pasta = original

    def test_funcao_abrir_pasta_cria_e_abre(self):
        lancados = []
        original = self.fm.subprocess.Popen
        self.fm.subprocess.Popen = lambda args, **kw: lancados.append(args)
        try:
            alvo = Path(self._dir.name) / "nova" / "pasta"
            self.fm.abrir_pasta(alvo)
        finally:
            self.fm.subprocess.Popen = original
        self.assertTrue(alvo.is_dir())                            # criou a pasta que faltava
        self.assertEqual(lancados[0][1], str(alvo))               # e pediu ao sistema para abri-la

    def test_aviso_de_componentes_ausentes(self):
        self.fm.core.comando_ytdlp = lambda: None
        self.fm.core.localizar_ffmpeg = lambda: None
        original = self.fm.shutil.which
        self.fm.shutil.which = lambda nome: None
        try:
            self.app._verificar_dependencias()
        finally:
            self.fm.shutil.which = original
        tipo, _titulo, mensagem = self.mb.chamadas[-1]
        self.assertEqual(tipo, "warning")
        for item in ("yt-dlp", "ffmpeg", "Deno"):
            self.assertIn(item, mensagem)

    def test_sem_aviso_quando_esta_tudo_instalado(self):
        original = self.fm.shutil.which
        self.fm.shutil.which = lambda nome: "/usr/bin/" + nome
        try:
            self.app._verificar_dependencias()
        finally:
            self.fm.shutil.which = original
        self.assertEqual(self.mb.chamadas, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
