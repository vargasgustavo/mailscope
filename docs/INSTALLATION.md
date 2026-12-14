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

## 3. Associação de extensões (Windows 10 e Windows 11) e desinstalação

- **Registro completo em `HKCU` (sem privilégios administrativos):** tanto o instalador Inno Setup (`ChangesAssociations=yes`) quanto `Configurações → Associações → Registrar no Windows` gravam `RegisteredApplications`, `Software\MailScope\Capabilities\FileAssociations`, `Applications\MailScope.exe\SupportedTypes`, ProgIDs distintos por extensão (`MailScope.eml`, `MailScope.msg`, `MailScope.pst`, `MailScope.ost`, `MailScope.olm`, `MailScope.mbox`, `MailScope.tnef`) com `DefaultIcon`/`FriendlyTypeName`, `OpenWithProgids` e notificam o Explorer via `SHChangeNotify(SHCNE_ASSOCCHANGED)`.
- **Definir como padrão:** o Windows 10/11 protege `UserChoice` contra alterações silenciosas. Clique em **Definir como padrão no Windows…** em `Configurações → Associações` para abrir `ms-settings:defaultapps?registeredAppUser=MailScope` (Windows 11) ou `ms-settings:defaultapps` (Windows 10) e selecionar o MailScope.
- **Anexos abertos de outros softwares:** quando o MailScope é o app padrão (ou escolhido em "Abrir com"), arquivos abertos a partir de Teams, WhatsApp, navegadores ou ERPs são encaminhados via instância única (`QLocalServer`/`QLocalSocket`) para a janela já aberta.
- **Desinstalação limpa:** todas as chaves de registro criadas são removidas integralmente na desinstalação ou pelo botão **Remover** em `Configurações → Associações`.
- **Dados do usuário:** armazenados em `%LOCALAPPDATA%\MailScope\` (`index.db` e `logs\mailscope.log`) e preferências em `QSettings`.

## 4. Avaliação sobre assinatura digital

Binários não assinados podem exibir alerta do Windows Defender SmartScreen em máquinas limpas. Como certificados de assinatura de código EV/OV envolvem custo recorrente e validação organizacional, o projeto **não** adquire nem configura certificados pagos automaticamente; quando houver certificado corporativo autorizado, assine `dist\MailScope\MailScope.exe` e o instalador com `signtool.exe` antes da geração do `SHA256SUMS.txt`.
