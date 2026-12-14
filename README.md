# fishmusic 🐟

Baixe músicas do YouTube em **MP3** com uma interface em roxo e laranja: várias abas para baixar músicas, playlists e sets ao mesmo tempo, capa do vídeo gravada no arquivo e as suas configurações salvas para a próxima vez. Feito em Python com [yt-dlp](https://github.com/yt-dlp/yt-dlp), para **Windows** e **Linux**.

## Recursos

- **Abas independentes**: cada aba baixa um link (música, playlist ou set) ao mesmo tempo que as outras, com progresso, registro e botão de cancelar próprios
- **MP3 em alta qualidade** (320 kbps por padrão; 256, 192 e 128 kbps nas configurações)
- **Arquivo salvo apenas com o título**: `Título do vídeo.mp3`
- **Capa do vídeo** gravada dentro do MP3 e/ou salva como `Título do vídeo.jpg` ao lado
- **Playlists**: álbum = nome da playlist e faixas numeradas na ordem da playlist (ex.: `3/12`)
- **Sets divididos em faixas**: um MP3 por capítulo do vídeo, com título, número da faixa, álbum e capa
- **Janela de configurações**: pasta de destino, qualidade, capas, cookies e atualização do yt-dlp
- **Configurações lembradas**: pasta, qualidade, capas, cookies, últimas opções das abas e o tamanho e a posição da janela
- Instalador para Windows e instalação automática no Linux

> O YouTube entrega o áudio em formatos com perda (AAC/Opus). O MP3 a 320 kbps preserva o máximo possível, mas não cria qualidade que não existia na origem.

## Instalação

### Windows 10/11 (instalador, recomendado)

1. Abra a página de [**Releases**](https://github.com/SEU_USUARIO/fishmusic/releases) e baixe o `fishmusic-Setup-x.y.z.exe`.
2. Execute o instalador e siga as telas. Não precisa de Python, ffmpeg nem Deno: tudo já vai dentro do programa.
3. Abra **fishmusic** pelo Menu Iniciar ou pela Área de Trabalho.

O instalador é para o usuário atual (não pede administrador). Como o executável não é assinado digitalmente, o Windows pode exibir o aviso do SmartScreen ("O Windows protegeu seu computador"): clique em **Mais informações → Executar assim mesmo**.

Prefere não instalar? Na mesma página há também a **versão portátil** (`fishmusic-portatil-x.y.z.zip`): extraia e abra o `fishmusic.exe`.

### Windows 10/11 (com Python, via script)

1. Instale o [Python](https://www.python.org/downloads/) marcando **"Add python.exe to PATH"**.
2. Baixe ou clone o projeto.
3. Dê dois cliques em **`instalar_windows.bat`**.

O script cria o ambiente virtual, instala o yt-dlp, instala o ffmpeg e o Deno via `winget` (se necessário) e cria o atalho **fishmusic** na Área de Trabalho e no Menu Iniciar.

> Se o ffmpeg ou o Deno foram instalados agora, saia e entre no Windows novamente (ou reinicie) para que sejam reconhecidos.

### Linux (Debian/Ubuntu)

```bash
git clone https://github.com/SEU_USUARIO/fishmusic.git
cd fishmusic
bash instalar.sh
```

O script instala `python3-venv`, `python3-tk`, `ffmpeg`, `curl` e `unzip` pelo apt, instala o [Deno](https://deno.com) (necessário para o YouTube), cria o ambiente virtual, instala o yt-dlp e cria o atalho **fishmusic** no menu de aplicativos, além do comando `fishmusic` no terminal.

### Instalação manual (qualquer sistema)

```bash
python -m venv venv
# Linux:   source venv/bin/activate
# Windows: venv\Scripts\activate
pip install -r requirements.txt
python fishmusic.py
```

É preciso ter o [ffmpeg](https://ffmpeg.org/download.html) e o [Deno](https://docs.deno.com/runtime/getting_started/installation/) instalados e acessíveis no PATH.

## Como usar

1. Cole o link do YouTube (ou use o botão **Colar**) e clique em **Baixar MP3** (ou pressione Enter).
2. Para baixar outra coisa ao mesmo tempo, clique em **+ Nova aba** e repita. Cada aba mostra uma bolinha de estado: laranja (baixando), verde (concluído), vermelha (erro) e cinza (cancelado ou parado).
3. Ao terminar, **Abrir pasta** mostra os arquivos. A aba passa a se chamar como a música baixada.
4. Marque **Baixar playlist inteira** para playlists ou **Dividir em faixas** para sets (veja abaixo).

Fechar uma aba que está baixando, ou o programa com downloads em andamento, pede confirmação antes de cancelar.

### Configurações (botão ⚙ no topo)

| Opção | O que faz |
|---|---|
| Pasta de destino | Onde os MP3 são salvos (padrão: sua pasta Músicas) |
| Qualidade | 320, 256, 192 ou 128 kbps |
| Capa | Embutir no MP3 e/ou salvar como `.jpg` ao lado |
| Cookies | Navegador ou `cookies.txt`, só se o YouTube pedir login |
| Componentes | Mostra se yt-dlp, ffmpeg e Deno foram encontrados e atualiza o yt-dlp |

As configurações são salvas automaticamente em:

- Windows: `%APPDATA%\fishmusic\config.json`
- Linux: `~/.config/fishmusic/config.json`

Se o arquivo for apagado ou ficar corrompido, o app volta aos valores padrão sem dar erro.

### Linha de comando

A versão em terminal usa o mesmo núcleo e, por padrão, as mesmas configurações salvas pelo app:

```bash
python fishmusic_cli.py "URL"                          # MP3 na pasta configurada, com capa
python fishmusic_cli.py "URL" -o ./musicas --bitrate 256K
python fishmusic_cli.py "URL" --playlist               # playlist inteira
python fishmusic_cli.py "URL" --dividir                # set -> uma faixa por capítulo
python fishmusic_cli.py "URL" --dividir --manter-completo
python fishmusic_cli.py "URL" --sem-capa-arquivo       # só embute a capa no MP3
python fishmusic_cli.py "URL" --cookies-navegador firefox
```

## Tags nas faixas

| Situação | Título | Álbum | Faixa | Capa |
|---|---|---|---|---|
| Vídeo solto | título do vídeo | (não definido) | (não definida) | capa do vídeo |
| Playlist | título de cada vídeo | nome da playlist | posição/total, na ordem da playlist | capa de cada vídeo |
| Set dividido em faixas | título do capítulo | título do set | número do capítulo/total | capa do vídeo |

Os players de música usam o álbum e o número da faixa para agrupar e ordenar. As tags de playlist só são gravadas quando o link é realmente de uma playlist (contém `list=` ou é uma página `/playlist`).

Para conferir as tags de um arquivo (precisa do ffmpeg): `ffprobe -show_entries format_tags -of default arquivo.mp3`.

## Dividir um set em faixas

Marque **"Dividir em faixas"** (ou use `--dividir` na linha de comando) ao baixar um set, mix ou álbum de vídeo único que tenha capítulos. O app usa a lista de capítulos do vídeo (os marcadores do YouTube ou a lista de horários na descrição, que o yt-dlp reconhece automaticamente).

- Cada faixa é um MP3 com o **título do capítulo** no nome do arquivo (ex.: `Nome da música.mp3`), sem numeração no nome.
- As faixas vão para uma **pasta com o título do vídeo**, e cada uma recebe as tags de título, **número da faixa**, álbum (título do set) e a **capa do vídeo**, se "Embutir no MP3" estiver ativo nas configurações.
- Com "Salvar como imagem" ativo, a capa também é gravada como `.jpg` dentro dessa pasta.
- **"Manter também o arquivo completo"** guarda o set inteiro em MP3 na pasta de destino. Por padrão ele é descartado.
- O corte é feito sem reconverter o áudio, então é rápido e não perde qualidade.
- Se o vídeo **não tiver capítulos**, o set é salvo inteiro, como um download comum, e o app avisa.
- A divisão trata o link como um único vídeo: a opção de playlist fica desativada enquanto ela estiver marcada.
- Se algo falhar na divisão, o set completo é mantido para você não perder o download.

> A divisão depende de o vídeo ter capítulos bem definidos. Se os horários da descrição estiverem fora do padrão, o YouTube e o yt-dlp podem não reconhecê-los.

## Atualizando o yt-dlp

O YouTube muda com frequência, e o yt-dlp precisa acompanhar. Se os downloads começarem a falhar, abra **⚙ Configurações → Atualizar yt-dlp**. Funciona no instalador do Windows e nas instalações com Python.

Manualmente, nas instalações com Python:

```bash
# Linux
venv/bin/pip install -U "yt-dlp[default]"

# Windows
venv\Scripts\python.exe -m pip install -U "yt-dlp[default]"
```

## Erro "Sign in to confirm you're not a bot"

É uma proteção do YouTube contra acessos automatizados. Tente, nesta ordem:

1. **Atualize o yt-dlp** (veja acima).
2. **Confirme que o [Deno](https://deno.com) está instalado.** O yt-dlp precisa de um runtime JavaScript para o YouTube. Em **⚙ Configurações → Componentes** aparece se ele foi encontrado.
3. **Use cookies do seu navegador.** Faça login no YouTube em um navegador (o Firefox costuma ser o mais confiável) e escolha-o em **⚙ Configurações → Cookies**. Às vezes é preciso fechar o navegador antes. Alternativa: exporte um `cookies.txt` e selecione o arquivo.
4. Se estiver usando VPN ou proxy, desative-os e teste de novo.

> Os cookies dão acesso à sua conta, então **nunca compartilhe** um `cookies.txt` e não o envie para o GitHub. Há relatos de que o uso intenso de contas com ferramentas automatizadas pode levar o YouTube a sinalizá-las, então use com moderação.

## Problemas comuns

| Problema | Solução |
|---|---|
| Aviso de componentes ausentes ao abrir | Instale o que faltar (ffmpeg, Deno) e reabra o programa (no Windows, reinicie a sessão) |
| `No module named tkinter` (Linux) | `sudo apt install python3-tk` |
| Erro ao baixar de repente | Atualize o yt-dlp (veja acima) |
| Capa não aparece no MP3 | Confirme que "Embutir a capa" está ativo nas configurações e que o ffmpeg está instalado; alguns players só mostram a capa após reabrir a biblioteca |
| Atalho parou de funcionar após mover a pasta | Rode o instalador novamente |
| Quero voltar às configurações padrão | Feche o app e apague o `config.json` (caminho acima) |

## Para desenvolvedores

### Estrutura

| Arquivo | Função |
|---|---|
| `fishmusic.py` | Aplicativo com interface gráfica (Tkinter): abas, configurações e downloads |
| `widgets.py`, `tema.py` | Componentes visuais com degradê (botões, barra, cabeçalho) e paleta roxo/laranja |
| `configuracao.py` | Leitura e gravação das configurações em JSON |
| `ytdlp_core.py` | Núcleo sem interface: localiza o yt-dlp, monta os comandos e executa os downloads |
| `faixas.py` | Divisão do MP3 em faixas pelos capítulos (usa o ffmpeg) |
| `fishmusic_cli.py` | Versão em linha de comando |
| `assets/` | Ícone do app (gerado por `packaging/gerar_icone.py`) |
| `tests/` | Testes (`python -m unittest discover -s tests`) |
| `instalar.sh`, `instalar_windows.bat` | Instaladores com Python (Linux e Windows) |
| `build_windows.bat`, `packaging/` | Geração do `.exe` e do instalador do Windows |
| `.github/workflows/windows.yml` | Build automático e publicação no GitHub Releases |

O yt-dlp é executado como um processo separado: no Windows pelo `yt-dlp.exe` oficial (que se atualiza com `-U`), e nas instalações com Python por `python -m yt_dlp`.

### Testes

```bash
python -m unittest discover -s tests
```

Os testes que dividem sets em faixas precisam do ffmpeg e do ffprobe no PATH (senão são pulados). Os testes da interface usam um Tkinter simulado (`tests/fake_tk.py`): validam a lógica (abas, downloads simultâneos, cancelamento, configurações), mas **não** a aparência.

### Publicar uma nova versão (automático)

```bash
git tag v1.0.0
git push origin v1.0.0
```

O GitHub Actions gera o instalador e a versão portátil e os anexa ao Release. Também dá para rodar manualmente pela aba **Actions → Build Windows → Run workflow**; nesse caso os arquivos ficam disponíveis como *artifact* do job.

### Gerar localmente no Windows

Dê dois cliques em `build_windows.bat` (ou rode `build_windows.bat 1.2.0` para definir a versão). Ele baixa yt-dlp, ffmpeg e Deno, gera o executável com PyInstaller e, se o [Inno Setup 6](https://jrsoftware.org/isinfo.php) estiver instalado, compila o instalador em `_build\installer`.

## Aviso legal

Use esta ferramenta apenas para conteúdo seu, de domínio público, com licença que permita o download, ou conforme permitido pelos termos de uso do YouTube. O autor não se responsabiliza pelo uso indevido. Este programa não é afiliado ao YouTube nem ao Google.

## Licença

[MIT](LICENSE). O instalador do Windows inclui yt-dlp, FFmpeg e Deno; veja [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt).
