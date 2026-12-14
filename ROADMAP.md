# Roadmap — MailScope

**Versão atual:** `v0.3.0` (MVP universal + produtividade + ferramentas profissionais + auditoria/benchmarks iniciais)
**Plataforma alvo:** Windows 11 (arquitetura modular preparada para Linux/macOS)

## Estado consolidado por marco

| Versão | Marco | Fases | Status | Observações |
|---|---|---|---|---|
| v0.1.0 | Fundação: arquitetura, interface, segurança e núcleo | 00–04 | Concluído | PySide6, tokens claro/escuro, contrato de leitores, sanitizador, `SafeBrowser` |
| v0.2.0 | Visualizador de mensagens: EML, MSG, Winmail.dat e banco | 05–08 | Concluído | Leitores EML/MSG/TNEF, SQLite + FTS5 + migrações, teste de 100k registros |
| v0.3.0 | MVP universal: PST, OLM, MBOX e cinco formatos principais | 09–11 | Concluído (com ressalvas de massa real) | Leitores PST/OLM/MBOX implementados; validação em PST reais >1 GB / >10 GB pendente de amostras reais autorizadas |
| v0.5.0 | Produtividade: pesquisa, organização, anexos e conversões | 12–13 | Concluído | Sintaxe avançada, favoritos, tags, anotações, coleções virtuais, pré-visualização segura, exportação EML/PDF/HTML/TXT/MBOX/CSV/JSON |
| v0.8.0 | Ferramentas profissionais, auditoria e otimização | 14–16 | Concluído (parcial em estresse prolongado) | Hashes, duplicatas, comparação de origens, estatísticas, exportação de resultados, testes de segurança e benchmarks reais |
| v1.0.0 | Versão estável, instalador e versão portátil | 17–18 | Preparado (artefatos de build prontos) | `installer/mailscope.spec`, `installer/mailscope.iss` e `scripts/build.ps1` criados; build de release, teste em VM Windows limpa e publicação aguardam ambiente de release/autorização |
| v2.0.0+ | Expansão de formatos, OCR, calendários e multiplataforma | 19 | Planejado (MBOX já adiantado) | MBOX concluído; Maildir, VCF/ICS, pesquisa em PDF/OCR, CLI e validação Linux/macOS permanecem para evolução futura |

## Decisões arquiteturais registradas (ADR)

1. **Stack desktop nativa em Python + PySide6 (Qt 6)**: elimina servidor HTTP local, Electron e sobrecarga de RAM (64 MB em repouso).
2. **Licenciamento GPL-3.0-or-later**: adotado para compatibilidade direta com `extract-msg` (GPL-3.0) e `PySide6` / `libpff-python` / `tnefparse` (LGPL-3.0).
3. **Renderização HTML restrita (`QTextBrowser` / `SafeBrowser`)**: preferido a QtWebEngine por superfície de ataque drasticamente menor, zero JavaScript, bloqueio determinístico de `file:` / `http:` / `https:` e pacote menor.
4. **Índices por referência (SQLite + FTS5)**: evita duplicar caixas de correio no banco; corpos completos e anexos são lidos sob demanda na origem somente leitura.
5. **Escrita somente em arquivos novos**: `write_new_file` usa modo exclusivo (`xb`) com renomeação incremental (` (1)`), prevenindo sobrescrita acidental.

## Próximos passos prioritários

1. Validar leitor PST com amostras reais ANSI e Unicode (incluindo arquivos >1 GB e >10 GB) e variantes OLM de múltiplas versões do Outlook for Mac.
2. Executar `scripts\build.ps1` em máquina limpa com PyInstaller + Inno Setup para gerar e testar o instalador e a versão portátil sem Python/Outlook instalados.
3. Avaliar isolamento de parsers binários (`libpff` / `extract-msg`) em subprocessos dedicados para conter falhas nativas (segfaults em arquivos malformados).
