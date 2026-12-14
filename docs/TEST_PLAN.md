# Plano de Testes e Garantia de Qualidade — MailScope

## 1. Estratégia de testes

Todas as amostras automatizadas são **sintéticas** (`tests/conftest.py`); nenhuma mensagem real pessoal ou corporativa é publicada no repositório.

| Camada | Arquivo | Escopo coberto |
|---|---|---|
| **Unitários (parsers)** | `tests/unit/test_parsers.py` | Detecção por conteúdo, extensão incorreta, arquivos vazios/desconhecidos, EML completo (`cid:`, `message/rfc822`, Winmail.dat incorporado, MIME tree), EML mínimo/data inválida, MBOX + unescaping `>From `, TNEF válido e malformado, OLM pastas/anexos, integridade SHA-256 dos originais, probing e tratamento de corrupção PST/MSG |
| **Segurança** | `tests/security/test_security.py` | Sanitizador HTML (scripts, eventos, CSS `url()`, `iframe`, `form`, `javascript:`, `file:`, rastreadores remotos, HTML malformado), sanitização de nomes de arquivos e nomes reservados Windows, `safe_join` anti path traversal, `write_new_file` sem sobrescrita, ZIP bomb + path traversal em OLM, bloqueio XXE, ZIP comum rejeitado como OLM, redação de e-mails nos logs |
| **Integração & Desempenho** | `tests/integration/test_library.py` | Indexação multi-formato, pesquisa avançada FTS5 + operadores + negação + diacríticos, reutilização de índice por `size`/`mtime`, erros de sintaxe de pesquisa, favoritos/tags/anotações/pesquisas salvas/coleções virtuais, duplicatas exatas e comparação de origens, cancelamento de indexação, exportação em lote (EML, HTML, TXT, MBOX, CSV, JSON + relatório), roundtrip TNEF→EML, integridade SHA-256 de anexos extraídos, exclusão de sessão temporária, benchmark de 100.000 registros |
| **Interface (Qt / pytest-qt)** | `tests/integration/test_ui.py` | `SafeBrowser` bloqueando `file:`, `https:`, `qrc:` e resolvendo `cid:`, `MessageView` (destaque, banner de bloqueio, anexos, inspetor SPF/DKIM/DMARC, aba `Código-fonte`), `MainWindow` (abertura múltipla assíncrona, busca global, erro visual de sintaxe, favoritos), exportação PDF (`%PDF-`), pré-visualização segura (`AttachmentPreviewDialog` whitelist vs. `.exe`/`.html`), temas claro e escuro |

## 2. Execução

```powershell
.\.venv\Scripts\ruff check src tests benchmarks
$env:QT_QPA_PLATFORM="offscreen"; .\.venv\Scripts\python -m pytest -v
```

**Último resultado verificado:** **44 testes aprovados, 0 falhas** (em 12,3 s incluindo o teste de 100 mil registros).

## 3. Cenários pendentes de validação externa (pré-release v1.0.0)

Estes cenários requerem amostras reais autorizadas ou máquina virtual limpa e permanecem registrados em `TASKS.md`:
- PST ANSI e Unicode reais, incluindo arquivos >1 GB e >10 GB e monitoramento de vazamento em uso prolongado.
- MSG ANSI/Unicode reais comparados com cliente de referência.
- OLM reais gerados por diferentes versões do Outlook for Mac.
- Teste visual em múltiplas resoluções e fatores DPI no Windows 11 (100%–200%).
- Instalação, execução (sem Python e sem Outlook) e desinstalação em imagem limpa do Windows 11.
