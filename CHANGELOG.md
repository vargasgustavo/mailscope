# Changelog — MailScope

Todas as alterações relevantes do projeto são documentadas neste arquivo seguindo o formato Keep a Changelog e Conventional Commits.

## [1.0.1] — 2026-12-14

### Adicionado e corrigido
- **Integração completa com "Abrir com" e "Aplicativos padrão" no Windows 10 e Windows 11 (`windows_assoc.py`, `installer/mailscope.iss`)**:
  - Registro completo em `HKCU` (sem exigir administrador): `Software\RegisteredApplications`, `Software\MailScope\Capabilities\FileAssociations`, `Applications\MailScope.exe\SupportedTypes`, ProgIDs distintos por extensão (`MailScope.eml`, `MailScope.msg`, `MailScope.pst`, `MailScope.ost`, `MailScope.olm`, `MailScope.mbox`, `MailScope.tnef`) com `DefaultIcon` e `FriendlyTypeName`, `OpenWithProgids`, `ChangesAssociations=yes` no Inno Setup e notificação imediata ao Explorer via `SHChangeNotify(SHCNE_ASSOCCHANGED)`.
  - Botão **Definir como padrão no Windows…** em `Configurações → Associações`, abrindo `ms-settings:defaultapps?registeredAppUser=MailScope` no Windows 11 e `ms-settings:defaultapps` no Windows 10.
- **Instância única (Single-Instance IPC via `QLocalServer`/`QLocalSocket`) e URIs `file:///` (`single_instance.py`, `main.py`)**: anexos abertos a partir de outros programas (Teams, WhatsApp, navegadores, ERPs ou Explorer) enquanto o MailScope já está aberto são encaminhados automaticamente para a janela ativa e trazidos para frente sem abrir instâncias duplicadas.

## [1.0.0] — 2026-12-14

### Adicionado e consolidado para a versão estável
- **Validação em arquivo `.msg` real (Outlook Unicode `utf-16-le`, 5,17 MB, 34 destinatários, 4 imagens `cid:` inline)**: abertura em 128,9 ms, indexação em 135,0 ms, 4/4 imagens inline carregadas no `SafeBrowser` e exportação EML/HTML/TXT/JSON/PDF sem erros, com integridade SHA-256 preservada.
- **Redimensionamento responsivo de imagens inline** em `SafeBrowser._fit_image()` para imagens embutidas de alta resolução.
- **Cabeçalho inteligente para muitos destinatários**: recolhimento automático (`+N outros`) com botão expansível *Ver todos os N destinatários* em `MessageView`.
- **Release oficial Windows 11 x64**: `MailScope.exe` com ícone oficial multi-resolução (`mailscope.ico`) e metadados PE `1.0.0.0`, pacote portátil `.zip`, instalador Inno Setup `.exe`, `SHA256SUMS.txt` e `dependencies.txt`.

### Corrigido
- Remoção de bytes nulos finais (`\x00`) em propriedades MAPI Unicode no leitor `.msg` (`_txt()`), corrigindo o casamento de `Content-ID` (`cid:`), nomes de anexos e `MessageClass`.

## [0.9.0] — 2026-12-14 (Release Candidate para v1.0.0)

### Adicionado
- **Ícone oficial e metadados Windows (`mailscope.ico`, `installer/version_info.txt`)**: ícone multi-resolução (16–256 px) gerado por `scripts/generate_assets.py`, aplicado na barra de tarefas (`app.setWindowIcon`), no executável PyInstaller e no instalador Inno Setup, junto com recursos PE de versão/copyright.
- **Guarda de subprocesso para PST/OST (`pst_guard.py`)**: validação isolada com timeout antes de abrir arquivos via `libpff` (alpha), evitando que falhas nativas em PSTs severamente corrompidos derrubem a interface (configurável em `Configurações → Privacidade`).
- **Política configurável de links externos (`RF-016`)**: opção *Bloquear todos os links externos* em `Configurações → Privacidade`, aplicada diretamente no `SafeBrowser`.
- **Central de anexos aprimorada (`RF-006`)**: coluna de ocorrências com detecção/filtro *Somente duplicados* e botão **Pré-visualizar** direto na Central de anexos.
- **Modo Conversas e cópia rápida (`RF-012`, seção 25)**: filtro rápido **Conversas** na barra da lista principal e atalho `Ctrl+C` na lista para copiar resumos das mensagens selecionadas.
- **Interface redesenhada (estilo Novo Outlook / Fluent Design)**: cabeçalho azul Fluent com pesquisa centralizada, ribbon de comandos, rail lateral de ícones vetoriais em 2x DPI, cartões virtualizados de 3 linhas com avatares de iniciais e painel de leitura em cartão elevado.

## [0.3.0] — 2026-12-14

### Adicionado
- **Núcleo e arquitetura modular**: camadas `domain`, `application`, `infrastructure` e `presentation` com contrato universal `SourceReader`/`ReaderFactory`, detecção baseada em conteúdo e registro de leitores.
- **Leitores de formatos**:
  - `eml`: RFC 5322, MIME completo, múltiplos charsets, imagens `cid:`, mensagens `message/rfc822` aninhadas, visualização da árvore MIME e código-fonte bruto.
  - `msg`: propriedades MAPI via `extract-msg`, remetentes/destinatários (sem inventar SMTP para X.500), HTML/texto/RTF, anexos e MSG aninhados, detecção de itens não-mensagem.
  - `tnef`: decodificação de `winmail.dat` independente e incorporado em EML/MSG via `tnefparse`, com validação de framing TLV e fallback controlado de codepage.
  - `pst`: leitura somente leitura, pastas, carregamento incremental e anexos sob demanda via `libpff-python` (inclui suporte experimental a OST).
  - `olm`: container ZIP/ZIP64, parsing XML seguro via `defusedxml`, proteção contra ZIP bombs/path traversal/XXE e leitura de anexos sob demanda.
  - `mbox`: streaming por offsets de bytes para mboxo/mboxrd.
- **Banco de dados e pesquisa**: SQLite com WAL, migrações versionadas (`v1` e `v2`), FTS5 com remoção de diacríticos, sintaxe avançada (`from:`, `to:`, `subject:`, `body:`, `attachment:`, `has:`, `after:`, `before:`, `format:`, `folder:`, `tag:`, `collection:`, `is:`, `msgid:`, `size>`, `size<`, negação `-`).
- **Interface desktop (PySide6)**: temas claro/escuro/automático com design tokens, tela inicial com drag-and-drop e recentes, 3 painéis redimensionáveis/ocultáveis, tabela virtualizada paginada, visualizador restrito (`SafeBrowser`), Central de processamento, Central de anexos, pré-visualização segura de imagens/texto, Inspetor técnico, Configurações e Ajuda.
- **Organização local**: favoritos, tags, anotações, pesquisas salvas, coleções virtuais e marcação de analisada — sem modificar origens.
- **Exportação e ferramentas profissionais**: EML, PDF, HTML seguro, TXT, MBOX, CSV e JSON com matriz de compatibilidade e relatório JSON; extração de anexos sem sobrescrita; detecção de duplicatas exatas e possíveis; comparação de origens (mensagens, pastas e anexos); estatísticas; exportação CSV/JSON dos resultados de análise.
- **Segurança, privacidade e operação**: sanitizador HTML por whitelist, logs com redação de e-mails, modo sessão temporária (`--temp`), registro opt-in de associações HKCU no Windows, suíte de 44 testes automatizados, script de benchmarks, CI no GitHub Actions, PyInstaller spec e script Inno Setup.

### Corrigido
- Recursão MIME no leitor EML para não descer como partes soltas em anexos `message/rfc822`.
- Extração de `ATTSUBJECT` e validação de framing TLV em fluxos TNEF sem página de código ou malformados.
- Limpeza de conexões SQLite por thread no Windows ao fechar `Database` (evita bloqueio de arquivo `WinError 32`).
- Seleção automática de escopo ao abrir múltiplas origens simultaneamente e limpeza do filtro de barra lateral ao retornar para `Todas as mensagens`.
