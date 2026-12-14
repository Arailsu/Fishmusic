#!/usr/bin/env bash
# Instalador do fishmusic (Debian/Ubuntu)
# Execute dentro da pasta do projeto:
#     bash instalar.sh

set -e

PASTA="$(dirname "$(readlink -f "$0")")"
APP="$PASTA/fishmusic.py"
VENV="$PASTA/venv"
ATALHO="$HOME/.local/share/applications/fishmusic.desktop"

if [ ! -f "$APP" ]; then
    echo "Erro: fishmusic.py não encontrado em $PASTA"
    exit 1
fi

echo "==> Instalando dependências do sistema (pode pedir sua senha)..."
sudo apt install -y python3-venv python3-tk ffmpeg curl unzip

echo "==> Verificando o Deno (necessário para o YouTube)..."
if command -v deno >/dev/null 2>&1 || [ -x "$HOME/.deno/bin/deno" ]; then
    echo "Deno já instalado."
else
    curl -fsSL https://deno.land/install.sh | sh -s -- -y
fi

echo "==> Criando ambiente virtual..."
python3 -m venv "$VENV"

echo "==> Instalando dependências Python..."
"$VENV/bin/pip" install --upgrade -r "$PASTA/requirements.txt"

echo "==> Criando atalho no menu de aplicativos..."
mkdir -p "$(dirname "$ATALHO")"
cat > "$ATALHO" <<EOF
[Desktop Entry]
Type=Application
Name=fishmusic
Comment=Baixar músicas do YouTube em MP3
Exec="$VENV/bin/python" "$APP"
Icon=$PASTA/assets/fishmusic.png
Terminal=false
Categories=AudioVideo;Audio;Network;
EOF
chmod +x "$ATALHO"

echo "==> Criando comando 'fishmusic' no terminal..."
mkdir -p "$HOME/.local/bin"
cat > "$HOME/.local/bin/fishmusic" <<EOF
#!/usr/bin/env bash
exec "$VENV/bin/python" "$APP" "\$@"
EOF
chmod +x "$HOME/.local/bin/fishmusic"

echo
echo "Pronto! Abra o menu de aplicativos e procure por 'fishmusic',"
echo "ou digite 'fishmusic' no terminal."
echo
echo "Para atualizar o yt-dlp no futuro:"
echo "    $VENV/bin/pip install -U \"yt-dlp[default]\""
