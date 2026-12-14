<#
.SYNOPSIS
    Executa o MailScope utilizando o ambiente virtual do projeto.
#>
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Files
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"

if (-not (Test-Path $Python)) {
    Write-Error "Ambiente virtual não encontrado em $Python. Execute: python -m venv .venv; .\.venv\Scripts\python -m pip install -e '.[dev]'"
}

& $Python -m mailscope @Files
