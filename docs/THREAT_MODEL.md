# Modelo de Ameaças — MailScope (STRIDE)

## 1. Superfície de ataque e fronteiras de confiança

```mermaid
flowchart LR
    UNTRUSTED["Entrada Não Confiável\n(EML, MSG, PST, OLM, TNEF, MBOX)"] -->|Leitura RO| PARSERS["Parsers + Limites"]
    PARSERS --> DB["SQLite / FTS5 Local"]
    PARSERS --> SAN["Sanitizador HTML"]
    SAN --> VIEW["SafeBrowser (Sem rede / sem file:)"]
    PARSERS --> EXP["Exportadores / Extrator"]
    EXP -->|mode='xb' + safe_join| DEST["Diretório Destino do Usuário"]
```

Fronteira de confiança principal: qualquer arquivo aberto pelo usuário entra como dado não confiável.

## 2. Matriz de ameaças e mitigações

| ID | Ameaça | Vetor | Mitigação implementada | Validação | Risco residual |
|---|---|---|---|---|---|
| TH-01 | Execução de script / XSS em corpo HTML | `<script>`, `onclick`, `javascript:` em e-mails maliciosos | Sanitização por whitelist (`sanitize_html`) + `QTextBrowser` sem engine JS | `test_sanitizer_blocks_active_and_remote_content` | Baixo |
| TH-02 | Rastreamento remoto (tracking pixels) / exfiltração | `<img src="https://...">`, CSS `url(...)`, `<iframe>` | Remoção no sanitizador + bloqueio em `SafeBrowser.loadResource` | `test_safe_browser_blocks_local_and_remote` | Baixo |
| TH-03 | Leitura de arquivos locais pelo visualizador | `<img src="file:///C:/...">` ou caminhos relativos | `setSearchPaths([])` + rejeição de `file:` e `qrc:` em `loadResource` | `test_safe_browser_blocks_local_and_remote` | Baixo |
| TH-04 | Phishing / abertura involuntária de links | Cliques acidentais em URLs camufladas | `openExternalLinks=False` + diálogo de confirmação exibindo a URL real | Revisão de código (`SafeBrowser._on_link`) | Baixo |
| TH-05 | Execução acidental de anexos maliciosos | `.exe`, `.ps1`, `.docm`, `.lnk` anexados | Nunca executa anexos; marca com `⚠`; bloqueia pré-visualização | `test_pdf_export_and_preview_and_source_tab` | Baixo |
| TH-06 | Path traversal na extração de anexos ou OLM | Nomes `../../evil.dll`, `CON.txt`, membros ZIP com `..` | `sanitize_filename`, `safe_join`, `check_zip_member` | `test_sanitize_filename`, `test_safe_join_and_no_overwrite`, `test_zip_bomb_and_traversal_guard` | Baixo |
| TH-07 | Negação de serviço por ZIP bomb ou recursão infinita | OLM com alta razão de compressão; EML/MSG/TNEF aninhados | Limites em `LIMITS` (`max_zip_ratio=200`, `max_nesting_depth=8`, `max_zip_member_size`) | `test_zip_bomb_and_traversal_guard` | Baixo |
| TH-08 | XXE / Billion Laughs em XML de OLM | `<!DOCTYPE ... <!ENTITY ... SYSTEM "file://...">>` | `defusedxml.ElementTree.fromstring(..., forbid_dtd=True)` | `test_xxe_blocked` | Baixo |
| TH-09 | SQL Injection via barra de pesquisa | Operadores ou aspas maliciosas na consulta | Queries 100% parametrizadas (`?`) + escaping de termos FTS5 | `test_search_errors`, `test_index_and_search` | Baixo |
| TH-10 | Vazamento de dados sensíveis em logs ou índice | Endereços/corpos gravados em disco | `RedactingFilter` em logs; modo sessão temporária (`--temp`); `wipe_all()` + aviso explícito | `test_logging_redacts_email_addresses`, `test_temporary_session_removed` | Médio (índice persistente contém texto no disco local, conforme avisado ao usuário) |
| TH-11 | Falha de memória nativa em parser C (`libpff`) | PST malformado explorando bug em biblioteca alpha | Validação prévia, tratamento de exceções por item; isolamento em subprocesso planejado no roadmap | `test_pst_and_msg_factories_probe_and_corrupt` | Médio (depende de `libpff` upstream) |
| TH-12 | Adulteração de arquivos originais | Escrita acidental em arquivo aberto | Abertura estritamente somente leitura; exportação sempre em novos arquivos | `test_original_unchanged` | Muito baixo |
