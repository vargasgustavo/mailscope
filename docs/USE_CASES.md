# Casos de Uso — MailScope (UC-001 a UC-020)

## Diagrama de casos de uso

```mermaid
flowchart LR
    U((Usuário))
    TI((Profissional de TI))

    U --> UC1["UC-001..004 Abrir EML/MSG/PST/OLM/TNEF"]
    U --> UC5["UC-005..007 Navegar, Pesquisar e Filtrar"]
    U --> UC8["UC-008..009 Visualizar e Extrair Anexos"]
    U --> UC10["UC-010..011 Exportar e Converter"]
    U --> UC13["UC-013..014 Favoritos, Tags e Coleções"]
    U --> UC17["UC-017..020 Sessão, Cancelar, Dados e Associações"]
    TI --> UC12["UC-012 Inspecionar Cabeçalhos"]
    TI --> UC15["UC-015..016 Comparar Origens e Duplicatas"]
```

## Especificação detalhada

### UC-001 — Abrir mensagem individual (EML / MSG)
- **Ator:** Usuário.
- **Objetivo:** Visualizar uma mensagem avulsa sem instalar o Outlook.
- **Pré-condições:** Arquivo acessível no disco.
- **Fluxo principal:** Usuário seleciona o arquivo (`Ctrl+O`, menu Arquivo ou arrastar/soltar) → `detect()` identifica o formato pelo conteúdo → `Library.register()` registra a origem → indexação em lote grava metadados no SQLite → mensagem aparece na lista e é carregada no `MessageView`.
- **Fluxos alternativos:** Se a extensão estiver incorreta (ex.: `.txt` contendo EML), um aviso informa o formato real detectado e permite a abertura.
- **Exceções:** Arquivo vazio (`InvalidFileError`), formato desconhecido (`UnsupportedFormatError`), corrompido (`CorruptedFileError`), protegido (`ProtectedFileError`).
- **Pós-condições:** Mensagem exibida; arquivo original inalterado.

### UC-002 — Abrir arquivo PST (e OST)
- **Ator:** Usuário / Profissional de TI.
- **Objetivo:** Navegar e pesquisar uma caixa postal PST sem carregar o arquivo inteiro na memória.
- **Pré-condições:** Biblioteca `libpff-python` disponível; arquivo PST acessível.
- **Fluxo principal:** `PstFactory` detecta assinatura `!BDN` → abre em modo `"r"` → lê árvore de pastas → `iter_messages()` enumera itens em worker de segundo plano, indexando lotes de 500 mensagens → usuário navega nas pastas enquanto o progresso aparece na barra inferior e na Central de processamento.
- **Fluxos alternativos:** Reabertura de PST inalterado (mesmo tamanho e `mtime`) reutiliza o índice existente.
- **Exceções:** Itens corrompidos isolados são registrados com aviso sem interromper o restante; arquivos criptografados/ilegíveis exibem `CorruptedFileError`/`ProtectedFileError`.
- **Pós-condições:** Caixa indexada por referência; anexos permanecem na origem até solicitação.

### UC-003 — Abrir arquivo OLM
- **Ator:** Usuário.
- **Objetivo:** Abrir exportação do Outlook para Mac (`.olm`).
- **Pré-condições:** Container ZIP/ZIP64 contendo `com.microsoft.__Messages`.
- **Fluxo principal:** `OlmFactory` valida assinatura ZIP e membros internos → `check_zip_member()` aplica proteção contra ZIP bomb e path traversal → `defusedxml` lê cada XML de mensagem → relacionamentos de anexos ficam prontos para leitura sob demanda.
- **Fluxos alternativos:** Registros XML individuais corrompidos geram aviso `corrupt-item` sem abortar demais mensagens.
- **Exceções:** ZIP comum sem estrutura OLM (`InvalidFileError`), ZIP bomb ou XXE (`SecurityLimitExceeded` / rejeição).
- **Pós-condições:** Mensagens e anexos acessíveis sem extração integral do ZIP.

### UC-004 — Decodificar Winmail.dat (TNEF)
- **Ator:** Usuário.
- **Objetivo:** Extrair conteúdo e anexos encapsulados em `winmail.dat`, avulso ou anexado a outra mensagem.
- **Pré-condições:** Arquivo ou anexo com assinatura TNEF `0x223E9F78`.
- **Fluxo principal:** `TnefFactory` (ou `expand_embedded()` em EML/MSG) valida o framing TLV → `tnefparse` extrai assunto, corpo e anexos → anexos podem ser pré-visualizados ou salvos.
- **Fluxos alternativos:** Fluxo sem `attOemCodepage` aplica fallback Windows-1252 e registra aviso `tnef-codepage`.
- **Exceções:** Fluxo truncado ou malformado (`CorruptedFileError`), limite excedido (`SecurityLimitExceeded`).
- **Pós-condições:** Anexos decodificados com integridade verificável por SHA-256.

### UC-005 — Navegar pelas pastas
- **Ator:** Usuário.
- **Objetivo:** Explorar hierarquia de pastas e alternar entre origens abertas.
- **Pré-condições:** Pelo menos uma origem aberta.
- **Fluxo principal:** Usuário expande/recolhe origens e pastas na barra lateral (ou usa `Ctrl+Tab`) → `MainWindow._tree_changed()` atualiza o escopo SQL e recarrega o `MessageTableModel`.
- **Fluxos alternativos:** Selecionar "Todas as mensagens" agrega todas as origens da sessão.
- **Exceções:** Origem removida/movida no disco exibe status `(ausente)`.
- **Pós-condições:** Lista reflete exatamente o escopo selecionado.

### UC-006 — Pesquisar mensagens
- **Ator:** Usuário.
- **Objetivo:** Localizar mensagens por texto livre ou operadores (`from:`, `to:`, `subject:`, `body:`, `attachment:`, `after:`, `before:`, `format:`, `tag:`, `collection:`, `is:`, `has:`, `msgid:`, `size>`).
- **Pré-condições:** Origens indexadas.
- **Fluxo principal:** Usuário digita na barra global (`Ctrl+F`) → debounce de 300 ms → `parse_query()` gera SQL parametrizado + FTS5 → resultados listados e termos destacados no corpo.
- **Fluxos alternativos:** Diálogo de Pesquisa Avançada (`Ctrl+Shift+F`) monta a consulta graficamente; usuário pode salvar a consulta em `PESQUISAS SALVAS`.
- **Exceções:** Sintaxe inválida (`SearchSyntaxError`) marca o campo em vermelho e exibe a causa na barra de status.
- **Pós-condições:** Lista filtrada sem travar a interface.

### UC-007 — Filtrar e ordenar resultados
- **Ator:** Usuário.
- **Objetivo:** Refinar resultados por período, anexos, formato, favoritos e ordenar por qualquer coluna.
- **Pré-condições:** Lista populada.
- **Fluxo principal:** Usuário clica no cabeçalho da coluna ou combina operadores de filtro → `MessageTableModel.sort()` reconsulta o SQLite paginado (`PAGE = 400`).
- **Fluxos alternativos:** Nenhum resultado encontrado exibe estado vazio informativo.
- **Exceções:** Nenhuma.
- **Pós-condições:** Ordem e filtros ativos mantidos na sessão visual.

### UC-008 — Visualizar anexos
- **Ator:** Usuário.
- **Objetivo:** Inspecionar anexos com segurança sem executá-los.
- **Pré-condições:** Mensagem com anexos selecionada (ou Central de anexos aberta).
- **Fluxo principal:** Lista de anexos exibe nome, tamanho e alerta `⚠` para extensões perigosas → duplo clique ou menu "Pré-visualizar" abre `AttachmentPreviewDialog` para formatos passivos (PNG/JPG/GIF/BMP/WEBP e texto simples) ou mensagem incorporada em janela dedicada.
- **Fluxos alternativos:** Formatos não passivos (ex.: `.exe`, `.html`, `.docm`) não são pré-visualizados e oferecem apenas salvamento.
- **Exceções:** Anexo corrompido ou ausente (`AttachmentUnavailableError`).
- **Pós-condições:** Nenhum anexo executado ou gravado temporariamente de forma insegura.

### UC-009 — Extrair anexos
- **Ator:** Usuário.
- **Objetivo:** Salvar um, vários ou todos os anexos em diretório escolhido.
- **Pré-condições:** Mensagem(ns) com anexos.
- **Fluxo principal:** Usuário aciona extração na mensagem, na lista ou na Central de anexos → escolhe diretório destino → `extract_attachments()` sanitiza nomes e grava com `write_new_file()` (renomeando conflitos como `arquivo (1).pdf`).
- **Fluxos alternativos:** Preservação opcional da estrutura de pastas da origem em extrações em lote.
- **Exceções:** Destino sem permissão ou sem espaço (`DestinationError`); falhas individuais geram relatório parcial.
- **Pós-condições:** Anexos salvos intactos e nunca executados.

### UC-010 — Exportar mensagens
- **Ator:** Usuário.
- **Objetivo:** Exportar uma ou várias mensagens para PDF, HTML seguro, TXT, CSV ou JSON.
- **Pré-condições:** Mensagens selecionadas ou listadas.
- **Fluxo principal:** Usuário abre `ExportDialog` (`Ctrl+E`), revisa a matriz de compatibilidade, escolhe escopo, formato e destino → `Exporter` gera arquivos novos + `relatorio-exportacao.json`.
- **Fluxos alternativos:** PDF é identificado explicitamente como representação visual.
- **Exceções:** Falha em mensagem isolada é registrada no relatório sem abortar o lote; cancelamento interrompe com segurança.
- **Pós-condições:** Arquivos exportados e job registrado em `export_jobs`.

### UC-011 — Converter arquivos
- **Ator:** Usuário / TI.
- **Objetivo:** Converter MSG → EML/PDF, PST/OLM → conjunto de EML ou conjunto de mensagens → MBOX.
- **Pré-condições:** Origem indexada.
- **Fluxo principal:** Igual ao UC-010 escolhendo formato EML ou MBOX; `to_mime_bytes()` preserva bytes originais quando já MIME e reconstrói MIME com anexos quando originado de MSG/PST/OLM/TNEF.
- **Fluxos alternativos:** Preservação de pastas cria subdiretórios sanitizados sob o destino.
- **Exceções:** Escrita PST/MSG intencionalmente não oferecida (sem biblioteca validada).
- **Pós-condições:** Mensagens convertidas acompanhadas de `relatorio-exportacao.json`.

### UC-012 — Inspecionar cabeçalhos e detalhes técnicos
- **Ator:** Profissional de TI.
- **Objetivo:** Analisar origem técnica, saltos `Received`, `Authentication-Results`, estrutura MIME, propriedades MAPI, código-fonte e hashes SHA-256.
- **Pré-condições:** Mensagem selecionada.
- **Fluxo principal:** Usuário alterna entre abas `Cabeçalhos`, `Estrutura`, `Inspetor`, `Metadados` e `Código-fonte`.
- **Fluxos alternativos:** Formatos binários exibem prévia hexadecimal segura na aba `Código-fonte`.
- **Exceções:** Cabeçalhos indisponíveis no formato são sinalizados como tal.
- **Pós-condições:** Análise concluída com distinção clara entre resultados registrados e verificados.

### UC-013 — Favoritar mensagem
- **Ator:** Usuário.
- **Objetivo:** Marcar mensagens importantes para acesso rápido.
- **Pré-condições:** Mensagem selecionada.
- **Fluxo principal:** Usuário pressiona `Ctrl+D` ou clica em `☆` → `Database.toggle_bookmark()` alterna o registro em `bookmarks` → contador em `Favoritos` na barra lateral atualiza.
- **Fluxos alternativos:** Repetir ação remove dos favoritos.
- **Exceções:** Nenhuma.
- **Pós-condições:** Favorito persistido localmente sem alterar a origem.

### UC-014 — Criar tags, anotações e coleções virtuais
- **Ator:** Usuário.
- **Objetivo:** Organizar mensagens de diferentes arquivos em agrupamentos locais.
- **Pré-condições:** Mensagem(ns) indexada(s).
- **Fluxo principal:** Na aba `Organização`, usuário define tags separadas por vírgula, anotação e status de analisada; no menu de contexto da lista ou em `Ferramentas`, cria e alimenta coleções virtuais (`COLEÇÕES` na barra lateral).
- **Fluxos alternativos:** Filtrar depois com `tag:<nome>`, `collection:<nome>` ou `is:analyzed`.
- **Exceções:** Nenhuma.
- **Pós-condições:** Organização persistida no SQLite; origens intocadas.

### UC-015 — Comparar origens
- **Ator:** Profissional de TI / Usuário.
- **Objetivo:** Comparar dois backups/origens abertos para encontrar mensagens ausentes, exclusivas e diferenças em pastas e anexos.
- **Pré-condições:** Pelo menos duas origens abertas na sessão.
- **Fluxo principal:** `Ferramentas → Comparar origens…` → usuário escolhe Origem A e Origem B → `Library.compare_sources()` compara por `Message-ID` / `content_hash`, pastas e anexos → exibe `TableDialog` navegável e exportável em CSV/JSON.
- **Fluxos alternativos:** Duplo clique em uma linha abre a mensagem na janela principal.
- **Exceções:** Menos de duas origens abertas mostra aviso explicativo.
- **Pós-condições:** Relatório exibido e opcionalmente exportado.

### UC-016 — Identificar duplicatas
- **Ator:** Profissional de TI / Usuário.
- **Objetivo:** Localizar mensagens duplicadas em uma ou mais origens sem removê-las.
- **Pré-condições:** Origens indexadas.
- **Fluxo principal:** `Ferramentas → Duplicatas` → `Library.duplicates()` agrupa por `content_hash` (duplicata exata) e por `Message-ID` distinto do grupo exato (possível duplicata) → exibe tabela navegável e exportável.
- **Fluxos alternativos:** Exportar lista para auditoria em CSV ou JSON.
- **Exceções:** Nenhuma duplicata encontrada exibe tabela vazia.
- **Pós-condições:** Origens permanecem intactas.

### UC-017 — Restaurar sessão
- **Ator:** Usuário.
- **Objetivo:** Retomar automaticamente as origens abertas da sessão anterior.
- **Pré-condições:** Opção "Restaurar origens abertas ao iniciar" ativa e índice persistente habilitado.
- **Fluxo principal:** Ao iniciar, `MainWindow._init_session()` verifica cada origem salva: se inalterada, reutiliza o índice; se `size`/`mtime` mudou, reindexa automaticamente; se o arquivo foi movido/excluído, marca como `(ausente)`.
- **Fluxos alternativos:** Modo `--temp` ou índice persistente desativado inicia sessão limpa temporária.
- **Exceções:** Erro ao reabrir origem individual não impede abertura das demais.
- **Pós-condições:** Estado de trabalho restaurado com fidelidade.

### UC-018 — Cancelar processamento
- **Ator:** Usuário.
- **Objetivo:** Interromper indexação, exportação ou extração demorada com segurança.
- **Pré-condições:** Pelo menos uma tarefa ativa.
- **Fluxo principal:** Usuário pressiona `Esc`, clica em `Cancelar` na barra inferior ou cancela na Central de processamento → `CancelToken.cancel()` sinaliza o worker → operação interrompe no próximo checkpoint e grava estado `partial` / `Cancelada`.
- **Fluxos alternativos:** Fechar a janela com tarefas ativas solicita confirmação antes de cancelar.
- **Exceções:** Nenhuma.
- **Pós-condições:** Recursos liberados e interface responsiva.

### UC-019 — Gerenciar dados locais
- **Ator:** Usuário.
- **Objetivo:** Otimizar FTS5, limpar registros órfãos, compactar banco (`VACUUM`) ou apagar completamente índices, histórico, favoritos e tags.
- **Pré-condições:** Janela de Configurações aberta na aba `Dados locais`.
- **Fluxo principal:** Usuário escolhe a ação de manutenção ou solicita exclusão total mediante confirmação explícita (com aviso de que não é eliminação forense).
- **Fluxos alternativos:** Alternar para sessão temporária em `Privacidade`.
- **Exceções:** Tarefas em andamento são canceladas antes do `wipe_all()`.
- **Pós-condições:** Banco otimizado ou zerado; arquivos de origem intactos.

### UC-020 — Configurar associação de arquivos
- **Ator:** Usuário (Windows).
- **Objetivo:** Registrar ou remover opcionalmente associações "Abrir com MailScope" e menu de contexto para o usuário atual.
- **Pré-condições:** Windows 11; aba `Associações` nas Configurações (ou instalador Inno Setup).
- **Fluxo principal:** Usuário clica em "Registrar associações", confirma explicitamente no diálogo → `windows_assoc.register_associations()` escreve apenas em `HKCU\Software\Classes` (sem exigir administrador).
- **Fluxos alternativos:** Botão "Remover associações" desfaz integralmente as entradas.
- **Exceções:** Sistema não-Windows informa indisponibilidade.
- **Pós-condições:** Associações aplicadas ou removidas de forma reversível.
