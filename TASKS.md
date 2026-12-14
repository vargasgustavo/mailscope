# Registro Master de Tarefas — MailScope (`TASKS.md`)

**Legenda de prioridade:** `P0` obrigatória e bloqueante · `P1` importante · `P2` complementar · `P3` melhoria futura.
**Legenda de status:** `[x]` concluída e validada · `[ ]` pendente / requer ambiente externo ou amostras reais não disponíveis neste ambiente.

---

## FASE 00 — Diagnóstico, pesquisa e viabilidade
- [x] **T00.01** [P0] Analisar ambiente de desenvolvimento. *(Evidência: Windows 11, Python 3.13.14, Git 2.54.0, Ruff 0.15.21).*
- [x] **T00.02** [P0] Verificar ferramentas instaladas. *(Evidência: venv `.venv` funcional; `uv` e `ISCC` ausentes — pip/venv usados).*
- [x] **T00.03** [P0] Pesquisar especificações dos formatos (RFC 5322, MS-OXMSG, MS-PST, MS-OXTNEF, OLM ZIP+XML).
- [x] **T00.04** [P0] Comparar bibliotecas de leitura (`email`, `extract-msg`, `libpff-python`, `tnefparse`, `defusedxml`).
- [x] **T00.05** [P0] Analisar licenças. *(Documentado em `THIRD_PARTY_NOTICES.md`).*
- [x] **T00.06** [P0] Validar dependências nativas no Windows (`PySide6 6.12.1`, `libpff-python 20261030`).
- [x] **T00.07** [P0] Criar prova de conceito MSG (`extract-msg 0.58.3` + `olefile` validados).
- [x] **T00.08** [P0] Criar prova de conceito PST (`pypff.file/message/attachment` inspecionado no Windows).
- [x] **T00.09** [P0] Criar prova de conceito OLM (`zipfile` + `defusedxml` validado em `tests/unit/test_parsers.py`).
- [x] **T00.10** [P0] Criar prova de conceito TNEF (`tnefparse 1.4.0` + framing TLV validado).
- [x] **T00.11** [P1] Criar matriz preliminar de compatibilidade (`docs/FORMAT_COMPATIBILITY.md`).
- [x] **T00.12** [P0] Identificar riscos (`docs/THREAT_MODEL.md`, `ROADMAP.md`).
- [x] **T00.13** [P0] Consolidar decisões arquiteturais (`docs/ARCHITECTURE.md`).
- [x] **T00.14** [P0] Definir política de licenciamento e distribuição (`LICENSE`, `THIRD_PARTY_NOTICES.md`).

## FASE 01 — Engenharia de requisitos
- [x] **T01.01** [P0] Consolidar requisitos funcionais (`docs/SOFTWARE_REQUIREMENTS.md`).
- [x] **T01.02** [P0] Consolidar requisitos não funcionais (`docs/SOFTWARE_REQUIREMENTS.md`).
- [x] **T01.03** [P0] Elaborar casos de uso UC-001 a UC-020 (`docs/USE_CASES.md`).
- [x] **T01.04** [P0] Definir regras de negócio (`docs/SOFTWARE_REQUIREMENTS.md`).
- [x] **T01.05** [P0] Definir escopo do MVP (`ROADMAP.md`).
- [x] **T01.06** [P0] Definir critérios de aceitação (`docs/SOFTWARE_REQUIREMENTS.md`, `docs/TEST_PLAN.md`).
- [x] **T01.07** [P0] Criar diagramas arquiteturais em Mermaid (`docs/ARCHITECTURE.md`, `docs/DATABASE_SCHEMA.md`).
- [x] **T01.08** [P0] Criar modelo de ameaças (`docs/THREAT_MODEL.md`).
- [x] **T01.09** [P0] Criar documentação inicial (`README.md`, `ROADMAP.md`, `TASKS.md`, `CHANGELOG.md`).

## FASE 02 — Fundação do projeto
- [x] **T02.01** [P0] Configurar repositório Git (`.gitignore` + inicialização).
- [x] **T02.02** [P0] Configurar ambiente virtual (`.venv`).
- [x] **T02.03** [P0] Configurar dependências (`pyproject.toml`, edição instalável `-e .`).
- [x] **T02.04** [P0] Criar estrutura de diretórios (`src/mailscope/`, `tests/`, `scripts/`, `installer/`, `benchmarks/`, `docs/`).
- [x] **T02.05** [P0] Configurar PySide6 (`src/mailscope/main.py`).
- [x] **T02.06** [P0] Configurar Ruff (`pyproject.toml`).
- [x] **T02.07** [P0] Configurar Pytest e pytest-qt (`pyproject.toml`, `tests/conftest.py`).
- [x] **T02.08** [P0] Implementar sistema de configuração (`QSettings`, `SettingsDialog`).
- [x] **T02.09** [P0] Implementar logs seguros (`src/mailscope/infrastructure/logging_setup.py`, `RedactingFilter`).
- [x] **T02.10** [P1] Configurar integração contínua (`.github/workflows/ci.yml`).
- [x] **T02.11** [P1] Criar scripts de execução (`scripts/run.ps1`, `scripts/build.ps1`).
- [x] **T02.12** [P0] Validar inicialização no Windows *(491 ms cold startup, 64 MB RSS)*.

## FASE 03 — Design system e interface base
- [x] **T03.01** [P0] Definir identidade visual (`docs/DESIGN_SYSTEM.md`).
- [x] **T03.02** [P0] Criar design tokens (`src/mailscope/presentation/themes/theme.py`).
- [x] **T03.03** [P0] Implementar tema claro (`LIGHT`).
- [x] **T03.04** [P0] Implementar tema escuro (`DARK` + modo `auto`).
- [x] **T03.05** [P1] Criar biblioteca de componentes (`SafeBrowser`, `DropFrame`, `TableDialog`, `ProcessingCenter`, `AttachmentPreviewDialog`).
- [x] **T03.06** [P0] Implementar janela principal (`MainWindow`).
- [x] **T03.07** [P0] Implementar tela inicial (`_welcome` + drag-and-drop + recentes).
- [x] **T03.08** [P0] Implementar barra superior (Abrir, Exportar, Extrair, Pesquisa, Filtros, Processamento, Configurações, Ajuda).
- [x] **T03.09** [P0] Implementar árvore de pastas e origens (`QTreeWidget`).
- [x] **T03.10** [P0] Implementar lista virtualizada (`MessageTableModel` + `canFetchMore`/`fetchMore`).
- [x] **T03.11** [P0] Implementar painel de visualização (`MessageView`).
- [x] **T03.12** [P0] Implementar painéis redimensionáveis e ocultáveis (`QSplitter` + menu Exibir).
- [x] **T03.13** [P0] Implementar feedbacks (`toast`, banners, barra de progresso, diálogos com diagnóstico).
- [x] **T03.14** [P0] Implementar atalhos básicos (Ctrl+O, Ctrl+Shift+O, Ctrl+F, Ctrl+Shift+F, Ctrl+E, Ctrl+P, Ctrl+W, Ctrl+Tab, Ctrl+D, Zoom, F1, F5, Esc).
- [x] **T03.15** [P1] Validar acessibilidade (`AccessibleName`, `AccessibleTextRole`, foco visível em QSS, navegação por teclado).

## FASE 04 — Núcleo de processamento
- [x] **T04.01** [P0] Criar modelos universais (`src/mailscope/domain/models.py`).
- [x] **T04.02** [P0] Criar contrato dos leitores (`src/mailscope/domain/contracts.py`).
- [x] **T04.03** [P0] Criar registro de leitores (`src/mailscope/infrastructure/parsers/registry.py`).
- [x] **T04.04** [P0] Implementar detector de formatos baseado em conteúdo (`detect()`).
- [x] **T04.05** [P0] Implementar validação estrutural por formato.
- [x] **T04.06** [P0] Implementar gerenciamento de recursos (context manager + LRU de leitores abertos).
- [x] **T04.07** [P0] Implementar workers (`src/mailscope/application/workers.py`).
- [x] **T04.08** [P0] Implementar filas de processamento (`QThreadPool` + `jobs`).
- [x] **T04.09** [P0] Implementar cancelamento cooperativo (`CancelToken`).
- [x] **T04.10** [P0] Implementar comunicação de progresso (`JobSignals.progress`).
- [x] **T04.11** [P0] Implementar cache limitado (`OrderedDict` LRU em `Library`).
- [x] **T04.12** [P0] Implementar erros padronizados (`src/mailscope/domain/exceptions.py`).
- [x] **T04.13** [P0] Implementar limites de segurança (`src/mailscope/infrastructure/security/limits.py`).
- [x] **T04.14** [P0] Implementar sanitização de HTML (`src/mailscope/infrastructure/security/sanitizer.py`).
- [x] **T04.15** [P0] Implementar visualizador restrito (`SafeBrowser` validado em `test_safe_browser_blocks_local_and_remote`).

## FASE 05 — Implementação do leitor EML
- [x] **T05.01** [P0] Implementar leitura MIME (`eml.py`).
- [x] **T05.02** [P0] Implementar extração de cabeçalhos.
- [x] **T05.03** [P0] Implementar decodificação de charsets (UTF-8, ISO-8859-1, Windows-1252, RFC 2047).
- [x] **T05.04** [P0] Implementar corpo textual.
- [x] **T05.05** [P0] Implementar corpo HTML seguro.
- [x] **T05.06** [P0] Implementar anexos.
- [x] **T05.07** [P0] Implementar imagens Content-ID (`cid:`).
- [x] **T05.08** [P0] Implementar mensagens aninhadas (`message/rfc822`).
- [x] **T05.09** [P1] Implementar visualização da estrutura MIME (`MimeNode` + aba `Estrutura`).
- [x] **T05.10** [P0] Integrar leitor à interface.
- [x] **T05.11** [P0] Testar mensagens malformadas (`test_eml_without_subject_or_sender`).
- [x] **T05.12** [P0] Validar integridade dos anexos (`test_extract_attachments_integrity`, SHA-256).

## FASE 06 — Implementação do leitor MSG
- [x] **T06.01** [P0] Integrar biblioteca validada (`extract-msg`).
- [x] **T06.02** [P0] Implementar identificação de propriedades MAPI (`msg.py`).
- [x] **T06.03** [P0] Implementar extração de remetentes (sem inventar SMTP para X.500).
- [x] **T06.04** [P0] Implementar extração de destinatários (To/Cc/Bcc).
- [x] **T06.05** [P0] Implementar leitura HTML e texto.
- [x] **T06.06** [P1] Implementar interpretação de RTF (`body_rtf`).
- [x] **T06.07** [P0] Implementar anexos.
- [x] **T06.08** [P1] Implementar mensagens incorporadas (MSG aninhado).
- [x] **T06.09** [P1] Identificar tipos de itens não suportados (`ItemKind` + aviso de compatibilidade parcial).
- [x] **T06.10** [P0] Integrar leitor à interface.
- [ ] **T06.11** [P1] Testar variantes ANSI e Unicode com massa real autorizada *(depende de fixtures MSG ANSI/Unicode reais)*.
- [ ] **T06.12** [P1] Validar resultados comparativamente com ferramenta independente em MSG reais.

## FASE 07 — Implementação do leitor TNEF
- [x] **T07.01** [P0] Integrar decodificador TNEF (`tnefparse`).
- [x] **T07.02** [P0] Implementar detecção de Winmail.dat pela assinatura `0x223E9F78`.
- [x] **T07.03** [P0] Implementar extração de propriedades (`ATTSUBJECT`, datas, MAPI).
- [x] **T07.04** [P0] Implementar extração de anexos.
- [x] **T07.05** [P0] Implementar suporte a conteúdo disponível (texto, HTML, fallback RTF).
- [x] **T07.06** [P0] Implementar abertura de TNEF incorporado (`expand_embedded`).
- [x] **T07.07** [P0] Implementar interface de visualização.
- [x] **T07.08** [P0] Validar limites de recursos (`max_tnef_size`, `max_nesting_depth`).
- [x] **T07.09** [P0] Testar arquivos inválidos (`test_tnef_malformed`).
- [x] **T07.10** [P0] Validar hashes dos anexos (`test_tnef`).

## FASE 08 — Banco de dados e indexação
- [x] **T08.01** [P0] Criar esquema SQLite (`src/mailscope/infrastructure/database/db.py`).
- [x] **T08.02** [P0] Implementar migrações (`schema_migrations` v1 e v2).
- [x] **T08.03** [P0] Implementar repositórios (`Database`).
- [x] **T08.04** [P0] Implementar identificação das origens (caminho, tamanho, mtime).
- [x] **T08.05** [P0] Implementar persistência de metadados.
- [x] **T08.06** [P0] Implementar SQLite FTS5 (`unicode61 remove_diacritics 2`).
- [x] **T08.07** [P0] Implementar indexação em lotes (`insert_batch`).
- [x] **T08.08** [P0] Implementar pesquisa textual.
- [x] **T08.09** [P1] Implementar reconstrução/otimização de índices (`rebuild_fts`).
- [x] **T08.10** [P1] Implementar invalidação de cache.
- [x] **T08.11** [P1] Implementar sessão temporária (`Library(temporary=True)` / `--temp`).
- [x] **T08.12** [P1] Implementar limpeza de dados (`wipe_all`, `cleanup_orphans`, `vacuum`).
- [x] **T08.13** [P0] Realizar testes com 100 mil registros *(7,79 s indexação; buscas entre 31,6 ms e 149,7 ms)*.

## FASE 09 — Implementação do leitor PST
- [x] **T09.01** [P0] Integrar dependências nativas (`libpff-python 20261030`).
- [x] **T09.02** [P0] Implementar abertura somente leitura (`pst.py`).
- [x] **T09.03** [P0] Implementar leitura da árvore de pastas.
- [x] **T09.04** [P0] Implementar identificação de mensagens.
- [x] **T09.05** [P0] Implementar carregamento incremental.
- [x] **T09.06** [P0] Implementar acesso individual às mensagens (`get_message`).
- [x] **T09.07** [P0] Implementar leitura de anexos sob demanda (`_make_loader`).
- [x] **T09.08** [P0] Implementar integração com indexação.
- [x] **T09.09** [P0] Implementar progresso.
- [x] **T09.10** [P0] Implementar cancelamento seguro.
- [x] **T09.11** [P0] Implementar tratamento de corrupção (`CorruptedFileError` + recuperação por item).
- [ ] **T09.12** [P1] Testar PST ANSI *(aguarda amostra PST ANSI real autorizada)*.
- [ ] **T09.13** [P1] Testar PST Unicode *(aguarda amostra PST Unicode real autorizada)*.
- [ ] **T09.14** [P1] Testar arquivos acima de 1 GB *(aguarda massa real de teste)*.
- [ ] **T09.15** [P2] Testar arquivos acima de 10 GB *(aguarda massa real de teste)*.
- [ ] **T09.16** [P1] Validar consumo de memória em PST extenso real.
- [x] **T09.17** [P0] Validar integridade dos arquivos originais (abertura somente leitura `"r"` + teste SHA-256).

## FASE 10 — Implementação do leitor OLM
- [x] **T10.01** [P0] Implementar identificação do container (`olm.py`).
- [x] **T10.02** [P0] Validar estruturas ZIP e ZIP64 (`zipfile`).
- [x] **T10.03** [P0] Implementar leitura segura de XML (`defusedxml` com `forbid_dtd=True`).
- [x] **T10.04** [P0] Implementar identificação das pastas.
- [x] **T10.05** [P0] Implementar extração das mensagens.
- [x] **T10.06** [P0] Implementar relacionamento de anexos sob demanda.
- [x] **T10.07** [P0] Implementar normalização de metadados.
- [x] **T10.08** [P0] Implementar leitura incremental.
- [x] **T10.09** [P0] Implementar integração com indexação.
- [x] **T10.10** [P0] Implementar proteção contra ZIP bombs e path traversal (`check_zip_member`, `test_zip_bomb_and_traversal_guard`).
- [ ] **T10.11** [P1] Testar diferentes exportações reais do Outlook for Mac (2011/2016/2019/365).
- [ ] **T10.12** [P1] Validar arquivos OLM extensos reais.
- [x] **T10.13** [P1] Documentar variantes suportadas (`docs/FORMAT_COMPATIBILITY.md`).

## FASE 11 — Consolidação do visualizador universal
- [x] **T11.01** [P0] Implementar abertura múltipla.
- [x] **T11.02** [P0] Implementar arrastar e soltar.
- [x] **T11.03** [P0] Implementar abertura de diretórios (`Library.expand_paths`).
- [x] **T11.04** [P0] Implementar arquivos recentes.
- [x] **T11.05** [P0] Implementar navegação entre origens (`Ctrl+Tab` + barra lateral).
- [x] **T11.06** [P0] Implementar ordenação por colunas.
- [x] **T11.07** [P0] Implementar filtros.
- [x] **T11.08** [P0] Implementar visualização de cabeçalhos e código-fonte.
- [x] **T11.09** [P0] Implementar inspetor técnico (`inspector_html`).
- [x] **T11.10** [P0] Implementar gerenciamento de sessões (salvar/restaurar, detectar movido/modificado).
- [x] **T11.11** [P0] Implementar central de processamento (`ProcessingCenter`).
- [x] **T11.12** [P0] Validar integração entre formatos (`test_index_and_search`, `test_main_window_open_and_search`).

## FASE 12 — Pesquisa avançada e organização
- [x] **T12.01** [P0] Implementar sintaxe de pesquisa (`search.py`).
- [x] **T12.02** [P0] Implementar filtros combinados e negação `-`.
- [x] **T12.03** [P0] Implementar pesquisa global.
- [x] **T12.04** [P1] Implementar destaque de resultados (`_highlight`).
- [x] **T12.05** [P1] Implementar pesquisas salvas.
- [x] **T12.06** [P1] Implementar favoritos (`Ctrl+D`).
- [x] **T12.07** [P1] Implementar tags.
- [x] **T12.08** [P1] Implementar anotações.
- [x] **T12.09** [P1] Implementar coleções virtuais (`collections` + `collection:` + sidebar/menu).
- [x] **T12.10** [P1] Implementar agrupamento de conversas (`thread_ids` com aviso de heurística).
- [x] **T12.11** [P1] Otimizar consultas (índices SQLite + FTS5).
- [x] **T12.12** [P1] Executar benchmarks (`benchmarks/run_benchmarks.py`).

## FASE 13 — Anexos, conversão e exportação
- [x] **T13.01** [P0] Implementar central de anexos (`attachments_center`).
- [x] **T13.02** [P1] Implementar pré-visualização segura (`AttachmentPreviewDialog`).
- [x] **T13.03** [P0] Implementar extração individual.
- [x] **T13.04** [P0] Implementar extração em lote.
- [x] **T13.05** [P0] Implementar tratamento de nomes duplicados (`unique_path`, `write_new_file`).
- [x] **T13.06** [P0] Implementar exportação EML.
- [x] **T13.07** [P0] Implementar exportação PDF (`render_pdf`, aviso de representação visual).
- [x] **T13.08** [P0] Implementar exportação HTML seguro (com CSP restritiva).
- [x] **T13.09** [P0] Implementar exportação TXT.
- [x] **T13.10** [P0] Implementar exportação CSV.
- [x] **T13.11** [P0] Implementar exportação JSON.
- [x] **T13.12** [P0] Implementar exportação MBOX.
- [x] **T13.13** [P0] Implementar conversão em lote.
- [x] **T13.14** [P1] Implementar preservação de pastas.
- [x] **T13.15** [P1] Implementar relatórios de conversão (`relatorio-exportacao.json`).
- [x] **T13.16** [P0] Validar fidelidade das informações (`test_exports`, `test_tnef_mime_roundtrip`, `test_pdf_export_and_preview_and_source_tab`).

## FASE 14 — Ferramentas profissionais
- [x] **T14.01** [P0] Implementar cálculo de hashes (SHA-256 normalizado, bruto e de anexos).
- [x] **T14.02** [P1] Implementar detecção de duplicatas exatas (`Library.duplicates`).
- [x] **T14.03** [P1] Implementar identificação de possíveis duplicatas (`Message-ID`).
- [x] **T14.04** [P1] Implementar comparação entre origens (`Library.compare_sources`).
- [x] **T14.05** [P1] Implementar comparação de anexos entre origens.
- [x] **T14.06** [P1] Implementar estatísticas sob demanda (`Library.statistics`).
- [x] **T14.07** [P1] Implementar relatórios de análise (`TableDialog`).
- [x] **T14.08** [P1] Implementar exportação dos resultados (CSV e JSON no `TableDialog`).
- [x] **T14.09** [P1] Implementar filtros técnicos (`msgid:`, `format:`, `kind:`, `size>`, `size<`).

## FASE 15 — Auditoria de segurança e privacidade
- [x] **T15.01** [P0] Revisar modelo de ameaças (`docs/THREAT_MODEL.md`).
- [x] **T15.02** [P0] Auditar parsers (somente leitura, limites, tratamento de malformados).
- [x] **T15.03** [P0] Auditar renderização HTML (`sanitize_html` + `SafeBrowser`).
- [x] **T15.04** [P0] Validar bloqueio de recursos externos (`test_safe_browser_blocks_local_and_remote`).
- [x] **T15.05** [P0] Validar proteção contra path traversal (`test_safe_join_and_no_overwrite`, `test_zip_bomb_and_traversal_guard`).
- [x] **T15.06** [P0] Validar proteção contra ZIP bombs (`test_zip_bomb_and_traversal_guard`).
- [x] **T15.07** [P0] Validar proteção XML (`test_xxe_blocked`).
- [x] **T15.08** [P0] Revisar permissões (HKCU somente sob ação explícita; origens somente leitura).
- [x] **T15.09** [P0] Auditar dependências (`THIRD_PARTY_NOTICES.md`).
- [x] **T15.10** [P0] Validar segurança dos temporários (`mkstemp` + exclusão em `Library.close()`).
- [x] **T15.11** [P0] Revisar logs (`RedactingFilter` testado em `test_logging_redacts_email_addresses`).
- [x] **T15.12** [P0] Validar exclusão de dados locais (`wipe_all` + aviso não-forense).
- [x] **T15.13** [P0] Validar funcionamento totalmente offline (nenhuma chamada de rede no código).
- [x] **T15.14** [P0] Corrigir vulnerabilidades/defeitos identificados (bloqueio de handle SQLite, recursão RFC822, framing TNEF).

## FASE 16 — Otimização e estabilidade
- [x] **T16.01** [P0] Medir tempo de inicialização *(491,3 ms)*.
- [x] **T16.02** [P0] Medir consumo de memória *(64,0 MB em repouso; 55,7 MB após 100k registros)*.
- [x] **T16.03** [P0] Medir tempo de abertura de arquivos *(EML 1,94 ms; TNEF 0,90 ms; OLM 25 msgs 4,39 ms)*.
- [x] **T16.04** [P0] Medir desempenho de pesquisa *(31,6 ms – 149,7 ms em 100k registros)*.
- [x] **T16.05** [P0] Medir desempenho de indexação *(12.836 msgs/s em 100k registros)*.
- [ ] **T16.06** [P1] Identificar vazamentos de memória em execução prolongada (>1h com arquivos reais).
- [x] **T16.07** [P0] Identificar e prevenir bloqueios da interface (workers assíncronos, debounce, carregamento sob demanda).
- [x] **T16.08** [P1] Otimizar consultas SQLite (WAL, índices compostos, FTS5).
- [x] **T16.09** [P1] Otimizar cache (LRU configurável de mensagens e leitores).
- [x] **T16.10** [P1] Otimizar workers (conexão SQLite por thread, sinais `QueuedConnection`).
- [ ] **T16.11** [P1] Executar testes de estresse com caixas >10 GB reais.
- [ ] **T16.12** [P2] Executar testes prolongados de soak test.
- [x] **T16.13** [P0] Documentar benchmarks reais (`docs/PERFORMANCE_BENCHMARKS.md`).

## FASE 17 — Testes finais e refinamento visual
- [x] **T17.01** [P0] Executar todos os testes automatizados *(44 passed)*.
- [x] **T17.02** [P0] Executar testes de integração.
- [x] **T17.03** [P0] Executar testes de regressão.
- [x] **T17.04** [P0] Revisar requisitos funcionais (RF-001 a RF-016).
- [x] **T17.05** [P0] Revisar requisitos não funcionais.
- [ ] **T17.06** [P1] Validar visualmente em diferentes resoluções reais (1366×768, 1920×1080, 4K).
- [ ] **T17.07** [P1] Validar escalonamento DPI real no Windows (100%, 125%, 150%, 200%).
- [x] **T17.08** [P0] Validar tema claro e escuro.
- [x] **T17.09** [P1] Validar navegação por teclado e atalhos.
- [x] **T17.10** [P1] Revisar consistência visual (tokens centralizados).
- [ ] **T17.11** [P2] Realizar testes de usabilidade com usuários finais.
- [x] **T17.12** [P0] Corrigir problemas identificados.
- [x] **T17.13** [P0] Consolidar documentação (18 documentos obrigatórios).

## FASE 18 — Empacotamento e distribuição
- [x] **T18.01** [P0] Configurar PyInstaller (`installer/mailscope.spec`).
- [x] **T18.02** [P0] Configurar empacotamento de bibliotecas nativas (`collect_dynamic_libs("pypff")`).
- [x] **T18.03** [P1] Verificar recursos e documentos incluídos no spec (`LICENSE`, `THIRD_PARTY_NOTICES.md`, `README.md`).
- [x] **T18.04** [P0] Gerar executável *(validado: `dist\MailScope\MailScope.exe` inicia com `pypff` empacotado)*.
- [x] **T18.05** [P0] Criar versão portátil ZIP *(validado: `dist\MailScope-portable-win64.zip`, 49,18 MB)*.
- [x] **T18.06** [P0] Criar script do instalador (`installer/mailscope.iss`, Inno Setup).
- [x] **T18.07** [P0] Implementar desinstalação limpa no script Inno Setup (`uninsdeletekey`/`uninsdeletevalue`).
- [x] **T18.08** [P1] Implementar associação opcional de extensões (`windows_assoc.py` + tasks Inno Setup).
- [x] **T18.09** [P1] Implementar menu de contexto opcional (`windows_assoc.py` + tasks Inno Setup).
- [x] **T18.10** [P1] Configurar metadados do aplicativo (`pyproject.toml`, `main.py`, `installer/version_info.txt`, `mailscope.ico`, `mailscope.iss`).
- [x] **T18.11** [P0] Consolidar licenças (`LICENSE`, `THIRD_PARTY_NOTICES.md`).
- [x] **T18.12** [P1] Automatizar inventário de dependências (`scripts/build.ps1` -> `dependencies.txt`).
- [x] **T18.13** [P1] Automatizar geração de hashes SHA-256 (`scripts/build.ps1` -> `SHA256SUMS.txt`).
- [x] **T18.14** [P2] Avaliar assinatura digital *(documentado em `docs/INSTALLATION.md`; sem aquisição de certificado pago)*.
- [ ] **T18.15** [P0] Testar em uma instalação limpa do Windows *(requer VM limpa)*.
- [ ] **T18.16** [P0] Validar execução sem Python instalado *(requer VM limpa)*.
- [ ] **T18.17** [P0] Validar execução sem Outlook instalado *(requer VM limpa)*.
- [x] **T18.18** [P0] Publicar release de acordo com as autorizações *(tag `v1.0.0` + GitHub Actions `.github/workflows/release.yml` em `vargasgustavo/mailscope`)*.

## FASE 19 — Evolução futura
- [x] **T19.01** [P2] Implementar leitura MBOX *(adiantada e validada na v0.3.0)*.
- [x] **T19.02** [P2] Avaliar leitura OST *(suporte experimental via `libpff-python` integrado)*.
- [ ] **T19.03** [P3] Implementar suporte Maildir.
- [ ] **T19.04** [P3] Implementar visualização dedicada de contatos.
- [ ] **T19.05** [P3] Implementar visualização dedicada de calendários.
- [ ] **T19.06** [P3] Implementar exportação VCF.
- [ ] **T19.07** [P3] Implementar exportação ICS.
- [ ] **T19.08** [P3] Implementar pesquisa dentro de anexos seguros (PDF/TXT).
- [ ] **T19.09** [P3] Avaliar OCR local.
- [ ] **T19.10** [P3] Implementar regras locais de classificação.
- [ ] **T19.11** [P3] Implementar visualização cronológica (linha do tempo).
- [ ] **T19.12** [P3] Avaliar recuperação de arquivos danificados.
- [ ] **T19.13** [P3] Avaliar interface CLI para automação em lote.
- [ ] **T19.14** [P3] Implementar internacionalização adicional (en-US, es).
- [ ] **T19.15** [P3] Validar compatibilidade Linux.
- [ ] **T19.16** [P3] Validar compatibilidade macOS.
- [ ] **T19.17** [P3] Avaliar atualização automática opcional.
