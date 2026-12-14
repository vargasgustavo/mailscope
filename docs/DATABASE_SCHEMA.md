# Esquema do Banco de Dados — MailScope

O banco local usa **SQLite** em modo `WAL` com chaves estrangeiras ativadas (`PRAGMA foreign_keys = ON`) e busca textual via **FTS5** (`unicode61 remove_diacritics 2`). Ele armazena apenas metadados e referências (`source_ref`) às origens — **nunca duplica arquivos inteiros nem binários de anexos**.

## Diagrama Entidade-Relacionamento

```mermaid
erDiagram
    sources ||--o{ folders : contem
    sources ||--o{ messages : origina
    folders ||--o{ messages : agrupa
    messages ||--o{ message_recipients : possui
    messages ||--o{ attachments : referencia
    messages ||--o| bookmarks : favoritada
    messages ||--o| notes : anotada
    messages ||--o{ message_tags : classificada
    tags ||--o{ message_tags : aplicada_em
    collections ||--o{ collection_messages : inclui
    messages ||--o{ collection_messages : pertence
    sources ||--o{ import_jobs : registra

    sources {
        int id PK
        text path UK
        text format
        text display_name
        int size
        real mtime
        text status
        int message_count
        real indexed_at
        int extension_mismatch
        text error
    }
    folders {
        int id PK
        int source_id FK
        text path
        text name
        int item_count
    }
    messages {
        int id PK
        int source_id FK
        int folder_id FK
        text source_ref
        text kind
        text message_id
        text in_reply_to
        text thread_key
        text subject
        text sender_name
        text sender_addr
        text recipients
        real date_ts
        int size
        int attachment_count
        text priority
        text importance
        text categories
        text content_hash
        int warnings
        int analyzed
    }
    message_recipients {
        int message_id FK
        text kind
        text name
        text address
    }
    attachments {
        int id PK
        int message_id FK
        int idx
        text filename
        int size
        text mime
        text content_id
        int inline
    }
    tags {
        int id PK
        text name UK
        text color
    }
    collections {
        int id PK
        text name UK
        real created
    }
    bookmarks {
        int message_id PK
        real created
    }
    notes {
        int message_id PK
        text text
        real updated
    }
```

## Tabelas adicionais

- **`messages_fts` (virtual FTS5):** indexa `subject`, `sender`, `recipients`, `body` (truncado em `LIMITS.max_index_body_chars = 200.000` caracteres) e `attachments` (nomes). O `rowid` coincide com `messages.id`.
- **`saved_searches`:** consultas nomeadas pelo usuário (`id`, `name`, `query`).
- **`import_jobs` / `export_jobs`:** histórico operacional sem dados sensíveis de corpo.
- **`settings`:** reservada para preferências vinculadas ao banco.
- **`schema_migrations`:** controla versões aplicadas (`v1` esquema base; `v2` tabelas `collections` e `collection_messages`).

## Índices e desempenho

- `ix_messages_source (source_id, folder_id)` — navegação instantânea por origem e pasta.
- `ix_messages_date (date_ts)` — ordenação cronológica padrão e filtros `after:`/`before:`.
- `ix_messages_msgid (message_id)` e `ix_messages_hash (content_hash)` — deduplicação e comparação de origens.
- `ix_messages_thread (thread_key)` — agrupamento de conversas.
- `ix_att_msg (message_id)` e `ix_rcpt_msg (message_id)` — consultas por anexo e destinatário.

## Concorrência e ciclo de vida

- Cada thread usa uma conexão própria (`threading.local`) com escrita serializada por `_write_lock` e inserções em lote (`BATCH = 500` na indexação).
- Todas as conexões abertas são registradas em `Database._conns` e fechadas em `Database.close()`, evitando bloqueio de arquivos no Windows.
- Em modo sessão temporária (`--temp` ou índice persistente desativado), o banco é criado com `tempfile.mkstemp()` e removido (junto com `-wal` e `-shm`) ao encerrar.
