# Segurança da Informação e Privacidade — MailScope

## 1. Postura de segurança

Todo arquivo de e-mail importado é tratado como **potencialmente malicioso**. A segurança é aplicada em profundidade desde o núcleo:

1. **Abertura estritamente somente leitura:** nenhum parser grava nas origens. Os testes automatizados validam que o SHA-256 dos arquivos originais permanece idêntico após abertura, indexação e extração de anexos.
2. **Sanitização de HTML por whitelist (`sanitizer.py`):**
   - Tags de execução e embutimento (`script`, `style`, `iframe`, `object`, `embed`, `form`, `svg`, `video`, `audio`, `canvas`, etc.) têm conteúdo integralmente removido.
   - Atributos de evento (`on*`) e propriedades CSS perigosas (`url(`, `expression(`, `@import`, `javascript:`) são removidos.
   - Em `<img>`, apenas `cid:` (resolvido exclusivamente entre anexos da própria mensagem) e `data:image/*;base64` são aceitos; imagens externas são removidas e contabilizadas no banner de privacidade.
   - Em `<a href>`, apenas `http:`, `https:`, `mailto:` e `#` são preservados; `javascript:` é descartado.
3. **Renderizador restrito (`SafeBrowser`):**
   - `openLinks=False`, `openExternalLinks=False`, `searchPaths=[]`.
   - `loadResource()` rejeita explicitamente `file:`, `http:`, `https:`, `qrc:` e qualquer esquema fora de `cid:` / `data:image/*`.
   - Cliques em links externos exibem confirmação com a URL completa antes de acionar `QDesktopServices.openUrl`.
4. **Anexos e sistema de arquivos (`paths.py`, `preview.py`):**
   - Nenhuma autoexecução em nenhum fluxo (nem duplo clique).
   - Extensões perigosas (`.exe`, `.ps1`, `.bat`, `.vbs`, `.js`, `.docm`, `.xlsm`, `.lnk`, `.iso`, etc.) são sinalizadas com `⚠` e bloqueadas na pré-visualização.
   - `sanitize_filename()` e `safe_join()` previnem *path traversal* (`../`, caminhos absolutos) e nomes reservados do Windows (`CON`, `NUL`, `COM1`, etc.).
   - `write_new_file()` usa modo exclusivo `xb` com renomeação automática (` (1)`), impedindo sobrescritas acidentais.
5. **Containers, XML e limites de recursos (`limits.py`, `olm.py`, `tnef.py`, `eml.py`):**
   - Limites explícitos de profundidade de recursão (`8`), anexos por mensagem (`2.000`), tamanho de EML/TNEF (`512 MB`), tamanho de XML (`64 MB`), tamanho de membro ZIP (`1 GB`), razão de compressão ZIP (`200:1`, proteção contra ZIP bombs) e número de membros ZIP (`2.000.000`).
   - XML em `.olm` é lido exclusivamente com `defusedxml` e `forbid_dtd=True` (bloqueio de XXE e *Billion Laughs*).
   - SQL 100% parametrizado em `db.py` e `search.py`.

## 2. Privacidade

- **100% offline:** o código não realiza requisições HTTP/DNS, telemetria, verificação automática de atualização nem envio de dados a serviços externos ou IA.
- **Logs seguros (`logging_setup.py`):** filtro `RedactingFilter` substitui endereços de e-mail por `<email>` antes da gravação; corpos, destinatários e anexos não são logados.
- **Controle de dados locais:** opção de desabilitar histórico de recentes, modo de sessão temporária (`--temp` ou desativando índice persistente) com exclusão ao encerrar, e limpeza total via Configurações (`wipe_all` + `VACUUM`) com aviso transparente de que exclusão convencional não equivale a apagamento forense em SSDs.

## 3. Limitações conhecidas de segurança

- Parsers binários em C/Python (`libpff`, `extract-msg`) atualmente rodam em threads do mesmo processo. Embora protegidos por tratamento de exceções e limites, uma falha de memória nativa (*access violation*) em uma biblioteca C como `libpff` poderia encerrar o processo. O isolamento opcional em subprocesso worker está planejado no `ROADMAP.md` (lembrando que subprocesso isolado não equivale por si só a sandbox de SO).
