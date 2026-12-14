# Guia de Desenvolvimento — MailScope

## 1. Configuração do ambiente

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

## 2. Convenções de código e versionamento

- **Qualidade estática:** Ruff configurado em `pyproject.toml` (`ruff check src tests benchmarks`).
- **Tipagem e modelos:** `from __future__ import annotations` e `dataclasses(slots=True)` na camada de domínio; `None` significa campo indisponível no formato, enquanto `""`/`[]` significa presente e vazio.
- **Branches sugeridas (quando aplicável):** `main`, `develop`, `feature/core`, `feature/ui`, `feature/eml-parser`, `feature/msg-parser`, `feature/tnef-parser`, `feature/pst-parser`, `feature/olm-parser`, `feature/search`, `feature/export`, `release/v1.0.0`.
- **Commits:** Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`).

## 3. Como adicionar um novo parser de formato

1. Crie `src/mailscope/infrastructure/parsers/<formato>.py`.
2. Implemente `SourceReader` (`folders`, `iter_messages`, `get_message`, `close`) abrindo arquivos exclusivamente em modo somente leitura, respeitando `CancelToken`, `ProgressCallback` e `LIMITS`.
3. Implemente `ReaderFactory` com `probe(path, head)` baseado em assinatura/conteúdo (não apenas extensão).
4. Registre a nova factory em `FACTORIES` dentro de `src/mailscope/infrastructure/parsers/registry.py`.
5. Adicione testes sintéticos em `tests/unit/test_parsers.py` e atualize `docs/FORMAT_COMPATIBILITY.md`.

## 4. Como evoluir o banco de dados

Adicione um novo bloco SQL ao final da lista `MIGRATIONS` em `src/mailscope/infrastructure/database/db.py`. O método `Database.migrate()` aplica incrementalmente todas as migrações superiores à versão registrada em `schema_migrations`.

## 5. Checklist antes de abrir PR / concluir tarefa

- `.\.venv\Scripts\ruff check src tests benchmarks` sem erros.
- `$env:QT_QPA_PLATFORM="offscreen"; .\.venv\Scripts\python -m pytest -q` com 100% de aprovação.
- `ROADMAP.md`, `TASKS.md` e documentação técnica sincronizados com o comportamento real.
