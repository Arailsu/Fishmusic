# Cria atalhos do fishmusic na Area de Trabalho e no Menu Iniciar.
# Chamado automaticamente pelo instalar_windows.bat

$pasta   = $PSScriptRoot
$pythonw = Join-Path $pasta "venv\Scripts\pythonw.exe"   # pythonw = sem janela de console
$app     = Join-Path $pasta "fishmusic.py"

if (-not (Test-Path $pythonw)) {
    Write-Host "Ambiente virtual nao encontrado. Rode o instalar_windows.bat primeiro."
    exit 1
}

$shell    = New-Object -ComObject WScript.Shell
$destinos = @(
    [Environment]::GetFolderPath("Desktop"),
    [Environment]::GetFolderPath("Programs")
)

foreach ($destino in $destinos) {
    $lnk = $shell.CreateShortcut((Join-Path $destino "fishmusic.lnk"))
    $lnk.TargetPath       = $pythonw
    $lnk.Arguments        = "`"$app`""
    $lnk.WorkingDirectory = $pasta
    $lnk.Description      = "Baixar musicas do YouTube em MP3"
    $lnk.IconLocation     = Join-Path $pasta "assets\fishmusic.ico"
    $lnk.Save()
    Write-Host "Atalho criado em: $destino"
}
