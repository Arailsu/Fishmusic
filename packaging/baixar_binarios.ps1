# Baixa yt-dlp, ffmpeg e Deno para a pasta _build\bin
# (usado pelo build_windows.bat e pelo GitHub Actions)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # acelera muito o Invoke-WebRequest
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$raiz    = Split-Path -Parent $PSScriptRoot
$destino = Join-Path $raiz "_build\bin"
$tmp     = Join-Path $raiz "_build\tmp"

if (Test-Path $destino) { Remove-Item $destino -Recurse -Force }
if (Test-Path $tmp)     { Remove-Item $tmp -Recurse -Force }
New-Item -ItemType Directory -Force -Path $destino, $tmp | Out-Null

function Baixar($url, $arquivo) {
    Write-Host "Baixando $url"
    Invoke-WebRequest -Uri $url -OutFile $arquivo -UseBasicParsing
}

# --- yt-dlp (executavel oficial, com auto-atualizacao via -U) ---
Baixar "https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe" (Join-Path $destino "yt-dlp.exe")

# --- Deno (runtime JavaScript exigido pelo yt-dlp para o YouTube) ---
$denoZip = Join-Path $tmp "deno.zip"
Baixar "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip" $denoZip
Expand-Archive -Path $denoZip -DestinationPath $destino -Force

# --- ffmpeg (builds do projeto yt-dlp) ---
$ffZip = Join-Path $tmp "ffmpeg.zip"
Baixar "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" $ffZip
$ffDir = Join-Path $tmp "ffmpeg"
Expand-Archive -Path $ffZip -DestinationPath $ffDir -Force
$ffmpeg = Get-ChildItem -Path $ffDir -Recurse -Filter "ffmpeg.exe" | Select-Object -First 1
if (-not $ffmpeg) { throw "ffmpeg.exe nao encontrado no zip baixado" }
Copy-Item $ffmpeg.FullName $destino
Copy-Item (Join-Path $ffmpeg.DirectoryName "ffprobe.exe") $destino

Remove-Item $tmp -Recurse -Force

# --- Conferencia ---
foreach ($f in "yt-dlp.exe", "deno.exe", "ffmpeg.exe", "ffprobe.exe") {
    if (-not (Test-Path (Join-Path $destino $f))) { throw "Faltou $f em $destino" }
}
Write-Host "Binarios prontos em $destino"
