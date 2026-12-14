; Inno Setup Script — MailScope (Windows 11)
; Requer build prévio via scripts\build.ps1 (dist\MailScope)

#define MyAppName "MailScope"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "MailScope Contributors"
#define MyAppExeName "MailScope.exe"
#define MyProgId "MailScope.EmailFile"

[Setup]
AppId={{7E8B64E2-3B6B-4C7A-9B3C-6F0B3A924E11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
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
Name: "assoc_eml"; Description: "Associar arquivos .eml (Abrir com MailScope)"; GroupDescription: "Associação opcional de arquivos:"; Flags: unchecked
Name: "assoc_msg"; Description: "Associar arquivos .msg (Abrir com MailScope)"; GroupDescription: "Associação opcional de arquivos:"; Flags: unchecked
Name: "assoc_pst"; Description: "Associar arquivos .pst (Abrir com MailScope)"; GroupDescription: "Associação opcional de arquivos:"; Flags: unchecked
Name: "assoc_olm"; Description: "Associar arquivos .olm (Abrir com MailScope)"; GroupDescription: "Associação opcional de arquivos:"; Flags: unchecked
Name: "assoc_mbox"; Description: "Associar arquivos .mbox (Abrir com MailScope)"; GroupDescription: "Associação opcional de arquivos:"; Flags: unchecked
Name: "contextmenu"; Description: "Adicionar 'Abrir com MailScope' ao menu de contexto"; GroupDescription: "Associação opcional de arquivos:"; Flags: unchecked

[Files]
Source: "..\dist\MailScope\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; ProgID no escopo do usuário (HKCU) — sem alterar associações existentes à força
Root: HKCU; Subkey: "Software\Classes\{#MyProgId}"; ValueType: string; ValueData: "Arquivo de e-mail (MailScope)"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\{#MyProgId}\shell\open\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

Root: HKCU; Subkey: "Software\Classes\.eml\OpenWithProgids"; ValueType: none; ValueName: "{#MyProgId}"; Flags: uninsdeletevalue; Tasks: assoc_eml
Root: HKCU; Subkey: "Software\Classes\.msg\OpenWithProgids"; ValueType: none; ValueName: "{#MyProgId}"; Flags: uninsdeletevalue; Tasks: assoc_msg
Root: HKCU; Subkey: "Software\Classes\.pst\OpenWithProgids"; ValueType: none; ValueName: "{#MyProgId}"; Flags: uninsdeletevalue; Tasks: assoc_pst
Root: HKCU; Subkey: "Software\Classes\.olm\OpenWithProgids"; ValueType: none; ValueName: "{#MyProgId}"; Flags: uninsdeletevalue; Tasks: assoc_olm
Root: HKCU; Subkey: "Software\Classes\.mbox\OpenWithProgids"; ValueType: none; ValueName: "{#MyProgId}"; Flags: uninsdeletevalue; Tasks: assoc_mbox

Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.eml\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.eml\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.msg\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.msg\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pst\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.pst\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.olm\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.olm\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.mbox\shell\MailScope"; ValueType: string; ValueData: "Abrir com MailScope"; Flags: uninsdeletekey; Tasks: contextmenu
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.mbox\shell\MailScope\command"; ValueType: string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: contextmenu

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Executar {#MyAppName}"; Flags: nowait postinstall skipifsilent
