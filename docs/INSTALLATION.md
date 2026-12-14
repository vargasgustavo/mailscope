# Guia de Instalação e Empacotamento — MailScope

## 1. Execução a partir do código-fonte (Windows 11)

Requisitos: Python 3.12 ou superior. Não requer Microsoft Outlook nem acesso à internet após instalar as dependências.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
.\scripts\run.ps1
```

## 2. Geração do executável portátil e instalador (Windows 11)

O repositório já inclui:
- `installer/mailscope.spec` — especificação PyInstaller (`onedir`, inclui DLLs nativas do `pypff`, dados do `extract-msg`/`RTFDE`/`tzdata`, `LICENSE` e `THIRD_PARTY_NOTICES.md`, e exclui `QtWebEngine`/`QtQuick` para reduzir tamanho e superfície de ataque).
- `installer/mailscope.iss` — script do **Inno Setup 6** (instalação no escopo do usuário sem exigir administrador por padrão, desinstalação limpa e tarefas opcionais de associação de extensões e menu de contexto em `HKCU`).
- `scripts/build.ps1` — automatiza o build completo, gera `dist\MailScope-portable-win64.zip`, o inventário `dist\dependencies.txt` e os hashes `dist\SHA256SUMS.txt`.

Para gerar os artefatos:

```powershell
.\.venv\Scripts\python -m pip install pyinstaller
.\scripts\build.ps1
```

> Se o `ISCC.exe` (Inno Setup) não estiver no `PATH`, `scripts\build.ps1` ainda gera o executável, o pacote portátil `.zip`, `dependencies.txt` e `SHA256SUMS.txt`.

## 3. Associação de extensões e desinstalação

- **No aplicativo:** `Configurações → Associações` permite registrar ou remover opcionalmente as entradas `Abrir com MailScope` e menu de contexto em `HKCU\Software\Classes` (sem privilégios administrativos).
- **No instalador:** todas as associações vêm desmarcadas por padrão e são removidas automaticamente na desinstalação (`uninsdeletekey`/`uninsdeletevalue`).
- **Dados do usuário:** armazenados em `%LOCALAPPDATA%\MailScope\` (`index.db` e `logs\mailscope.log`) e preferências em `QSettings`.

## 4. Avaliação sobre assinatura digital

Binários não assinados podem exibir alerta do Windows Defender SmartScreen em máquinas limpas. Como certificados de assinatura de código EV/OV envolvem custo recorrente e validação organizacional, o projeto **não** adquire nem configura certificados pagos automaticamente; quando houver certificado corporativo autorizado, assine `dist\MailScope\MailScope.exe` e o instalador com `signtool.exe` antes da geração do `SHA256SUMS.txt`.
