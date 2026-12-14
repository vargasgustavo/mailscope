# Arquitetura de Software — MailScope

## 1. Visão geral

O MailScope adota um **monólito modular** em quatro camadas com direção de dependência controlada (`Presentation → Application → Domain ← Infrastructure`), sem servidor HTTP local ou processos externos desnecessários.

```mermaid
flowchart TD
    UI["Presentation (PySide6 / Qt 6)"] --> APP["Application (Library, Search, Workers)"]
    APP --> DOM["Domain (Models, Contracts, Exceptions)"]
    APP --> DB["Infrastructure · SQLite + FTS5"]
    APP --> EXP["Infrastructure · Exporters"]
    APP --> REG["Infrastructure · Parser Registry"]
    REG --> EML["EML Parser"]
    REG --> MSG["MSG Parser (extract-msg)"]
    REG --> PST["PST/OST Parser (libpff)"]
    REG --> OLM["OLM Parser (ZIP + defusedxml)"]
    REG --> TNEF["TNEF Parser (tnefparse)"]
    REG --> MBOX["MBOX Parser"]
    UI --> SEC["Infrastructure · Sanitizer & SafeBrowser"]
    REG --> SEC2["Infrastructure · Limits & Path Guards"]
    EML & MSG & PST & OLM & TNEF & MBOX --> FS["Arquivos locais (somente leitura)"]
```

## 2. Responsabilidades por camada

| Camada | Diretório | Responsabilidades |
|---|---|---|
| **Domain** | `src/mailscope/domain/` | Entidades (`EmailMessage`, `EmailAttachment`, `EmailFolder`, `SourceInfo`, `MimeNode`), contratos (`SourceReader`, `ReaderFactory`, `CancelToken`) e hierarquia de exceções específicas (`MailScopeError`). Sem dependência de Qt ou SQLite. |
| **Application** | `src/mailscope/application/` | Orquestração (`Library`), tradução da sintaxe de pesquisa (`search.py`) e workers assíncronos (`workers.py` com `QThreadPool` + `JobSignals`). |
| **Infrastructure** | `src/mailscope/infrastructure/` | Parsers independentes por formato, detector de formato por conteúdo (`registry.py`), banco SQLite/FTS5 (`database/db.py`), sanitização/limites/caminhos (`security/`), exportadores (`exporters/`), logs redigidos (`logging_setup.py`) e associações Windows HKCU (`filesystem/windows_assoc.py`). |
| **Presentation** | `src/mailscope/presentation/` | Janela principal (`windows/main_window.py`), visualizador restrito (`widgets/message_view.py`), modelo virtualizado (`widgets/message_model.py`), diálogos (`dialogs/dialogs.py`, `dialogs/preview.py`) e temas/tokens (`themes/theme.py`). |

## 3. Fluxo de abertura, detecção e indexação

```mermaid
sequenceDiagram
    actor U as Usuário
    participant MW as MainWindow
    participant LIB as Library
    participant REG as Registry/Detect
    participant R as SourceReader
    participant DB as SQLite/FTS5

    U->>MW: Seleciona ou arrasta arquivo(s)
    MW->>LIB: register(path)
    LIB->>REG: detect(path) (lê primeiros 8 KB)
    REG-->>LIB: Detection(factory, confidence, extension_mismatch)
    LIB->>DB: upsert_source(info)
    LIB-->>MW: (source_id, info, needs_index)
    alt Índice ausente ou arquivo modificado
        MW->>LIB: Job(index_source) em QThreadPool
        LIB->>R: folders() e iter_messages(cancel, progress)
        loop Lotes de 500 mensagens
            LIB->>DB: insert_batch() + messages_fts
            LIB-->>MW: progress(done, total) via QueuedConnection
        end
        LIB->>DB: set_source_status('indexed')
        LIB-->>MW: IndexResult -> atualiza árvore e tabela
    end
```

## 4. Fluxo de visualização sob demanda e exportação

```mermaid
flowchart LR
    SEL["Seleção na QTableView"] --> JOB["Job(load_message) assíncrono"]
    JOB --> CACHE{"Cache LRU\n(64 msgs)?"}
    CACHE -- Sim --> VIEW["MessageView"]
    CACHE -- Não --> RDR["SourceReader.get_message(ref)"]
    RDR --> EXPAND["expand_embedded (Winmail.dat)"]
    EXPAND --> CACHE
    VIEW --> SAN["sanitize_html()"]
    SAN --> SB["SafeBrowser (bloqueia file:/http:/https:)"]
    VIEW --> EXPDLG["ExportDialog -> Exporter"]
    EXPDLG --> OUT["Novos arquivos (mode='xb') + relatorio-exportacao.json"]
```

## 5. Relacionamento entre módulos

- Cada parser implementa exclusivamente `ReaderFactory` + `SourceReader` e é registrado em `FACTORIES` (`registry.py`). Adicionar um novo formato (ex.: Maildir) não requer alterações em `MainWindow` nem em `MessageView`.
- `Library` gerencia um pool LRU de `SourceReader` abertos (`max_open_readers = 8`) e um cache LRU de mensagens carregadas (`max_cached_messages = 64`, configurável), garantindo liberação de handles de arquivo e consumo de memória previsível.
- `Database` mantém uma conexão SQLite por thread em modo `WAL` e rastreia todas as conexões abertas para encerramento limpo no Windows.
