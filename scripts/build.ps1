<#
.SYNOPSIS
    Empacota o MailScope com PyInstaller (versão portátil + insumos do instalador Inno Setup)
    e gera hashes SHA-256 dos artefatos.
#>
param(
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$PyInstaller = Join-Path $Root ".venv\Scripts\pyinstaller.exe"

if (-not (Test-Path $PyInstaller)) {
    Write-Error "PyInstaller não está instalado no ambiente virtual. Instale com: .\.venv\Scripts\python -m pip install pyinstaller"
}

Push-Location $Root
try {
    & $PyInstaller --noconfirm --clean installer\mailscope.spec

    $DistDir = Join-Path $Root "dist\MailScope"
    $PortableZip = Join-Path $Root "dist\MailScope-portable-win64.zip"
    if (Test-Path $PortableZip) { Remove-Item $PortableZip -Force }
    Compress-Archive -Path "$DistDir\*" -DestinationPath $PortableZip

    # Inventário de dependências
    & $Python -m pip freeze > (Join-Path $Root "dist\dependencies.txt")

    # Inno Setup opcional (se ISCC.exe estiver instalado)
    if (-not $SkipInstaller) {
        $Iscc = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
        if ($Iscc) {
            & $Iscc.Source (Join-Path $Root "installer\mailscope.iss")
        } else {
            Write-Warning "ISCC.exe (Inno Setup) não encontrado no PATH; apenas o executável e o ZIP portátil foram gerados."
        }
    }

    # Hashes SHA-256
    $HashFile = Join-Path $Root "dist\SHA256SUMS.txt"
    $Targets = Get-ChildItem (Join-Path $Root "dist") -File -Include *.zip, *.exe
    $Lines = foreach ($t in $Targets) {
        $h = (Get-FileHash $t.FullName -Algorithm SHA256).Hash.ToLower()
        "$h  $($t.Name)"
    }
    Set-Content -Path $HashFile -Value $Lines -Encoding UTF8
    Write-Host "Build concluído. Artefatos em $Root\dist"
} finally {
    Pop-Location
}
