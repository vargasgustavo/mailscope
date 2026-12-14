# Especificação de Requisitos de Software — MailScope

## 1. Requisitos Funcionais (RF-001 a RF-016)

| ID | Requisito | Prioridade | Status | Módulos principais | Critério de aceitação |
|---|---|---|---|---|---|
| RF-001 | Abertura de arquivos (seletor, drag-and-drop, menu Arquivo, recentes, múltipla, diretórios, associações HKCU opcionais) | P0 | Implementado | `main_window.py`, `services.py`, `windows_assoc.py` | Arquivos válidos abrem somente leitura; extensão incorreta informa formato detectado |
| RF-002 | Visualização de mensagens (HTML seguro, texto, cabeçalhos, estrutura MIME, inspetor, metadados, código-fonte) | P0 | Implementado | `message_view.py` | Alternância entre todas as abas sem carregar recursos externos |
| RF-003 | Navegação por pastas e múltiplas origens com contagem e preservação de hierarquia | P0 | Implementado | `main_window.py`, `db.py` | Pastas aninhadas exibidas com contagem real por origem |
| RF-004 | Pesquisa avançada com operadores combináveis, validação de sintaxe e pesquisas salvas | P0 | Implementado | `search.py`, `dialogs.py` | Operadores validados; erro de sintaxe mostra feedback claro sem quebrar a lista |
| RF-005 | Ordenação por colunas (data, assunto, remetente, tamanho, anexos, favorito, formato) e filtros | P0 | Implementado | `message_model.py`, `dialogs.py` | Ordenação executada no SQLite com paginação virtualizada |
| RF-006 | Gerenciamento de anexos (listagem, pré-visualização segura, extração individual/lote, conflito sem sobrescrita, sem autoexecução) | P0 | Implementado | `preview.py`, `exporters.py`, `main_window.py` | Apenas imagens/texto pré-visualizados; `write_new_file` nunca sobrescreve |
| RF-007 | Conversão de arquivos (EML, PDF, HTML, TXT, MBOX, CSV, JSON) com matriz de compatibilidade e relatório | P0 | Implementado | `exporters.py`, `dialogs.py` | Relatório JSON gravado no destino indicando perdas e falhas |
| RF-008 | Exportação para PDF com identificação explícita de representação visual | P0 | Implementado | `main_window.py`, `exporters.py` | PDF inicia com `%PDF-` e contém cabeçalho, corpo sanitizado e nota visual |
| RF-009 | Favoritos, tags, anotações, pesquisas salvas, coleções virtuais e status de analisada | P1 | Implementado | `db.py`, `main_window.py`, `message_view.py` | Alterações gravadas apenas no SQLite local; hash do arquivo original inalterado |
| RF-010 | Identificação de duplicatas exatas (SHA-256 normalizado) e possíveis (`Message-ID`) sem autoexclusão | P1 | Implementado | `services.py`, `main_window.py` | Distinção explícita entre exata e possível; nenhuma exclusão automática |
| RF-011 | Comparação entre duas origens (mensagens comuns/exclusivas, pastas e anexos) | P1 | Implementado | `services.py`, `main_window.py` | Resumo quantitativo e tabela navegável com exportação CSV/JSON |
| RF-012 | Visualização de conversas (`Message-ID`, `In-Reply-To`, `References`, tópico e heurística por assunto) | P1 | Implementado | `db.py`, `services.py`, `main_window.py` | Associação estimada por assunto explicitamente sinalizada |
| RF-013 | Inspetor técnico (cadeia `Received`, `Authentication-Results`, SPF/DKIM/DMARC registrados vs. verificados, hashes, avisos) | P1 | Implementado | `message_view.py` | Aviso explícito de que cabeçalhos registrados não provam autenticidade |
| RF-014 | Central de processamento com progresso real/indeterminado e cancelamento | P0 | Implementado | `workers.py`, `dialogs.py`, `main_window.py` | Tarefas em andamento canceláveis com feedback imediato |
| RF-015 | Gerenciamento de sessões (múltiplas origens, restauração, detecção de movido/modificado) | P0 | Implementado | `main_window.py`, `services.py` | Alteração de `size`/`mtime` dispara reindexação; arquivo ausente sinalizado |
| RF-016 | Configurações categorizadas (tema, densidade, fonte, privacidade, cache, exportação, dados locais, associações) | P0 | Implementado | `dialogs.py`, `theme.py` | Preferências persistidas via `QSettings` e aplicadas sem reiniciar (exceto modo de banco) |

## 2. Requisitos Não Funcionais

- **Offline e privacidade (RNF-001):** Zero conexões de rede durante operação normal; sem telemetria, nuvem ou IA externa; opção `--temp` para sessão sem persistência.
- **Imutabilidade das origens (RNF-002):** Todo arquivo aberto permanece com hash SHA-256 idêntico após abertura, indexação, leitura de anexos e exportação.
- **Segurança defensiva (RNF-003):** Todo arquivo importado é tratado como potencialmente hostil (sanitização HTML, bloqueio de recursos locais/remotos, proteção contra XXE, ZIP bombs, path traversal e limites de recursão).
- **Desempenho (RNF-004):** Metas de referência validadas em `docs/PERFORMANCE_BENCHMARKS.md` (inicialização ≤ 3 s, EML pequeno ≤ 1 s, busca em 100k registros ≤ 500 ms, RAM em repouso < 200 MB).
- **Portabilidade futura (RNF-005):** Código de domínio, parsers, banco e interface independentes de APIs exclusivas do Windows, com utilitários específicos isolados em `infrastructure/filesystem/windows_assoc.py`.

## 3. Regras de Negócio

- **RN-001 — Sem invenção de dados:** Campos ausentes no formato original são armazenados como `None` e exibidos como `(indisponível no formato)`, diferenciados de campos vazios. Endereços Exchange X.500 (`/O=...`) sem propriedade SMTP disponível não têm e-mail fabricado.
- **RN-002 — Sem quebra de senhas:** Arquivos protegidos ou criptografados geram `ProtectedFileError` e mensagem clara ao usuário.
- **RN-003 — Sem escrita destrutiva:** Exportações e extrações sempre gravam em arquivos novos (`mode='xb'`) com renomeação incremental em conflitos.
- **RN-004 — Nenhuma execução automática:** Anexos e links nunca são executados automaticamente; links externos exigem confirmação explícita mostrando a URL completa.
