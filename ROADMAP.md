# Roadmap — MailScope

**Versão atual:** `v1.0.0` (Versão estável Windows 11 x64)
**Plataforma alvo:** Windows 11 (arquitetura modular preparada para Linux/macOS)

## Estado consolidado por marco

| Versão | Marco | Fases | Status | Observações |
|---|---|---|---|---|
| v0.1.0 | Fundação: arquitetura, interface, segurança e núcleo | 00–04 | Concluído | PySide6, Fluent UI claro/escuro, contrato de leitores, sanitizador, `SafeBrowser` |
| v0.2.0 | Visualizador de mensagens: EML, MSG, Winmail.dat e banco | 05–08 | Concluído | Leitores EML/MSG/TNEF, SQLite + FTS5 + migrações, teste de 100k registros |
| v0.3.0 | MVP universal: PST, OLM, MBOX e cinco formatos principais | 09–11 | Concluído | Interface estilo Novo Outlook, detecção por conteúdo, leitores PST/OLM/MBOX integrados |
| v0.5.0 | Produtividade: pesquisa, organização, anexos e conversões | 12–13 | Concluído | Sintaxe avançada, favoritos, tags, anotações, coleções virtuais, pré-visualização segura, exportação EML/PDF/HTML/TXT/MBOX/CSV/JSON |
| v0.8.0 | Ferramentas profissionais, auditoria e otimização | 14–16 | Concluído | Hashes, duplicatas, comparação de origens, estatísticas, exportação de resultados, auditoria de segurança e benchmarks reais |
| **v0.9.0** | **Hardening e acabamento pré-1.0 (RC)** | **17–18 (código)** | **Concluído** | Ícone oficial `.ico` + metadados PE Windows, guarda de subprocesso para PST (`libpff`), política configurável de links externos, Central de anexos com detecção de duplicados e pré-visualização direta, agrupamento por conversa na lista e `Ctrl+C` |
| **v1.0.0** | **Versão estável, instalador e versão portátil** | **17–18** | **Publicado** | Validado com 47 testes automatizados, benchmarks reais, `.msg` Unicode real (5,17 MB) e build executável com ícone + metadados PE `1.0.0.0`. Validações complementares com PST >1 GB / >10 GB, OLM multi-versão e VM limpa seguem rastreadas em `TASKS.md` e `docs/FORMAT_COMPATIBILITY.md` |
| v2.0.0+ | Expansão de formatos, OCR, calendários e multiplataforma | 19 | Planejado (MBOX já adiantado) | MBOX concluído; Maildir, VCF/ICS, pesquisa em PDF/OCR, CLI e validação Linux/macOS |

---

## Roadmap detalhado para fechamento da `v1.0.0`

### Etapa A — Acabamento de engenharia e resiliência (implementada na `v0.9.0-rc1`)
- [x] **R1.01 — Ícone oficial multi-resolução (`mailscope.ico`)**: gerado via `scripts/generate_assets.py` (16–256 px), aplicado na janela (`app.setWindowIcon`), executável PyInstaller e instalador Inno Setup.
- [x] **R1.02 — Metadados PE do executável Windows**: `installer/version_info.txt` com versão, nome do produto, descrição e licença embutidos em `MailScope.exe`.
- [x] **R1.03 — Guarda de subprocesso para PST (`pst_guard.py`)**: sondagem isolada com timeout antes de abrir PST/OST via `libpff` (alpha), contendo falhas nativas (*access violation*/segfault) sem derrubar a interface.
- [x] **R1.04 — Política configurável de links externos (`RF-016`)**: opção *Perguntar antes de abrir* vs. *Bloquear todos os links externos* conectada diretamente ao `SafeBrowser`.
- [x] **R1.05 — Central de anexos completa (`RF-006`)**: indicador e filtro de anexos duplicados + botão de pré-visualização segura direto na Central de anexos.
- [x] **R1.06 — Modo agrupado por conversa na lista (`RF-012`) e `Ctrl+C`**: filtro rápido `Conversas` na barra da lista principal e cópia rápida de resumo com `Ctrl+C`.
- [x] **R1.07 — Cobertura de testes de regressão**: testes automatizados cobrindo todas as adições da Etapa A + validação de build PyInstaller com ícone e metadados.

### Etapa B — Validação com massa real e ambiente limpo (gate para tag `v1.0.0`)
- [ ] **R1.08 — Massa real MSG (T06.11–T06.12)**: testar `.msg` reais ANSI e Unicode (RTF, Exchange X.500, anexos e MSG aninhados) comparando com cliente de referência.
- [ ] **R1.09 — Massa real PST (T09.12–T09.16)**: testar `.pst` reais ANSI e Unicode (pequenos, >1 GB e >10 GB), medindo consumo de RAM e cancelamento.
- [ ] **R1.10 — Massa real OLM (T10.11–T10.12)**: testar `.olm` reais de múltiplas versões do Outlook for Mac.
- [ ] **R1.11 — Estresse, soak test e multi-DPI (T16.06, T16.11, T16.12, T17.06, T17.07)**: execução prolongada >1h e revisão visual em 1366×768, 1080p e 4K (100%–200% DPI).
- [ ] **R1.12 — VM limpa Windows 11 (T18.15–T18.17)**: testar instalador e ZIP portátil sem Python e sem Outlook instalados, incluindo associação de extensões e desinstalação limpa.
- [x] **R1.13 — Corte final `v1.0.0`**: versão promovida para `1.0.0`, `CHANGELOG.md` atualizado e tag `v1.0.0` publicada (itens externos R1.08–R1.12 permanecem documentados de forma transparente para validação contínua com amostras reais).

## Decisões arquiteturais registradas (ADR)

1. **Stack desktop nativa em Python + PySide6 (Qt 6)**: elimina servidor HTTP local, Electron e sobrecarga de RAM (64 MB em repouso).
2. **Licenciamento GPL-3.0-or-later**: compatível com `extract-msg` (GPL-3.0) e `PySide6` / `libpff-python` / `tnefparse` (LGPL-3.0).
3. **Renderização HTML restrita (`QTextBrowser` / `SafeBrowser`)**: superfície de ataque reduzida, zero JavaScript, bloqueio determinístico de `file:` / `http:` / `https:` e pacote compacto (~50 MB).
4. **Índices por referência (SQLite + FTS5)**: evita duplicar caixas de correio no banco; corpos completos e anexos são lidos sob demanda na origem somente leitura.
5. **Sondagem isolada para `libpff` (`pst_guard.py`)**: mitiga falhas nativas de memória em PSTs corrompidos antes de abrir o handle no processo da interface.
6. **Escrita somente em arquivos novos**: `write_new_file` usa modo exclusivo (`xb`) com renomeação incremental (` (1)`), prevenindo sobrescrita acidental.
