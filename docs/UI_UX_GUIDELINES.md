# Diretrizes de UI/UX e IHC — MailScope

## 1. Aplicação dos princípios de IHC

- **Heurísticas de Jakob Nielsen:**
  - *Visibilidade do estado:* barra inferior exibe contagem de mensagens, progresso real/indeterminado, status `(indexando…)`, `(parcial)`, `(ausente)` na árvore e `Offline · Somente leitura`.
  - *Correspondência com o mundo real:* rótulos em português claro (`Todas as mensagens`, `Favoritos`, `Caixa de Entrada`, `Central de anexos`), sem jargão exposto desnecessariamente.
  - *Controle e liberdade:* `Esc` e botão `Cancelar` interrompem tarefas em segundo plano; painéis são ocultáveis via menu `Exibir`; associações do Windows são opcionais e reversíveis.
  - *Prevenção de erros:* confirmação antes de apagar dados locais, abrir links externos, associar extensões ou fechar com tarefas ativas; arquivos nunca são sobrescritos.
  - *Reconhecimento em vez de memorização:* placeholder na busca com exemplos de operadores, diálogo de Pesquisa Avançada guiado e matriz de compatibilidade exibida antes de exportar.
  - *Flexibilidade e eficiência:* atalhos completos (`Ctrl+O`, `Ctrl+F`, `Ctrl+Shift+F`, `Ctrl+E`, `Ctrl+D`, `Ctrl+Tab`, `F1`, `F5`), arquivos recentes e pesquisas salvas.
  - *Minimalismo:* tela inicial focada apenas em abrir/arrastar arquivos e recentes (sem dashboards artificiais).
  - *Recuperação de erros:* mensagens amigáveis acompanhadas de detalhes técnicos recolhidos na área de diagnóstico (`setDetailedText`).
- **Don Norman (affordances, significantes, restrições):** zona de drop com destaque ativo, ícone `⚠` em anexos executáveis/perigosos, botões primários diferenciados apenas quando há ação principal clara, e bloqueio visual de ações indisponíveis.
- **Card, Moran e Newell (KLM) / Fitts e Hick:** fluxo de 1 clique/atalho para as tarefas frequentes (abrir, pesquisar, favoritar, exportar); opções agrupadas logicamente em 4 menus (`Arquivo`, `Exibir`, `Ferramentas`, `Ajuda`) e Configurações divididas em 5 categorias curtas (`Aparência`, `Privacidade`, `Exportação`, `Dados locais`, `Associações`).

## 2. Acessibilidade

- `AccessibleName` e `AccessibleTextRole` definidos nos controles principais (barra de pesquisa, árvore, tabela de mensagens, lista de anexos, botões de ação).
- Foco visível com borda na cor `primary` em botões, campos, abas e itens de tabela.
- Nenhuma informação crítica depende exclusivamente de cor: erros usam texto + `⚠`, favoritos usam `★`/`☆`, anexos perigosos combinam `⚠` e tooltip explicativo.
- Suporte a escalonamento High-DPI (`PassThrough`) e ajuste de fonte nas Configurações.

## 3. Mapa de atalhos de teclado

| Atalho | Ação |
|---|---|
| `Ctrl+O` / `Ctrl+Shift+O` | Abrir arquivo(s) / Abrir diretório |
| `Ctrl+F` / `Ctrl+Shift+F` | Focar pesquisa / Pesquisa avançada |
| `Ctrl+E` / `Ctrl+P` | Exportar / Imprimir |
| `Ctrl+W` / `Ctrl+Tab` | Fechar origem atual / Alternar origem |
| `Ctrl+D` | Favoritar / desfavoritar mensagem |
| `Ctrl++` / `Ctrl+-` / `Ctrl+0` | Aumentar, diminuir ou restaurar zoom do corpo |
| `F1` / `F5` / `Esc` | Ajuda / Atualizar / Cancelar tarefas |
