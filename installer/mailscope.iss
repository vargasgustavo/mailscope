; Inno Setup Script — MailScope (Windows 10 & Windows 11 x64)
; Requer build prévio via scripts\build.ps1 (dist\MailScope)

#define MyAppName "MailScope"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "MailScope Contributors"
#define MyAppExeName "MailScope.exe"
#define MyAppDesc "Visualizador universal de arquivos de e-mail (EML, MSG, PST, OLM, MBOX, Winmail.dat)"

[Setup]
AppId={{7E8B64E2-3B6B-4C7A-9B3C-6F0B3A924E11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
MinVersion=10.0
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ChangesAssociations=yes
OutputDir=..\dist
OutputBaseFilename=MailScope-Setup-{#MyAppVersion}-win64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\{#MyAppExeName}
SetupIconFile=..\src\mailscope\resources\icons\mailscope.ico
LicenseFile=..\LICENSE

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na Área de Trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: unchecked
Name: "register_app"; Description: "Registrar o MailScope em 'Abrir com' e 'Aplicativos padrão' do Windows 10/11 (recomendado)"; GroupDescription: "Integração com o Windows:"
Name: "contextmenu"; Description: "Adicionar 'Abrir com MailScope' ao menu de contexto do Explorador de Arquivos"; GroupDescription: "Integração com o Windows:"; Flags: unchecked

[Files]
Source: "..\dist\MailScope\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; ---- 1. RegisteredApplications + Capabilities (Windows 10 & Windows 11 Aplicativos padrão) ----
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "{#MyAppName}"; ValueData: "Software\MailScope\Capabilities"; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "{#MyAppDesc}"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".eml"; ValueData: "MailScope.eml"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".msg"; ValueData: "MailScope.msg"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".pst"; ValueData: "MailScope.pst"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".ost"; ValueData: "MailScope.ost"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".olm"; ValueData: "MailScope.olm"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mbox"; ValueData: "MailScope.mbox"; Tasks: register_app
Root: HKCU; Subkey: "Software\MailScope\Capabilities\FileAssociations"; ValueType: string; ValueName: ".dat"; ValueData: "MailScope.tnef"; Tasks: register_app

; ---- 2. Applications\MailScope.exe + SupportedTypes (Windows 10 & Windows 11 'Abrir com') ----
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#MyAppName}"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".eml"; ValueData: ""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".msg"; ValueData: ""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".pst"; ValueData: ""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".ost"; ValueData: ""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".olm"; ValueData: ""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".mbox"; ValueData: ""; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\Applications\{#MyAppExeName}\SupportedTypes"; ValueType: string; ValueName: ".dat"; ValueData: ""; Tasks: register_app

; ---- 3. Per-extension ProgIDs ----
Root: HKCU; Subkey: "Software\Classes\MailScope.eml"; ValueType: string; ValueData: "Mensagem de e-mail EML (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Mensagem de e-mail EML (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.eml\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

Root: HKCU; Subkey: "Software\Classes\MailScope.msg"; ValueType: string; ValueData: "Mensagem do Outlook MSG (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Mensagem do Outlook MSG (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.msg\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

Root: HKCU; Subkey: "Software\Classes\MailScope.pst"; ValueType: string; ValueData: "Arquivo de dados do Outlook PST (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Arquivo de dados do Outlook PST (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.pst\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

Root: HKCU; Subkey: "Software\Classes\MailScope.ost"; ValueType: string; ValueData: "Arquivo offline do Outlook OST (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Arquivo offline do Outlook OST (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.ost\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

Root: HKCU; Subkey: "Software\Classes\MailScope.olm"; ValueType: string; ValueData: "Exportação do Outlook para Mac OLM (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Exportação do Outlook para Mac OLM (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.olm\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

Root: HKCU; Subkey: "Software\Classes\MailScope.mbox"; ValueType: string; ValueData: "Caixa de correio MBOX (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Caixa de correio MBOX (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.mbox\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

Root: HKCU; Subkey: "Software\Classes\MailScope.tnef"; ValueType: string; ValueData: "Anexo encapsulado Winmail.dat / TNEF (MailScope)"; Flags: uninsdeletekey; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "Anexo encapsulado Winmail.dat / TNEF (MailScope)"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef\DefaultIcon"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef\Application"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#MyAppName}"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef\Application"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef\shell\open"; ValueType: string; ValueData: "Abrir com MailScope"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef\shell\open"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\MailScope.tnef\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: register_app

; ---- 4. OpenWithProgids ----
Root: HKCU; Subkey: "Software\Classes\.eml\OpenWithProgids"; ValueType: string; ValueName: "MailScope.eml"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\.msg\OpenWithProgids"; ValueType: string; ValueName: "MailScope.msg"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\.pst\OpenWithProgids"; ValueType: string; ValueName: "MailScope.pst"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\.ost\OpenWithProgids"; ValueType: string; ValueName: "MailScope.ost"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\.olm\OpenWithProgids"; ValueType: string; ValueName: "MailScope.olm"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\.mbox\OpenWithProgids"; ValueType: string; ValueName: "MailScope.mbox"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app
Root: HKCU; Subkey: "Software\Classes\.dat\OpenWithProgids"; ValueType: string; ValueName: "MailScope.tnef"; ValueData: ""; Flags: uninsdeletevalue; Tasks: register_app

; ---- 5. Menu de contexto opcional ----
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.eml\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.eml\shell\MailScope"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.eml\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.msg\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.msg\shell\MailScope"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.msg\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pst\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pst\shell\MailScope"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pst\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.olm\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.olm\shell\MailScope"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.olm\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.mbox\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.mbox\shell\MailScope"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.mbox\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.dat\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.dat\shell\MailScope"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\{#MyAppExeName}"",0"; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.dat\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Executar {#MyAppName}"; Flags: nowait postinstall skipifsilent
